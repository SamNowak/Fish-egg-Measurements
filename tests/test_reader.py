"""Unit tests for the CZI reader."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.reader import read_czi_gray, ReadResult  # noqa: E402
from egg_pipeline.config import DEFAULT  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "AEL Fecundity"


def _one_file():
    f = DATA / "FishID105_Samp1Size.czi"
    if not f.exists():
        pytest.skip("representative CZI not available")
    return f


def test_reader_returns_grayscale_and_calibration():
    res = read_czi_gray(_one_file())
    assert isinstance(res, ReadResult)
    # grayscale: 2-D float in [0, 1]
    assert res.gray.ndim == 2
    assert res.gray.dtype.kind == "f"
    assert 0.0 <= res.gray.min() and res.gray.max() <= 1.0
    # rgb companion: H x W x 3 uint8, same spatial dims
    assert res.rgb.shape == res.gray.shape + (3,)
    assert res.rgb.dtype == np.uint8
    # calibration
    assert res.um_per_px == pytest.approx(DEFAULT.expected_um_per_px, abs=DEFAULT.um_per_px_tol)


def test_reader_shape_is_expected():
    res = read_czi_gray(_one_file())
    assert res.gray.shape == (1080, 1920)


def test_reader_does_not_mutate_source():
    """Reading must not change the file's bytes/size/mtime."""
    f = _one_file()
    before = f.stat()
    before_bytes = f.read_bytes()
    _ = read_czi_gray(f)
    after = f.stat()
    assert f.read_bytes() == before_bytes
    assert after.st_size == before.st_size
    assert after.st_mtime == before.st_mtime


def test_eggs_are_dark_on_light():
    """Foreground (eggs) should be darker than the median background."""
    res = read_czi_gray(_one_file())
    # the darkest 10% of pixels (eggs) should be clearly below the global median
    dark = np.percentile(res.gray, 10)
    med = np.median(res.gray)
    assert dark < med
