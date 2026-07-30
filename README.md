# Fish-Egg Diameter Measurement

Automated measurement of fish-egg diameters from CZI microscopy images, validated against
manually measured ground truth. Built to speed up egg-diameter measurement for a fisheries
fecundity study (Sauger, *Sander canadensis*, and Walleye, *Sander vitreus*).

> **Status:** validation gate passed (see [Validation](#validation)). Segmentation is
> classical (no GPU / no deep learning required at current accuracy), with a documented
> seam for a learned segmenter if contamination ever increases.

<!-- Optional badges — edit or remove. Don't claim CI you don't run. -->
<!-- ![Python](https://img.shields.io/badge/python-3.13-blue) ![License](https://img.shields.io/badge/license-TBD-lightgrey) -->

---

## What this does

Microscopy images each contain ~10 well-separated fish eggs. For every image the pipeline:

1. Reads the CZI file to a 2-D grayscale array and recovers the physical pixel size from
   metadata (no scale-bar detection needed).
2. Segments eggs (darker than background) into a labelled image.
3. Measures each egg's diameter in millimetres under four definitions, ordered left→right.
4. Writes per-egg, per-photo, and per-image outputs, plus annotated overlays.
5. Validates the automated means against the manual datasheet and reports error metrics
   against an accuracy gate.

The headline diameter metric is the best-fit ellipse **major axis length**
(`axis_major_length`), which most closely reproduces the manual "longest diameter"
measurement. All four definitions are recorded per egg so the choice can be revisited.

---

## Validation

Comparison is **image-level aggregate**: the mean diameter of detected eggs vs. the manual
per-photo average (`sub_diam_ave`). There is no per-egg correspondence between an image and
the datasheet, so per-egg comparison is not possible by design.

**Gate (user-set):** MAE ≤ 0.05 mm **and** Pearson r ≥ 0.95, after constant-bias
correction. **Result: PASS** (passes with and without bias correction).

Full 341-image run, `axis_major_length` (per-image mean):

| Metric | Value |
|---|---|
| MAE (raw) | **0.015 mm** |
| MAE (bias-corrected) | 0.010 mm |
| Pearson r | **0.9985** (Spearman 0.9950) |
| Signed bias | −0.012 mm |
| Mean % error | 0.96 % |
| Auto-vs-manual slope | 0.996 (≈ 1:1, no scale error) |
| Bland–Altman slope | −0.002 (no size dependence) |
| Images within ±0.05 mm | **100 %** (median \|diff\| 0.015 mm, max 0.049 mm) |

`feret_diameter_max` is a close second (~+0.024 mm high); `equivalent_diameter_area` reads
~0.094 mm low (still passes after bias correction). Reports and Bland–Altman / scatter plots
are written to `output/validation/`.

---

## Data availability

**The raw data is not distributed with this repository.** The CZI microscopy images and the
manual ground-truth datasheet belong to an ongoing fisheries fecundity study and are kept
private; this repository contains the measurement code only.

To run the pipeline you supply your own copies, in the two locations the code expects
(both configured in [`egg_pipeline/config.py`](egg_pipeline/config.py), lines 18–20):

| Path | What goes there |
|---|---|
| `AEL Fecundity/` | The `.czi` images, named `FishID<id>_Samp<n>Size<extra>.czi`. |
| `sauger_fecundity_datasheet.csv` | The manual ground-truth CSV (only needed for `run_validation.py` and `export_egg_diameters.py`; measurement alone does not require it). |

Both paths are git-ignored, so adding your data will not dirty the working tree.

Without the images, `python -m pytest tests/ -q` still runs: the data-dependent tests skip
and the synthetic ones (filename parsing, calibration extraction, measurement geometry)
pass. See [`output/sample/`](output/sample/) for what a real run produces — an accuracy
report, the validation plots, a small measurements workbook, and three annotated overlays.

---

## Installation

> **Source of truth for dependencies is `requirements.txt`.** The commands below recreate
> the conda environment the original notebook used. Pin to your exact patch version if you
> need bit-for-bit reproducibility (the verified environment used Python 3.13.14).

```bash
git clone <YOUR_REPO_URL>
cd <repo>

conda create -n fish_eggs python=3.13
conda activate fish_eggs
pip install -r requirements.txt
```

Based on the pipeline's functionality, the key dependencies are `czifile` (CZI reader),
`scikit-image` (segmentation + region measurement), `numpy`, `pandas`, `openpyxl`
(Excel output), `matplotlib` (validation plots), and `pytest` (tests). **See
`requirements.txt` for the pinned, authoritative list.** A learned segmenter
(Cellpose-SAM) is *not* installed and *not* required at current accuracy.

**Portability note:** the original notes referenced an absolute Windows interpreter path.
For a cloned repo, prefer the named conda env above (`conda activate fish_eggs`) so the
commands work cross-platform rather than depending on a hardcoded path.

---

## Usage

From the project root, with `fish_eggs` activated (`python` below = that environment's
interpreter):

```bash
python -m pytest tests/ -q                  # unit tests (reader, calibration, filename)

python scripts/run_pipeline.py              # measure all images -> output/measurements_<id>.xlsx
python scripts/run_pipeline.py --limit 12   # quick subset

python scripts/run_validation.py            # validate newest run against the gate
python scripts/export_egg_diameters.py      # per-photo (eggs as cols) + per-egg CSVs vs manual
```

`run_pipeline.py` writes the `per_photo_diameters` sheet automatically; the CSVs and the
manual comparison come from `export_egg_diameters.py`.

---

## Inputs

| Input | Notes |
|---|---|
| CZI images (`./AEL Fecundity/`) | 1080 × 1920 × 3, uint8 BGR (`bgr24`), single scene, no Z/T/C/mosaic. Reader reverses BGR→RGB then converts to grayscale. The validation set was 341 images; the study set has since grown past 1300. |
| `sauger_fecundity_datasheet.csv` | Ground truth. Real header is on line 2 (`header=1`). 4770 rows = 477 `(fish_num, subsample_#)` pairs × 10 eggs. `sub_diam` = per-egg mm; `sub_diam_ave` = per-photo average. `Column1`/`Column2` are an undocumented near-duplicate and are ignored. |

**Calibration:** pixel size comes from the CZI `Scaling/Items/Distance` metadata (stored in
metres, ×1e6 → microns). The reader reads it **per file** and uses that file's own value, so
mixed acquisition zooms measure correctly. The 341-image validation set was uniform at
11.116831 µm/px; the expanded set spans several magnifications (5.7–12.7 µm/px), which the
reader logs as a deviation warning. Treat any aggregate that mixes magnifications with care.
The burned-in scale bar is *not* used.

**Filename pattern:** `FishID<id>_Samp<n>Size<extra>.czi`
(regex `^FishID(\d+)_Samp(\d+)Size(.*?)\.+czi$`). All 341 match (including a double-dot edge
case, `FishID10_Samp1Size..czi`). `_Blank` = control image (skipped).

> **Data integrity (do not change):** never modify the original CZI files or the datasheet.
> Read into memory / work on copies only. All outputs go under `output/`.

---

## Outputs

All written under `output/`:

| File | Contents |
|---|---|
| `measurements_<id>.xlsx` | 3 sheets: `per_egg` (one row per egg, all 4 diameter definitions, left→right), `per_photo_diameters` (per photo: averages + `egg_01`..`egg_10`), `per_image_summary` (counts + mean/median per definition). |
| `per_photo_diameters_<id>.csv` | Wide, mirrors the manual datasheet layout: per photo, `manual_ave` + `auto_mean` + each egg for the chosen definition. |
| `per_egg_diameters_<id>.csv` | Long: one row per egg, chosen `diameter_mm` + all 4 definitions + the photo's auto mean + manual average. |
| `overlays/<image>.png` | Annotated overlays labelled with the chosen metric. |
| `validation/*` | Validation report + Bland–Altman / scatter PNGs. |
| `logs/run_<id>.log` | Timestamped per-run log. |

---

## Project structure

```
egg_pipeline/
  config.py         all tunable parameters (Config dataclass; DEFAULT instance)
  logging_setup.py  timestamped per-run logger
  filename.py       parse FishID / sample number
  reader.py         CZI -> 2-D grayscale + microns/pixel (no source mutation)
  segmentation.py   grayscale -> labelled eggs; segment() dispatches on cfg.seg_method
  measurement.py    labels -> per-egg diameters in mm (4 definitions), left->right
  outputs.py        Excel workbook, annotated overlays, per-image summary
  validation.py     join to manual data, error metrics, accuracy gate
scripts/
  run_pipeline.py
  run_validation.py
  export_egg_diameters.py
  fix_filenames.py  normalize non-canonical filenames (dry-run by default, reversible)
tests/
  test_reader.py  test_calibration.py  test_filename.py
  test_measurement.py  test_fix_filenames.py
```

`segment()` returns an integer label image regardless of method, so a learned segmenter
(Cellpose-SAM) can be dropped in behind the same interface (seam marked in
`segmentation.py`).

---

## Configuration

All tunable parameters live in `egg_pipeline/config.py` (single source of truth). Notable:

- `seg_method` — selects the segmentation backend.
- `display_diameter` — set to `axis_major_length` (chosen metric for overlays).
- `min_egg_solidity = 0.92` — drops dark fibrous debris (see Limitations).
- `random_seed` — runs are deterministic with pinned dependencies.

---

## Known limitations

- **Border-touching eggs are excluded** (a partial egg gives a wrong diameter). 47/341
  images (14 %) yield 8–9 eggs instead of 10; 294 images give exactly 10; no image
  over-detects. Acceptable for the aggregate mean — Bland–Altman shows no size dependence.
- **Dark fibrous debris** (ovarian tissue / mucus strands at the same intensity as eggs)
  could bridge or elongate eggs in a few images and inflate `axis_major_length`. Handled by
  the solidity filter (clean eggs ≥ 0.98, debris 0.64–0.91). For heavier contamination, use
  the Cellpose-SAM seam in `segmentation.py`.
- **Rare manual data-entry outliers** (`sub_diam` < 0.5 mm) are excluded when re-averaging.
- **The datasheet filename is a misnomer:** it contains both Sauger and Walleye records.
  Join key is `(fish_num, subsample_#)`; no `fish_num` collides across species.

---

## Reproducibility

- Deterministic: fixed seed (`config.random_seed`) and pinned dependencies.
- Every run writes a timestamped log to `output/logs/run_<id>.log`.
- Originals are never mutated; all derived artifacts live under `output/`.
