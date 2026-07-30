"""Single source of truth for every tunable parameter in the pipeline.

Nothing in the other modules hard-codes a threshold, size limit, or path; they all
read it from here (or from a Config instance passed in). Change behaviour here only.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path

# Project root = parent of the egg_pipeline package directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    # ---- Paths (all resolved relative to PROJECT_ROOT) ----------------------
    input_dir: Path = PROJECT_ROOT / "AEL Fecundity"
    datasheet_csv: Path = PROJECT_ROOT / "sauger_fecundity_datasheet.csv"
    output_dir: Path = PROJECT_ROOT / "output"

    # ---- Determinism -------------------------------------------------------
    random_seed: int = 1504

    # ---- Calibration -------------------------------------------------------
    # Expected microns/pixel from CZI Scaling metadata. We READ it per file and
    # assert it is within tolerance of this value; we never blindly trust this
    # constant. If a file's calibration deviates, it is logged and (optionally) skipped.
    expected_um_per_px: float = 11.116831196030338
    um_per_px_tol: float = 0.01            # absolute tolerance (microns/pixel)
    require_isotropic: bool = True         # X and Y pixel size must match

    # ---- Reader ------------------------------------------------------------
    # CZI files are 8-bit BGR (bgr24). Reader reverses BGR->RGB then converts to
    # grayscale. "rgb2gray" = luminance; or pick a single channel "R"/"G"/"B".
    grayscale_method: str = "rgb2gray"

    # ---- Segmentation (method is swappable behind segment()) ---------------
    # "otsu" -> threshold + cleanup (+ optional watershed). Leave seam for "cellpose".
    seg_method: str = "otsu"
    threshold_method: str = "otsu"         # "otsu" only for now
    # Eggs are DARKER than background -> foreground = gray < threshold.
    foreground_is_dark: bool = True

    # Morphological cleanup (radius in pixels for disk structuring element).
    morph_open_radius: int = 2
    morph_close_radius: int = 2
    fill_holes: bool = True                # eggs have specular/bright centres

    # Size filter expressed in physical units (mm^2). Converted to pixels using
    # the per-file calibration so it is robust to any future scale change.
    min_egg_area_mm2: float = 0.5          # ~ >0.8 mm diameter
    max_egg_area_mm2: float = 8.0          # ~ <3.2 mm diameter (merged-blob guard)

    # Shape filter: drop objects that are not convex/egg-shaped. Dark fibrous debris
    # (ovarian tissue/mucus strands) of the same intensity as eggs gets thresholded
    # together with an egg, leaving a tail/protrusion that inflates axis_major_length.
    # Clean eggs have solidity >= 0.98 across all images; debris blobs sit at 0.64-0.91,
    # so 0.92 separates them with margin. Applied AFTER watershed so genuinely touching
    # eggs are split (and kept) rather than dropped. Set to 0.0 to disable.
    min_egg_solidity: float = 0.92

    exclude_border: bool = True            # drop partial eggs touching the frame

    # ---- Watershed (split touching eggs). Most images are pre-separated, so
    # this is a safety net; enabled but only acts where blobs are large/merged. -
    watershed_enabled: bool = True
    # Only attempt to split a blob whose area exceeds this multiple of the median
    # single-egg area in the image (avoids over-splitting clean single eggs).
    watershed_split_area_factor: float = 1.6
    watershed_min_distance_px: int = 25    # min peak separation in distance transform

    # ---- Expectation check -------------------------------------------------
    expected_eggs_per_image: int = 10      # manual datasheet measures 10/subsample
    warn_if_egg_count_differs: bool = True

    # ---- Measurement -------------------------------------------------------
    # Diameter definitions computed for every egg (all kept; Phase 5 picks best).
    diameter_props: tuple = (
        "feret_diameter_max",
        "axis_major_length",
        "axis_minor_length",
        "equivalent_diameter_area",
    )
    # Definition used for labels on the annotated overlay and the summary.
    # Phase 5 (full 341-image validation) selected axis_major_length as the best
    # match to the manual data: MAE 0.017 mm, Pearson 0.9951, slope ~1.0, ~0 bias.
    display_diameter: str = "axis_major_length"

    # ---- Validation --------------------------------------------------------
    # Ground-truth columns in the datasheet (per user: sub_diam = per egg,
    # sub_diam_ave = per-photo average). Column1/Column2 intentionally ignored.
    gt_per_egg_col: str = "sub_diam"
    gt_per_image_col: str = "sub_diam_ave"
    gt_outlier_min_mm: float = 0.5         # drop data-entry errors (e.g. 0.002)
    # Accuracy gate (image level, after bias correction).
    gate_max_mae_mm: float = 0.05
    gate_min_pearson: float = 0.95

    def as_dict(self) -> dict:
        d = asdict(self)
        return {k: (str(v) if isinstance(v, Path) else v) for k, v in d.items()}


DEFAULT = Config()
