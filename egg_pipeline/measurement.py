"""Measurement: labelled eggs -> per-egg diameters in millimetres.

For every egg we record FOUR diameter definitions (Phase 5 chooses the best match
to the manual data; none is hard-coded as "the" diameter):
    feret_diameter_max, axis_major_length, axis_minor_length, equivalent_diameter_area

All properties are computed in pixels then converted to mm with the per-file
calibration: ``mm = px * um_per_px / 1000``. Every diameter listed is a linear length
(or area-equivalent linear length), so a single linear scale factor is exact.

Eggs are ordered LEFT -> RIGHT by centroid x (per user request) and given a 1-based
``egg_index`` in that order.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from skimage import measure

from .config import Config, DEFAULT


def measure_eggs(labels: np.ndarray, um_per_px: float, cfg: Config = DEFAULT) -> pd.DataFrame:
    """Return one row per egg with all diameter definitions (mm), ordered left->right."""
    if labels.max() == 0:
        cols = (["egg_index", "centroid_x_px", "centroid_y_px", "area_px", "area_mm2"]
                + [f"{p}_mm" for p in cfg.diameter_props])
        return pd.DataFrame(columns=cols)

    base = ["label", "centroid", "area", "bbox"]
    table = measure.regionprops_table(
        labels, properties=base + list(cfg.diameter_props)
    )
    df = pd.DataFrame(table)

    scale = um_per_px / 1000.0          # px -> mm (linear)
    for name in cfg.diameter_props:
        df[f"{name}_mm"] = df[name] * scale

    df["area_px"] = df["area"]
    df["area_mm2"] = df["area"] * (um_per_px ** 2) / 1e6
    df["centroid_y_px"] = df["centroid-0"]   # row
    df["centroid_x_px"] = df["centroid-1"]   # col

    # Left -> right ordering.
    df = df.sort_values("centroid_x_px", kind="stable").reset_index(drop=True)
    df.insert(0, "egg_index", np.arange(1, len(df) + 1))

    keep = (["egg_index", "centroid_x_px", "centroid_y_px",
             "bbox-0", "bbox-1", "bbox-2", "bbox-3", "area_px", "area_mm2"]
            + [f"{p}_mm" for p in cfg.diameter_props])
    return df[keep]
