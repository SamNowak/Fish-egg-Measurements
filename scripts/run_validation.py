"""Validate automated measurements against the manual datasheet (the accuracy gate).

Usage:
    python scripts/run_validation.py                 # uses newest measurements_*.xlsx
    python scripts/run_validation.py --xlsx output/measurements_<run_id>.xlsx

Writes to output/validation/:
    metrics_<run_id>.csv          all (diameter def x aggregator) metrics
    per_image_<run_id>.csv        merged per-image auto vs manual table
    bland_altman_<best>.png       Bland-Altman for the best definition
    scatter_<best>.png            auto-vs-manual scatter for the best definition
    validation_report_<run_id>.md human-readable verdict
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.config import DEFAULT
from egg_pipeline import validation as V


def _newest_xlsx(output_dir: Path) -> Path:
    xs = sorted(output_dir.glob("measurements_*.xlsx"))
    if not xs:
        raise SystemExit(f"no measurements_*.xlsx in {output_dir}; run the pipeline first")
    return xs[-1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=None)
    ap.add_argument("--manual-col", default="manual_ave_stored",
                    choices=["manual_ave_stored", "manual_mean_subdiam", "manual_median_subdiam"])
    args = ap.parse_args(argv)
    cfg = DEFAULT

    xlsx = Path(args.xlsx) if args.xlsx else _newest_xlsx(cfg.output_dir)
    run_id = xlsx.stem.replace("measurements_", "")
    vdir = cfg.output_dir / "validation"
    vdir.mkdir(parents=True, exist_ok=True)

    per_egg = pd.read_excel(xlsx, sheet_name="per_egg")
    auto = V.aggregate_auto(per_egg, cfg)
    manual = V.load_manual(cfg)
    merged = auto.merge(manual, on=["fish_num", "subsample_#"], how="inner")
    print(f"merged image-level points: {len(merged)} "
          f"(auto {len(auto)}, manual {len(manual)})")

    merged.to_csv(vdir / f"per_image_{run_id}.csv", index=False)

    results = V.evaluate_all(merged, args.manual_col, cfg)
    mrows = [vars(m) for m in results]
    mdf = pd.DataFrame(mrows).sort_values(["passes_gate", "mae_bias_corrected"],
                                          ascending=[False, True])
    mdf.to_csv(vdir / f"metrics_{run_id}.csv", index=False)

    pd.set_option("display.width", 200)
    print("\n=== Metrics vs", args.manual_col, "(sorted; best first) ===")
    show = ["name", "n", "bias", "mae", "pct_err", "pearson", "spearman",
            "mae_bias_corrected", "slope_auto_on_manual", "ba_slope", "passes_gate"]
    print(mdf[show].to_string(index=False,
          float_format=lambda v: f"{v:.4f}"))

    best = mdf.iloc[0]
    best_name = best["name"]; prop, agg = best_name.split("/")
    col = f"{prop}_{agg}"
    V.bland_altman(merged[col].values, merged[args.manual_col].values,
                   f"Bland-Altman (bias-corrected): {best_name}",
                   vdir / f"bland_altman_{prop}_{agg}.png", bias_correct=True)
    V.scatter_auto_vs_manual(merged[col].values, merged[args.manual_col].values,
                             f"Auto vs manual: {best_name}",
                             vdir / f"scatter_{prop}_{agg}.png")

    gate_ok = bool(best["passes_gate"])
    verdict = "PASS" if gate_ok else "FAIL"

    # Diagnose systematic problems.
    diag = []
    if abs(best["bias"]) > cfg.gate_max_mae_mm:
        diag.append(f"- Constant offset of {best['bias']:+.3f} mm (corrected for the gate). "
                    f"A pure offset points to threshold edge placement, not random error.")
    if abs(best["ba_slope"]) > 0.05:
        diag.append(f"- Size-dependent error: Bland-Altman slope {best['ba_slope']:+.3f} "
                    f"(diff grows with egg size) -> segmentation/scale effect.")
    if abs(best["slope_auto_on_manual"] - 1.0) > 0.05:
        diag.append(f"- auto-vs-manual slope {best['slope_auto_on_manual']:.3f} != 1 "
                    f"-> proportional (scale) error, not just an offset.")
    if not diag:
        diag.append("- No strong systematic offset or size-dependence after bias correction.")

    report = vdir / f"validation_report_{run_id}.md"
    with open(report, "w", encoding="utf-8") as f:
        f.write(f"# Validation report ({run_id})\n\n")
        f.write(f"Image-level comparison points: **{len(merged)}**  \n")
        f.write(f"Manual ground-truth column: `{args.manual_col}`  \n")
        f.write(f"Gate: MAE (bias-corrected) <= {cfg.gate_max_mae_mm} mm AND "
                f"Pearson r >= {cfg.gate_min_pearson}\n\n")
        f.write(f"## Best definition: `{best_name}` -> **{verdict}**\n\n")
        f.write(f"- Pearson r = {best['pearson']:.4f}, Spearman = {best['spearman']:.4f}\n")
        f.write(f"- Raw MAE = {best['mae']:.4f} mm, bias = {best['bias']:+.4f} mm\n")
        f.write(f"- **MAE after bias correction = {best['mae_bias_corrected']:.4f} mm**\n")
        f.write(f"- Mean % error = {best['pct_err']:.2f}%\n")
        f.write(f"- auto = {best['slope_auto_on_manual']:.3f}*manual + "
                f"{best['intercept']:+.3f}\n\n")
        f.write("## Diagnosis\n" + "\n".join(diag) + "\n\n")
        f.write("## All definitions\n\n```\n")
        f.write(mdf[show].to_string(index=False,
                float_format=lambda v: f"{v:.4f}"))
        f.write("\n```\n")

    print(f"\n=== GATE: {verdict} ===")
    print(f"best = {best_name}: MAE_bc={best['mae_bias_corrected']:.4f} mm, "
          f"Pearson={best['pearson']:.4f}, bias={best['bias']:+.4f} mm")
    for d in diag:
        print(d)
    print(f"\nreport: {report}")
    return 0 if gate_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
