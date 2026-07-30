"""Unit tests for calibration extraction from CZI metadata."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.reader import extract_um_per_px, CalibrationError  # noqa: E402
from egg_pipeline.config import DEFAULT  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "AEL Fecundity"


def _sample_files(n=5):
    files = sorted(DATA.glob("*.czi"))
    if not files:
        pytest.skip("no CZI files available")
    step = max(1, len(files) // n)
    return files[::step][:n]


def test_extract_from_synthetic_xml():
    # Distance values are stored in METRES; 11.1168 um/px = 1.11168e-5 m.
    xml = (
        "<root><Scaling><Items>"
        '<Distance Id="X"><Value>1.1116831196030338E-05</Value></Distance>'
        '<Distance Id="Y"><Value>1.1116831196030338E-05</Value></Distance>'
        "</Items></Scaling></root>"
    )
    axes = extract_um_per_px(xml)
    assert axes["X"] == pytest.approx(11.116831, abs=1e-4)
    assert axes["Y"] == pytest.approx(11.116831, abs=1e-4)


def test_missing_distance_returns_empty():
    assert extract_um_per_px("<root><Scaling/></root>") == {}


def test_real_files_have_expected_isotropic_calibration():
    from czifile import CziFile
    for f in _sample_files():
        with CziFile(str(f)) as czi:
            axes = extract_um_per_px(czi.metadata())
        assert "X" in axes and "Y" in axes, f"{f.name}: missing X/Y calibration"
        # isotropic
        assert axes["X"] == pytest.approx(axes["Y"], abs=DEFAULT.um_per_px_tol)
        # matches the Phase 0 constant
        assert axes["X"] == pytest.approx(DEFAULT.expected_um_per_px,
                                          abs=DEFAULT.um_per_px_tol), f.name
