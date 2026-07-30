"""Unit tests for filename parsing."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from egg_pipeline.filename import parse_filename, FILENAME_RE  # noqa: E402


def test_standard_name():
    p = parse_filename("FishID105_Samp1Size.czi")
    assert p is not None
    assert p.fish_id == 105
    assert p.sample == 1
    assert p.extra == ""
    assert not p.is_control


def test_double_dot_name():
    # Real file present on disk: FishID10_Samp1Size..czi
    p = parse_filename("FishID10_Samp1Size..czi")
    assert p is not None
    assert p.fish_id == 10
    assert p.sample == 1


def test_blank_control_suffix():
    p = parse_filename("FishID784_Samp3Size_Blank.czi")
    assert p is not None
    assert p.fish_id == 784
    assert p.sample == 3
    assert p.extra == "_Blank"
    assert p.is_control


def test_full_path_input():
    p = parse_filename(r"C:\some\dir\FishID55_Samp1Size.czi")
    assert p is not None and p.fish_id == 55 and p.sample == 1


def test_non_matching_returns_none():
    assert parse_filename("not_a_fish_image.czi") is None
    assert parse_filename("FishID105.czi") is None


def test_every_real_file_matches():
    """Every CZI in the dataset must parse (Phase 0 verified 341/341)."""
    folder = Path(__file__).resolve().parent.parent / "AEL Fecundity"
    files = sorted(folder.glob("*.czi"))
    if not files:
        pytest.skip("raw CZI data not present (not distributed with this repo)")
    unmatched = [f.name for f in files if parse_filename(f) is None]
    assert unmatched == [], f"unmatched filenames: {unmatched}"
