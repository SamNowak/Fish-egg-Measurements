# Sample output

Illustrative examples of what the pipeline produces. This is a **small excerpt**, not the
full result set — the raw CZI images and the manual ground-truth datasheet are not
distributed with this repository (see the main [README](../../README.md)).

A real run writes everything below to `output/` directly, one timestamped set per run.

| file | what it is |
|---|---|
| `validation_report_20260628_123702.md` | Accuracy report for the 341-image validation run: the chosen diameter definition, the accuracy gate, and every definition's metrics. |
| `metrics_20260628_123702.csv` | The same metrics table in CSV form — one row per (diameter definition × aggregation), aggregate statistics only. |
| `scatter_axis_major_length_mean.png` | Automated vs manual per-image diameter, with the fitted line. |
| `bland_altman_axis_major_length_mean.png` | Bland-Altman agreement plot — checks for size-dependent bias. |
| `measurements_20260727_190640.xlsx` | A **12-image** `--limit` run, showing the three-sheet workbook layout: `per_egg`, `per_photo_diameters`, `per_image_summary`. A full run covers every image in the input folder. |
| `overlays/*.png` | Three annotated overlays — each detected egg outlined and labelled with its measured diameter in mm. A full run writes one per image. |

## Headline result

Over 341 images, `axis_major_length` (per-image mean) against the manual measurements:

- MAE **0.010 mm** after bias correction (0.015 mm raw)
- Pearson r **0.9985**
- slope 0.996 — no scale error
- **100 %** of images within ±0.05 mm

Gate: MAE ≤ 0.05 mm and r ≥ 0.95 → **PASS**.

## Not included

`per_image_<id>.csv` — the per-image join table — is intentionally left out of this
sample: it carries the per-fish manual ground-truth diameters, which are unpublished.
It is written to `output/validation/` on every local run.
