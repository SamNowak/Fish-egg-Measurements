"""Run the full measurement pipeline over a folder of CZI images.

Usage (from project root, with the fish_eggs env Python):
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --limit 10          # quick subset
    python scripts/run_pipeline.py --no-overlays       # skip overlay PNGs (faster)

Outputs (under output/):
    measurements_<run_id>.xlsx   per-egg sheet + per-image summary
    overlays/<image>.png         annotated overlay per image
    logs/run_<run_id>.log        full run log
Never writes to the input folder or the original datasheet.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.config import Config, DEFAULT
from egg_pipeline.logging_setup import make_logger
from egg_pipeline.filename import parse_filename
from egg_pipeline.reader import read_czi_gray
from egg_pipeline.segmentation import segment
from egg_pipeline.measurement import measure_eggs
from egg_pipeline import outputs


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fish-egg diameter pipeline")
    ap.add_argument("--input-dir", default=None)
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--limit", type=int, default=None, help="process only first N images")
    ap.add_argument("--pattern", default="*.czi")
    ap.add_argument("--no-overlays", action="store_true")
    args = ap.parse_args(argv)

    cfg = DEFAULT
    if args.input_dir:
        cfg = Config(input_dir=Path(args.input_dir))
    if args.output_dir:
        cfg = Config(input_dir=cfg.input_dir, output_dir=Path(args.output_dir))

    np.random.seed(cfg.random_seed)
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    log = make_logger(cfg.output_dir, run_id)

    log.info("RUN %s starting", run_id)
    log.info("config: %s", cfg.as_dict())

    files = sorted(Path(cfg.input_dir).glob(args.pattern))
    if args.limit:
        files = files[: args.limit]
    log.info("found %d CZI files in %s", len(files), cfg.input_dir)

    per_egg_frames = []
    summary_rows = []
    overlay_dir = cfg.output_dir / "overlays"
    n_ok = n_skip = n_err = 0
    t0 = time.time()

    for i, fpath in enumerate(files, 1):
        pn = parse_filename(fpath)
        if pn is None:
            log.warning("[%d/%d] SKIP unparseable name: %s", i, len(files), fpath.name)
            n_skip += 1
            continue
        if pn.is_control:
            log.warning("[%d/%d] SKIP control image: %s", i, len(files), fpath.name)
            n_skip += 1
            continue
        try:
            res = read_czi_gray(fpath, cfg)
            for w in res.warnings:
                log.warning("[%d/%d] %s: %s", i, len(files), pn.filename, w)
            seg = segment(res.gray, res.um_per_px, cfg)
            df = measure_eggs(seg.labels, res.um_per_px, cfg)
            rows = outputs.build_per_egg_rows(df, pn.fish_id, pn.sample, pn.filename, cfg)
            per_egg_frames.append(rows)
            summary_rows.append(
                outputs.per_image_summary_row(df, pn.fish_id, pn.sample, pn.filename, seg, cfg)
            )
            flag = ""
            if cfg.warn_if_egg_count_differs and seg.n_eggs != cfg.expected_eggs_per_image:
                flag = f"  *** n_eggs={seg.n_eggs} (expected {cfg.expected_eggs_per_image})"
            log.info("[%d/%d] %s eggs=%d border-=%d size-=%d shape-=%d split=%d%s",
                     i, len(files), pn.filename, seg.n_eggs, seg.n_removed_border,
                     seg.n_removed_size, seg.n_removed_shape, seg.n_split_watershed, flag)
            if not args.no_overlays:
                outputs.save_overlay(
                    res.rgb, seg.labels, df, overlay_dir / f"{fpath.stem}.png", cfg,
                    title=f"{pn.filename}  (fish {pn.fish_id}, samp {pn.sample}, n={seg.n_eggs})",
                )
            n_ok += 1
        except Exception as e:
            log.exception("[%d/%d] ERROR on %s: %s", i, len(files), pn.filename, e)
            n_err += 1

    if not per_egg_frames:
        log.error("no images produced measurements; aborting")
        return 1

    per_egg = pd.concat(per_egg_frames, ignore_index=True)
    per_image = pd.DataFrame(summary_rows)
    xlsx_path = cfg.output_dir / f"measurements_{run_id}.xlsx"
    outputs.write_excel(per_egg, per_image, xlsx_path, cfg)

    dt = time.time() - t0
    log.info("DONE ok=%d skip=%d err=%d eggs_total=%d in %.1fs",
             n_ok, n_skip, n_err, len(per_egg), dt)
    log.info("wrote %s", xlsx_path)
    log.info("overlays in %s", overlay_dir if not args.no_overlays else "(skipped)")
    print(f"\nrun_id={run_id}\nxlsx={xlsx_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
