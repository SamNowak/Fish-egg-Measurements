"""Outputs: Excel sheet, annotated overlays, per-image summary.

Nothing here writes into the input folder or the original datasheet; everything goes
to ``cfg.output_dir``.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from skimage import measure

from .config import Config, DEFAULT


# --- per-egg ordering / column schema --------------------------------------
ID_COLS = ["image", "fish_num", "subsample_#", "egg_index"]


def build_per_egg_rows(per_egg_df: pd.DataFrame, fish_id: int, sample: int,
                       image_name: str, cfg: Config = DEFAULT) -> pd.DataFrame:
    """Prefix per-egg measurements with the join keys (matches datasheet schema)."""
    df = per_egg_df.copy()
    df.insert(0, "subsample_#", sample)
    df.insert(0, "fish_num", fish_id)
    df.insert(0, "image", image_name)
    return df


def save_overlay(rgb: np.ndarray, labels: np.ndarray, per_egg_df: pd.DataFrame,
                 out_path: Path, cfg: Config = DEFAULT, title: str = "") -> None:
    """Save an annotated overlay: each egg outlined + labelled with index & diameter."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    diam_col = f"{cfg.display_diameter}_mm"

    h, w = labels.shape
    fig, ax = plt.subplots(figsize=(w / 150, h / 150), dpi=150)
    ax.imshow(rgb)
    ax.set_axis_off()

    # contours per egg
    for _, row in per_egg_df.iterrows():
        cx, cy = row["centroid_x_px"], row["centroid_y_px"]
        idx = int(row["egg_index"])
        diam = row.get(diam_col, float("nan"))
        ax.text(cx, cy, f"{idx}\n{diam:.2f}", color="yellow", fontsize=6,
                ha="center", va="center", weight="bold")
    # outline all eggs at once
    for contour in measure.find_contours(labels > 0, 0.5):
        ax.plot(contour[:, 1], contour[:, 0], color="red", linewidth=0.6)

    if title:
        ax.set_title(title, fontsize=8)
    fig.tight_layout(pad=0)
    fig.savefig(out_path, dpi=150, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def per_image_summary_row(per_egg_df: pd.DataFrame, fish_id: int, sample: int,
                          image_name: str, seg, cfg: Config = DEFAULT) -> dict:
    """One summary row per image: egg count + mean/median of each diameter def."""
    row = {
        "image": image_name, "fish_num": fish_id, "subsample_#": sample,
        "n_eggs": int(len(per_egg_df)),
        "n_removed_border": seg.n_removed_border,
        "n_removed_size": seg.n_removed_size,
        "n_removed_shape": seg.n_removed_shape,
        "n_split_watershed": seg.n_split_watershed,
    }
    for p in cfg.diameter_props:
        col = f"{p}_mm"
        vals = per_egg_df[col] if col in per_egg_df else pd.Series(dtype=float)
        row[f"{p}_mean_mm"] = float(vals.mean()) if len(vals) else float("nan")
        row[f"{p}_median_mm"] = float(vals.median()) if len(vals) else float("nan")
    return row


def build_per_photo_wide(per_egg: pd.DataFrame, cfg: Config = DEFAULT,
                         diam_col: str | None = None) -> pd.DataFrame:
    """One row per photo: average + each egg's diameter as egg_01..egg_NN columns.

    Mirrors the manual datasheet layout (per subsample: individual eggs + the average).
    Uses the chosen diameter definition (cfg.display_diameter) by default.
    """
    diam = diam_col or f"{cfg.display_diameter}_mm"
    rows = []
    for (img, fid, samp), g in per_egg.groupby(["image", "fish_num", "subsample_#"]):
        g = g.sort_values("egg_index")     # left -> right
        row = {
            "image": img, "fish_num": fid, "subsample_#": samp,
            "n_eggs": len(g),
            "auto_mean_mm": round(float(g[diam].mean()), 4),
            "auto_median_mm": round(float(g[diam].median()), 4),
        }
        for _, e in g.iterrows():
            row[f"egg_{int(e['egg_index']):02d}_mm"] = round(float(e[diam]), 4)
        rows.append(row)
    df = pd.DataFrame(rows)
    egg_cols = sorted(c for c in df.columns if c.startswith("egg_"))
    head = ["image", "fish_num", "subsample_#", "n_eggs", "auto_mean_mm", "auto_median_mm"]
    return df[head + egg_cols]


def write_excel(per_egg: pd.DataFrame, per_image: pd.DataFrame,
                out_path: Path, cfg: Config = DEFAULT) -> None:
    """Write per-egg, per-photo-wide, and per-image-summary sheets to a NEW workbook."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wide = build_per_photo_wide(per_egg, cfg)
    with pd.ExcelWriter(out_path, engine="openpyxl") as xw:
        per_egg.to_excel(xw, sheet_name="per_egg", index=False)
        wide.to_excel(xw, sheet_name="per_photo_diameters", index=False)
        per_image.to_excel(xw, sheet_name="per_image_summary", index=False)
