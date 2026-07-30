"""Unit tests for measurement: left->right ordering and unit conversion."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.measurement import measure_eggs  # noqa: E402
from egg_pipeline.config import DEFAULT  # noqa: E402


def _three_disks():
    """A label image with three disks at increasing x (out of label order)."""
    img = np.zeros((200, 600), dtype=int)
    centers = [(100, 500), (100, 100), (100, 300)]  # deliberately NOT left->right
    rr = 30
    for lbl, (cy, cx) in enumerate(centers, start=1):
        y, x = np.ogrid[:200, :600]
        img[(y - cy) ** 2 + (x - cx) ** 2 <= rr ** 2] = lbl
    return img


def test_left_to_right_ordering():
    df = measure_eggs(_three_disks(), DEFAULT.expected_um_per_px, DEFAULT)
    assert list(df["egg_index"]) == [1, 2, 3]
    xs = df["centroid_x_px"].values
    assert np.all(np.diff(xs) > 0), "eggs must be ordered left->right by centroid x"


def test_diameter_units_are_mm_and_reasonable():
    df = measure_eggs(_three_disks(), DEFAULT.expected_um_per_px, DEFAULT)
    # radius 30 px -> diameter 60 px; * 11.1168 um/px / 1000 ~= 0.667 mm
    expected_mm = 60 * DEFAULT.expected_um_per_px / 1000.0
    for col in ["equivalent_diameter_area_mm", "axis_major_length_mm"]:
        assert np.allclose(df[col], expected_mm, atol=0.05), col


def test_empty_label_image_returns_empty_frame():
    df = measure_eggs(np.zeros((50, 50), dtype=int), DEFAULT.expected_um_per_px, DEFAULT)
    assert len(df) == 0
    assert "axis_major_length_mm" in df.columns
