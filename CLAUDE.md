# CLAUDE.md — Fish-egg diameter measurement

Automated measurement of fish-egg diameters from CZI microscopy images, validated
against manually measured ground truth. This file records **verified facts** so context
survives between sessions. Update it when a fact is re-verified or changes.

## How to run
The ONLY interpreter with the needed packages is the conda env the original notebook used:
`C:\Users\nowak\miniconda3\envs\fish_eggs\python.exe` (Python 3.13.14). The system `python`
(3.14) and the standalone 3.13 have **no** scientific packages.

**Activate the env first, then use `python`** (NOT `py`/`PY` — the Windows `py` launcher
ignores conda activation and runs Python 3.14, which has no numpy):

```
conda activate fish_eggs
# from the project root:
python -m pytest tests/ -q              # unit tests (reader, calibration, filename)
python scripts/run_pipeline.py          # measure all images -> output/measurements_<id>.xlsx
python scripts/run_pipeline.py --limit 12   # quick subset
python scripts/run_validation.py        # validate newest run against the gate
python scripts/export_egg_diameters.py  # per-photo (eggs as cols) + per-egg CSVs vs manual
```

If you'd rather not activate, call the env's python by full path, e.g.:
`"C:\Users\nowak\miniconda3\envs\fish_eggs\python.exe" scripts\run_pipeline.py`

## Output files (under output/)
- `measurements_<id>.xlsx` — 3 sheets: `per_egg` (one row per egg, all 4 diameter defs,
  left->right), `per_photo_diameters` (one row per photo: averages + egg_01..egg_10),
  `per_image_summary` (counts + mean/median per def).
- `per_photo_diameters_<id>.csv` — wide: per photo, manual_ave + auto_mean + each egg
  (egg_01..egg_10) for the chosen definition. Mirrors the manual datasheet layout.
- `per_egg_diameters_<id>.csv` — long: one row per egg, `diameter_mm` (chosen) + all 4
  defs + the photo's auto mean + manual average.
- `overlays/<image>.png`, `validation/*`, `logs/run_<id>.log`.
The pipeline writes the per_photo_diameters sheet automatically; the CSVs + manual
comparison come from `export_egg_diameters.py`.

## Engineering rules (non-negotiable)
- **Never** modify the original CZI files or `sauger_fecundity_datasheet.csv`. Read into
  memory / work on copies only. All outputs go under `output/`.
- All tunable parameters live in `egg_pipeline/config.py` (single source of truth).
- Deterministic: fixed seed (`config.random_seed`), pinned deps.
- Every run writes a timestamped log to `output/logs/run_<id>.log`.

## Architecture (modular, testable)
```
egg_pipeline/
  config.py        all tunable parameters (Config dataclass; DEFAULT instance)
  logging_setup.py timestamped per-run logger
  filename.py      parse FishID / sample number
  reader.py        CZI -> 2-D grayscale + microns/pixel (no source mutation)
  segmentation.py  grayscale -> labelled eggs; segment() dispatches on cfg.seg_method
  measurement.py   labels -> per-egg diameters in mm (4 definitions), left->right order
  outputs.py       Excel workbook, annotated overlays, per-image summary
  validation.py    join to manual data, error metrics, accuracy gate
scripts/run_pipeline.py, scripts/run_validation.py, scripts/fix_filenames.py
tests/   test_reader.py, test_calibration.py, test_filename.py, test_fix_filenames.py
```
Segmentation is swappable: `segment()` returns an integer label image regardless of
method, so a learned segmenter (Cellpose-SAM) can be dropped in behind the same
interface (seam marked in `segmentation.py`; not installed/needed at current accuracy).

## Verified facts (Phase 0, 2026-06-28)

### CZI images — `./AEL Fecundity/`
- 341 files. **All uniform**: 1080 x 1920 x 3, **uint8 BGR** (`bgr24`), single scene,
  no Z/T/C/mosaic. NOT 16-bit grayscale. Reader reverses BGR->RGB then `rgb2gray`.
- Eggs are **darker than background**; ~10 well-separated eggs per image (matches the
  10 manually-measured eggs per subsample). Mostly non-touching (watershed rarely fires).
- A burned-in scale bar + scratches exist in some images; the size filter rejects them.
  We do NOT use the scale bar — calibration comes from metadata.
- czifile 2026.6.12 API: use `CziFile.asxarray()` (dims `('Y','X','S')`, S=BGR) and
  `.metadata()` (XML). There is **no** `.axes`/`.shape`/`.dtype` attribute.

### Calibration
- Pixel size from CZI `Scaling/Items/Distance` (stored in **metres**, ×1e6 -> microns).
- **11.116831 µm/px, identical across all 341 files**, isotropic. No scale-bar
  detection needed. Reader reads it per file and asserts it is within tolerance.

### Filename pattern
- `FishID<id>_Samp<n>Size<extra>.czi`; regex `^FishID(\d+)_Samp(\d+)Size(.*?)\.+czi$`.
  All 341 match. `FishID10_Samp1Size..czi` has a double dot (handled by `\.+`).
  `_Blank` = control image (skipped). 3 fish have missing samples (5, 55, 131).

## Dataset expansion + filename normalization (2026-07-27)
The `AEL Fecundity/` folder has grown well beyond the Phase-0 341: **1307 top-level `.czi`**
files. 320 carried non-canonical names (`EggDiams` junk token, missing `Size`, `SampleSize`
wording, casing/typo variants, a parenthesised id `(04-02)`, a space-in-name) so the pipeline
silently **skipped** them. `scripts/fix_filenames.py` normalizes names to the canonical form
(filename string only — never touches pixels) and quarantines unfixables:
- `python scripts/fix_filenames.py` — dry run (default); `--apply` to perform; `--undo <manifest.csv>`
  to revert. Every actionable change is logged to `output/rename_manifest_<id>.csv` (old→new, reversible).
- Result of the 2026-07-27 apply: 985 unchanged, **320 renamed**, **8 → `AEL Fecundity/_needs_review/`**
  (5 unparseable: no id/sample — `Untitled63.czi`, `FishID_Samp[123]_Blank.czi`, `FishIDEggDiamsSamp3.czi`;
  + 3 `ExtraEggDiameterPics` no-`Size` blanks whose `…Size_Blank.czi` twin already existed = collisions).
  After apply, **all 1302 top-level files parse** (`_needs_review/` is a subfolder, so the non-recursive
  `*.czi` glob ignores it). `ExtraEggDiameterPics/` (subfolder, not globbed) is left with its 3 canonical files.

### ⚠ Calibration is NO LONGER uniform in the expanded set
The Phase-0 "11.117 µm/px across all files" holds only for the original subset. Across the current
1302 files there are **≥7 distinct pixel sizes** (metadata-verified): 11.117 (796), 10.726 (300),
12.711 (126), 5.672 (30), 10.944 (21), 12.03 (18), 11.115 (10), 7.636 (1) — **496 files (216 measured)
deviate** from 11.117. This is intrinsic CZI metadata (different acquisition zooms), unrelated to naming.
Measurement is still correct: the reader uses each file's **own** `um_per_px` (`reader.py:86`) and only
*warns* on deviation. BUT `tests/test_calibration.py::test_real_files_have_expected_isotropic_calibration`
asserts the old single-value invariant and now **fails** — that assertion is stale for the expanded
dataset, not a regression from the rename. Revisit before trusting any cross-magnification aggregate.

### Datasheet — `sauger_fecundity_datasheet.csv`
- Excel export padded to ~1.05M empty rows. **Real header is line 2** -> `header=1`.
- 4770 real rows = 477 `(fish_num, subsample_#)` pairs × **exactly 10 eggs each**.
- **`sub_diam`** = per-egg diameter in **mm** (ground truth). **`sub_diam_ave`** =
  per-photo average (= mean of the 10 `sub_diam`; verified 474/474). `Column1`/`Column2`
  are an undocumented near-duplicate and are intentionally **ignored**.
- Join key `(fish_num, subsample_#)`; no fish_num collides across species. All 341
  images join to a datasheet row -> **341 image-level comparison points**. Both Sauger
  and Walleye present (file name is a misnomer).

## Chosen diameter definition — `axis_major_length` (per-image mean)
The manual measurement corresponds to each egg's **longest diameter**. Over the full
341-image validation, the best-fit ellipse **`axis_major_length`** matches best:

| metric | value |
|---|---|
| MAE (raw) | **0.015 mm** |
| MAE (bias-corrected) | 0.010 mm |
| Pearson r | **0.9985** (Spearman 0.9950) |
| signed bias | −0.012 mm |
| mean % error | 0.96 % |
| auto-vs-manual slope | 0.996 (≈ 1:1, no scale error) |
| Bland-Altman slope | −0.002 (no size dependence) |
| images within ±0.05 mm | **100 %** (median |diff| 0.015 mm, max 0.049 mm) |

`feret_diameter_max` is a close second but runs ~+0.024 mm high. `equivalent_diameter_area`
reads ~0.094 mm low (it still passes after bias correction). All four are recorded per egg
in the Excel output so the choice can be revisited. `config.display_diameter` is set to
`axis_major_length` so overlays label the chosen metric.

## Validation & accuracy gate — PASSED
- Comparison is necessarily **image-level aggregate** (mean of detected eggs vs manual
  `sub_diam_ave`) — there is no per-egg correspondence between image and sheet.
- **Gate (user-set): MAE ≤ 0.05 mm AND Pearson r ≥ 0.95, after constant-bias correction.**
- Result: **MAE 0.010 mm, Pearson 0.9985 → PASS** (also passes without bias correction;
  100% of images within ±0.05 mm).
- See `output/validation/validation_report_<id>.md` + the Bland-Altman / scatter PNGs.

## Known limitations
- Border-touching eggs are excluded (partial -> wrong diameter), so 47/341 images (14%)
  yield 8–9 eggs vs the manual 10 (294 images = exactly 10; 0 images over-detect).
  Acceptable for the aggregate mean — Bland-Altman shows no size dependence.
- **Dark fibrous debris** (ovarian tissue/mucus strands of the same intensity as eggs)
  used to bridge/elongate eggs in ~3 images (e.g. FishID5_Samp1) and inflate
  `axis_major_length`. **Handled** by a solidity filter (`config.min_egg_solidity = 0.92`,
  applied after watershed): clean eggs have solidity ≥ 0.98, debris blobs 0.64–0.91, so it
  drops the debris and leaves clean eggs untouched. After it, all 341 images are within
  ±0.05 mm. For heavier contamination, the Cellpose-SAM seam in `segmentation.py` remains.
- Manual `sub_diam` has rare data-entry outliers (<0.5 mm); excluded when re-averaging.
