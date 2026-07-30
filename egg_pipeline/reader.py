"""CZI reader: load a CZI to a single 2-D grayscale array + microns/pixel.

Source files are never mutated; we read into memory only. Verified format (Phase 0):
1080x1920x3 uint8 BGR (``bgr24``), single scene, no Z/T/C/M. We reverse BGR->RGB,
then convert to grayscale. Calibration (microns/pixel) is read from the CZI
``Scaling/Items/Distance`` metadata (stored in METRES) and validated, not assumed.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from czifile import CziFile
from skimage import color

from .config import Config, DEFAULT


class CalibrationError(ValueError):
    """Raised when pixel-size calibration cannot be extracted from a CZI."""


@dataclass
class ReadResult:
    gray: np.ndarray          # 2-D float64 in [0, 1]
    rgb: np.ndarray           # H x W x 3 uint8 (for overlays)
    um_per_px: float          # isotropic microns/pixel used for measurement
    um_per_px_axes: dict      # raw per-axis values from metadata
    source: Path
    warnings: list = field(default_factory=list)


def extract_um_per_px(metadata_xml: str) -> dict:
    """Parse CZI Scaling metadata -> {axis: microns/pixel}. Values stored in metres."""
    root = ET.fromstring(metadata_xml)
    out: dict = {}
    for dist in root.iter("Distance"):
        axis = dist.get("Id")
        v = dist.find("Value")
        if axis in ("X", "Y", "Z") and v is not None and v.text:
            try:
                out[axis] = float(v.text) * 1e6   # metres -> microns
            except ValueError:
                pass
    return out


def _to_gray(rgb: np.ndarray, method: str) -> np.ndarray:
    if method == "rgb2gray":
        return color.rgb2gray(rgb)               # luminance, float in [0, 1]
    if method in ("R", "G", "B"):
        idx = {"R": 0, "G": 1, "B": 2}[method]
        return rgb[..., idx].astype(np.float64) / 255.0
    raise ValueError(f"unknown grayscale_method: {method!r}")


def read_czi_gray(path, cfg: Config = DEFAULT) -> ReadResult:
    """Load a CZI into grayscale + calibration without mutating the source file."""
    path = Path(path)
    warnings: list = []
    with CziFile(str(path)) as czi:
        xa = czi.asxarray()                      # dims ('Y','X','S'); S = BGR samples
        arr = np.asarray(xa)
        meta = czi.metadata()
    if arr.ndim != 3 or arr.shape[-1] != 3:
        raise ValueError(f"{path.name}: expected H x W x 3 BGR, got {arr.shape}")

    rgb = arr[..., ::-1].copy()                  # BGR -> RGB (copy: leave source untouched)
    gray = _to_gray(rgb, cfg.grayscale_method)

    axes = extract_um_per_px(meta)
    if "X" not in axes:
        raise CalibrationError(f"{path.name}: no X pixel size in CZI Scaling metadata")
    x_um, y_um = axes["X"], axes.get("Y", axes["X"])

    if cfg.require_isotropic and abs(x_um - y_um) > cfg.um_per_px_tol:
        warnings.append(f"anisotropic pixels X={x_um:.5f} Y={y_um:.5f} um/px")
    if abs(x_um - cfg.expected_um_per_px) > cfg.um_per_px_tol:
        warnings.append(
            f"calibration {x_um:.5f} um/px deviates from expected "
            f"{cfg.expected_um_per_px:.5f}"
        )

    um_per_px = float((x_um + y_um) / 2.0)
    return ReadResult(
        gray=gray, rgb=rgb, um_per_px=um_per_px,
        um_per_px_axes=axes, source=path, warnings=warnings,
    )
