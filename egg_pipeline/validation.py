"""Validation: compare automated measurements to the manual datasheet.

Because the manual sheet records 10 individually-measured eggs per subsample with NO
spatial correspondence to image objects, validation is at the IMAGE (subsample) level:
per image we compare an automated aggregate (mean or median of detected eggs) to the
manual per-image average ``sub_diam_ave`` (== mean of the 10 ``sub_diam`` values).

For each diameter definition we report MAE, signed bias, % error, Pearson & Spearman,
and the metrics AFTER constant-bias correction (the gate the user set:
MAE <= 0.05 mm and Pearson r >= 0.95, image level, post bias-correction).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

from .config import Config, DEFAULT


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
def load_manual(cfg: Config = DEFAULT) -> pd.DataFrame:
    """Per-(fish, sample) manual ground truth from the datasheet (never mutated)."""
    df = pd.read_csv(cfg.datasheet_csv, header=1, dtype=str, keep_default_na=False)
    df = df[df["fish_num"].astype(str).str.strip() != ""].copy()
    df["fish_num"] = pd.to_numeric(df["fish_num"], errors="coerce").astype("Int64")
    df["subsample_#"] = pd.to_numeric(df["subsample_#"], errors="coerce").astype("Int64")
    df[cfg.gt_per_egg_col] = pd.to_numeric(df[cfg.gt_per_egg_col], errors="coerce")
    df[cfg.gt_per_image_col] = pd.to_numeric(df[cfg.gt_per_image_col], errors="coerce")

    # Drop per-egg outliers (data-entry errors like 0.002 mm) before re-averaging.
    clean = df[df[cfg.gt_per_egg_col] >= cfg.gt_outlier_min_mm]
    g = clean.groupby(["fish_num", "subsample_#"])
    out = g.agg(
        manual_ave_stored=(cfg.gt_per_image_col, "first"),
        manual_mean_subdiam=(cfg.gt_per_egg_col, "mean"),
        manual_median_subdiam=(cfg.gt_per_egg_col, "median"),
        n_manual=(cfg.gt_per_egg_col, "size"),
    ).reset_index()
    return out


def aggregate_auto(per_egg: pd.DataFrame, cfg: Config = DEFAULT) -> pd.DataFrame:
    """Per-(fish, sample) automated aggregates: mean & median of each diameter def."""
    rows = []
    for (fid, samp), g in per_egg.groupby(["fish_num", "subsample_#"]):
        row = {"fish_num": fid, "subsample_#": samp, "n_auto": len(g)}
        for p in cfg.diameter_props:
            col = f"{p}_mm"
            row[f"{p}_mean"] = g[col].mean()
            row[f"{p}_median"] = g[col].median()
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
@dataclass
class Metrics:
    name: str
    n: int
    bias: float            # mean(auto - manual)
    mae: float             # mean|auto - manual|
    pct_err: float         # mean|auto-manual|/manual * 100
    pearson: float
    spearman: float
    mae_bias_corrected: float
    slope_auto_on_manual: float    # fit auto = slope*manual + intercept (≈1 ideal)
    intercept: float
    ba_slope: float                # Bland-Altman trend: diff vs mean slope (size dependence)
    passes_gate: bool


def compute_metrics(auto: np.ndarray, manual: np.ndarray, name: str,
                    cfg: Config = DEFAULT) -> Metrics:
    auto = np.asarray(auto, float)
    manual = np.asarray(manual, float)
    m = np.isfinite(auto) & np.isfinite(manual)
    auto, manual = auto[m], manual[m]
    n = len(auto)
    diff = auto - manual
    bias = float(diff.mean())
    mae = float(np.abs(diff).mean())
    pct = float((np.abs(diff) / manual * 100).mean())
    pear = float(stats.pearsonr(auto, manual)[0]) if n > 2 else float("nan")
    spear = float(stats.spearmanr(auto, manual)[0]) if n > 2 else float("nan")
    mae_bc = float(np.abs(diff - bias).mean())
    sl, ic = np.polyfit(manual, auto, 1) if n > 2 else (float("nan"), float("nan"))
    mean_ba = (auto + manual) / 2.0
    ba_sl = float(np.polyfit(mean_ba, diff, 1)[0]) if n > 2 else float("nan")
    passes = (mae_bc <= cfg.gate_max_mae_mm) and (pear >= cfg.gate_min_pearson)
    return Metrics(name, n, bias, mae, pct, pear, spear, mae_bc, float(sl), float(ic),
                   ba_sl, bool(passes))


def evaluate_all(merged: pd.DataFrame, manual_col: str,
                 cfg: Config = DEFAULT) -> list[Metrics]:
    """Compute metrics for every (diameter def x aggregator) vs the manual column."""
    results = []
    for p in cfg.diameter_props:
        for agg in ("mean", "median"):
            col = f"{p}_{agg}"
            if col in merged:
                results.append(
                    compute_metrics(merged[col].values, merged[manual_col].values,
                                    f"{p}/{agg}", cfg)
                )
    return results


# --------------------------------------------------------------------------- #
# Plots
# --------------------------------------------------------------------------- #
def bland_altman(auto, manual, title, out_path: Path, bias_correct=True):
    auto = np.asarray(auto, float); manual = np.asarray(manual, float)
    m = np.isfinite(auto) & np.isfinite(manual)
    auto, manual = auto[m], manual[m]
    diff = auto - manual
    if bias_correct:
        diff = diff - diff.mean()
        ylab = "auto - manual (bias-corrected) [mm]"
    else:
        ylab = "auto - manual [mm]"
    mean = (auto + manual) / 2.0
    md, sd = diff.mean(), diff.std()
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(mean, diff, s=14, alpha=0.6)
    for y, ls, lab in [(md, "-", "mean"),
                       (md + 1.96 * sd, "--", "+1.96 SD"),
                       (md - 1.96 * sd, "--", "-1.96 SD")]:
        ax.axhline(y, color="red" if ls == "-" else "gray", ls=ls, lw=1)
        ax.text(ax.get_xlim()[1], y, f" {lab}={y:.3f}", va="center", fontsize=8)
    ax.set_xlabel("mean of auto & manual [mm]"); ax.set_ylabel(ylab)
    ax.set_title(title)
    fig.tight_layout(); out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120); plt.close(fig)


def scatter_auto_vs_manual(auto, manual, title, out_path: Path):
    auto = np.asarray(auto, float); manual = np.asarray(manual, float)
    m = np.isfinite(auto) & np.isfinite(manual)
    auto, manual = auto[m], manual[m]
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.scatter(manual, auto, s=14, alpha=0.6)
    lo = min(auto.min(), manual.min()); hi = max(auto.max(), manual.max())
    ax.plot([lo, hi], [lo, hi], "k--", lw=1, label="y = x")
    sl, ic = np.polyfit(manual, auto, 1)
    xs = np.array([lo, hi]); ax.plot(xs, sl * xs + ic, "r-", lw=1,
                                     label=f"fit: {sl:.3f}x+{ic:.3f}")
    ax.set_xlabel("manual sub_diam_ave [mm]"); ax.set_ylabel("automated [mm]")
    ax.set_title(title); ax.legend(); ax.set_aspect("equal")
    fig.tight_layout(); out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120); plt.close(fig)
