"""Export per-egg diameters alongside the per-photo averages.

Produces, from an existing measurements_*.xlsx:
  output/per_photo_diameters_<run>.csv  one row per photo: manual avg + automated avg
                                        + each egg's diameter (egg_01..egg_NN), left->right
  output/per_egg_diameters_<run>.csv    one row per egg (chosen diameter) + the photo's
                                        automated mean and manual average for comparison
and adds/refreshes a `per_photo_diameters` sheet in the workbook.

Uses the validated diameter definition (config.display_diameter = axis_major_length).
Never touches the original CZI files or datasheet.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.config import DEFAULT
from egg_pipeline import outputs, validation as V


def _newest_xlsx(output_dir: Path) -> Path:
    xs = sorted(output_dir.glob("measurements_*.xlsx"))
    if not xs:
        raise SystemExit(f"no measurements_*.xlsx in {output_dir}; run the pipeline first")
    return xs[-1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=None)
    args = ap.parse_args(argv)
    cfg = DEFAULT
    diam_col = f"{cfg.display_diameter}_mm"

    xlsx = Path(args.xlsx) if args.xlsx else _newest_xlsx(cfg.output_dir)
    run_id = xlsx.stem.replace("measurements_", "")
    per_egg = pd.read_excel(xlsx, sheet_name="per_egg")
    per_image = pd.read_excel(xlsx, sheet_name="per_image_summary")

    # Manual per-photo average for side-by-side comparison.
    manual = V.load_manual(cfg)[["fish_num", "subsample_#", "manual_ave_stored"]]
    manual = manual.rename(columns={"manual_ave_stored": "manual_ave_mm"})
    manual["manual_ave_mm"] = manual["manual_ave_mm"].round(4)

    # --- WIDE: one row per photo, eggs as columns -------------------------------
    wide = outputs.build_per_photo_wide(per_egg, cfg, diam_col=diam_col)
    wide = wide.merge(manual, on=["fish_num", "subsample_#"], how="left")
    egg_cols = [c for c in wide.columns if c.startswith("egg_")]
    wide = wide[["image", "fish_num", "subsample_#", "n_eggs",
                 "manual_ave_mm", "auto_mean_mm", "auto_median_mm"] + egg_cols]
    wide_csv = cfg.output_dir / f"per_photo_diameters_{run_id}.csv"
    wide.to_csv(wide_csv, index=False)

    # --- LONG: one row per egg + the photo's averages ---------------------------
    photo_mean = (per_egg.groupby(["fish_num", "subsample_#"])[diam_col]
                  .mean().round(4).rename("auto_mean_mm").reset_index())
    long = per_egg[["image", "fish_num", "subsample_#", "egg_index",
                    "feret_diameter_max_mm", "axis_major_length_mm",
                    "axis_minor_length_mm", "equivalent_diameter_area_mm"]].copy()
    # Headline 'diameter_mm' = the chosen definition; keep all four named columns too.
    long.insert(4, "diameter_mm", long[diam_col].round(4))
    long = long.merge(photo_mean, on=["fish_num", "subsample_#"], how="left")
    long = long.merge(manual, on=["fish_num", "subsample_#"], how="left")
    long_csv = cfg.output_dir / f"per_egg_diameters_{run_id}.csv"
    long.to_csv(long_csv, index=False)

    # --- refresh the workbook with the wide sheet -------------------------------
    with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
        per_egg.to_excel(xw, sheet_name="per_egg", index=False)
        wide.to_excel(xw, sheet_name="per_photo_diameters", index=False)
        per_image.to_excel(xw, sheet_name="per_image_summary", index=False)

    print(f"run_id={run_id}")
    print(f"wide  -> {wide_csv}  ({wide.shape[0]} photos x {len(egg_cols)} egg cols)")
    print(f"long  -> {long_csv}  ({long.shape[0]} eggs)")
    print(f"xlsx  -> {xlsx} (sheets: per_egg, per_photo_diameters, per_image_summary)")
    print("\nSample (wide, first 3 photos):")
    cols = ["fish_num", "subsample_#", "n_eggs", "manual_ave_mm", "auto_mean_mm"] + egg_cols[:4]
    print(wide[cols].head(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
