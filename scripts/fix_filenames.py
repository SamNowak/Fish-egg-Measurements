"""Normalize malformed CZI filenames in the input folder to the canonical form.

The pipeline identifies every image *only* by its filename: it globs ``*.czi`` and
parses ``FishID<id>_Samp<n>Size<extra>.czi`` (``egg_pipeline.filename.FILENAME_RE``).
Any name that does not match is silently skipped, so mis-named images never get
measured. This tool rewrites the fixable names to the canonical form and quarantines
the ones that cannot be parsed.

Canonical target: ``FishID<id>_Samp<n>Size[_Blank].czi``  (``_Blank`` = control).

Nothing here reads or mutates image *content* - decisions are made from the filename
string only. File bytes are never touched; only names change. Every actionable change
is recorded in a manifest CSV so it can be reversed with ``--undo``.

Usage (from project root, with the fish_eggs env Python):
    python scripts/fix_filenames.py                 # DRY RUN (default): print plan, change nothing
    python scripts/fix_filenames.py --apply         # perform the renames/moves
    python scripts/fix_filenames.py --undo output/rename_manifest_<id>.csv   # revert

Folders scanned: the top level of the input dir and its ``ExtraEggDiameterPics``
subfolder. Files that cannot be parsed, or whose canonical target already exists
(a collision), are moved to ``<input_dir>/_needs_review/`` instead of being renamed
or overwritten. ``_needs_review/`` is a subfolder, so the pipeline's non-recursive
``*.czi`` glob never processes it.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.config import Config, DEFAULT
from egg_pipeline.filename import FILENAME_RE
from egg_pipeline.logging_setup import make_logger

REVIEW_DIRNAME = "_needs_review"
# Subfolders (relative to input dir) to scan in addition to the top level.
EXTRA_SUBDIRS = ("ExtraEggDiameterPics",)

# --- Lenient extraction (distinct from the strict FILENAME_RE, which is reused only
#     to recognise already-canonical names that must be left untouched) --------------

# FishID<digits>, tolerating a space after FishID and a parenthesised/dashed id such as
# "(04-02)". Dash groups concatenate ((04-02) -> "0402"); otherwise leading zeros drop.
_FISH_ID_RE = re.compile(r"FishID\s*\(?\s*(\d+)(?:\s*-\s*(\d+))?\s*\)?", re.IGNORECASE)
# "SampleSize1" style: the number sits AFTER "Size" (malformed KIND 3).
_SAMPLE_AFTER_SIZE_RE = re.compile(r"Samp(?:le)?Size(\d+)", re.IGNORECASE)
# "Samp2" / "Sample2" / "samp2" / "SAmp1": the number follows "Samp".
_SAMPLE_RE = re.compile(r"Samp(?:le)?(\d+)", re.IGNORECASE)
# Any casing/typo of "Blank" (Blank, BLank, blank, Blanl) -> control image.
_BLANK_RE = re.compile(r"blan", re.IGNORECASE)


def extract_fish_id(name: str) -> str | None:
    """Fish id as a canonical string, or None if no id is present."""
    m = _FISH_ID_RE.search(name)
    if not m:
        return None
    g1, g2 = m.group(1), m.group(2)
    if g2:                       # "(04-02)" -> "0402" (preserve the written digits)
        return g1 + g2
    return str(int(g1))          # drop any stray leading zeros


def extract_sample(name: str) -> int | None:
    """Sample number, or None if none is present."""
    m = _SAMPLE_AFTER_SIZE_RE.search(name)   # try "SampleSize<n>" first
    if m:
        return int(m.group(1))
    m = _SAMPLE_RE.search(name)              # then "Samp<n>" / "Sample<n>"
    if m:
        return int(m.group(1))
    return None


def canonical_target(name: str) -> str | None:
    """Return the canonical filename for ``name``, or None if it can't be parsed."""
    fid = extract_fish_id(name)
    sample = extract_sample(name)
    if fid is None or sample is None:
        return None
    blank = "_Blank" if _BLANK_RE.search(name) else ""
    return f"FishID{fid}_Samp{sample}Size{blank}.czi"


def is_canonical(name: str) -> bool:
    """True if the pipeline's parser already accepts this name unchanged."""
    return FILENAME_RE.match(name) is not None


# --- Planning --------------------------------------------------------------------

class Action:
    RENAME = "rename"
    REVIEW = "move-review"


def plan_folder(folder: Path, rel: str):
    """Plan actions for one folder. Returns (rows, counts).

    ``rows`` is a list of dicts with keys: folder, old_rel, new_rel, action, reason.
    Only actionable rows (rename / move-review) are returned; canonical files that
    stay put are counted but not listed. ``rel`` is the folder path relative to the
    input dir, used to build portable manifest paths (``"."`` for the top level).
    """
    files = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() == ".czi")

    # Names that will occupy the folder after the run: every already-canonical file
    # stays exactly where it is. Rename targets must not collide with these.
    occupied = {f.name for f in files if is_canonical(f.name)}
    assigned: dict[str, str] = {}   # target name -> source name (first claimant wins)

    rows = []
    n_canonical = n_rename = n_review = 0

    for f in files:
        if is_canonical(f.name):
            n_canonical += 1
            continue

        target = canonical_target(f.name)
        if target is None:
            rows.append(_row(rel, f.name, f"{REVIEW_DIRNAME}/{f.name}",
                             Action.REVIEW, "unparseable (missing id and/or sample)"))
            n_review += 1
            continue

        if target in occupied:
            rows.append(_row(rel, f.name, f"{REVIEW_DIRNAME}/{f.name}",
                             Action.REVIEW, f"target exists: {target}"))
            n_review += 1
            continue
        if target in assigned:
            rows.append(_row(rel, f.name, f"{REVIEW_DIRNAME}/{f.name}",
                             Action.REVIEW, f"duplicate target of {assigned[target]}"))
            n_review += 1
            continue

        assigned[target] = f.name
        new_rel = target if rel == "." else f"{rel}/{target}"
        rows.append(_row(rel, f.name, new_rel, Action.RENAME, "normalized"))
        n_rename += 1

    return rows, dict(canonical=n_canonical, rename=n_rename, review=n_review)


def _row(rel, old_name, new_rel, action, reason):
    old_rel = old_name if rel == "." else f"{rel}/{old_name}"
    return dict(folder=rel, old_rel=old_rel, new_rel=new_rel,
                action=action, reason=reason)


def plan_all(input_dir: Path):
    """Plan the top level plus each present EXTRA_SUBDIRS folder."""
    rows, totals = plan_folder(input_dir, ".")
    for sub in EXTRA_SUBDIRS:
        subdir = input_dir / sub
        if subdir.is_dir():
            r, t = plan_folder(subdir, sub)
            rows += r
            for k, v in t.items():
                totals[k] += v
    return rows, totals


# --- Apply / undo ----------------------------------------------------------------

def apply_rows(rows, input_dir: Path, log):
    for r in rows:
        src = input_dir / r["old_rel"]
        dst = input_dir / r["new_rel"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not src.exists():
            log.warning("MISSING source, skipping: %s", r["old_rel"])
            continue
        if dst.exists():
            log.warning("target exists, skipping (unexpected): %s", r["new_rel"])
            continue
        src.rename(dst)
        log.info("%s: %s -> %s", r["action"], r["old_rel"], r["new_rel"])


def undo_manifest(manifest_path: Path, input_dir: Path, log):
    with open(manifest_path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in reversed(rows):                 # reverse order for safety
        src = input_dir / r["new_rel"]       # current location
        dst = input_dir / r["old_rel"]       # original location
        if not src.exists():
            log.warning("MISSING (already reverted?): %s", r["new_rel"])
            continue
        if dst.exists():
            log.warning("original path occupied, skipping: %s", r["old_rel"])
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
        log.info("undo: %s -> %s", r["new_rel"], r["old_rel"])


def write_manifest(rows, path: Path, log):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["folder", "old_rel", "new_rel",
                                           "action", "reason"])
        w.writeheader()
        w.writerows(rows)
    log.info("wrote manifest %s (%d actionable rows)", path, len(rows))


# --- CLI -------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="Normalize CZI filenames to canonical form")
    ap.add_argument("--input-dir", default=None, help="folder to fix (default: config input_dir)")
    ap.add_argument("--output-dir", default=None, help="where the manifest/log go (default: config output_dir)")
    ap.add_argument("--dry-run", action="store_true",
                    help="explicitly request a dry run (the default; no effect with --apply)")
    ap.add_argument("--apply", action="store_true", help="perform the renames (default is a dry run)")
    ap.add_argument("--undo", default=None, metavar="MANIFEST_CSV",
                    help="revert a previous run from its manifest CSV")
    args = ap.parse_args(argv)

    cfg: Config = DEFAULT
    input_dir = Path(args.input_dir) if args.input_dir else cfg.input_dir
    output_dir = Path(args.output_dir) if args.output_dir else cfg.output_dir

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log = make_logger(output_dir, run_id)

    if args.undo:
        log.info("UNDO from %s (input_dir=%s)", args.undo, input_dir)
        undo_manifest(Path(args.undo), input_dir, log)
        log.info("undo complete")
        return 0

    log.info("scanning %s", input_dir)
    rows, totals = plan_all(input_dir)
    n_rename = sum(1 for r in rows if r["action"] == Action.RENAME)
    n_review = sum(1 for r in rows if r["action"] == Action.REVIEW)

    log.info("plan: canonical(unchanged)=%d  rename=%d  ->review=%d",
             totals["canonical"], n_rename, n_review)
    for r in rows:
        tag = "RENAME" if r["action"] == Action.RENAME else "REVIEW"
        log.info("  [%s] %s -> %s  (%s)", tag, r["old_rel"], r["new_rel"], r["reason"])

    manifest = output_dir / f"rename_manifest_{run_id}.csv"
    write_manifest(rows, manifest, log)

    if not args.apply:
        log.info("DRY RUN - no files changed. Re-run with --apply to perform %d "
                 "renames and %d moves.", n_rename, n_review)
        print(f"\nDRY RUN. manifest={manifest}\n"
              f"canonical={totals['canonical']}  rename={n_rename}  review={n_review}")
        return 0

    log.info("APPLYING %d actions...", len(rows))
    apply_rows(rows, input_dir, log)
    log.info("DONE. manifest (for undo) = %s", manifest)
    print(f"\nAPPLIED. manifest={manifest}\n"
          f"canonical={totals['canonical']}  renamed={n_rename}  moved_to_review={n_review}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
