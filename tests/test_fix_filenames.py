"""Unit tests for the lenient filename normalizer (scripts/fix_filenames.py).

Pure string tests - no CZI I/O. One case per KIND of malformed name observed in the
dataset, plus the invariants that the target is always canonical and that already-good
names are left untouched.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.fix_filenames import (  # noqa: E402
    canonical_target, extract_fish_id, extract_sample, is_canonical,
)
from egg_pipeline.filename import parse_filename  # noqa: E402


@pytest.mark.parametrize("name, expected", [
    # KIND 1: EggDiams junk token (measured image)
    ("FishID79EggDiamsSamp2.czi", "FishID79_Samp2Size.czi"),
    ("FishID1000EggDiamsSamp1.czi", "FishID1000_Samp1Size.czi"),
    # KIND 1 + lowercase FishId
    ("FishId494EggDiamsSamp1.czi", "FishID494_Samp1Size.czi"),
    # KIND 2: control missing the Size token
    ("FishID200_Samp1_Blank.czi", "FishID200_Samp1Size_Blank.czi"),
    # KIND 2 casing variants: FishId / SAmp / BLank / lowercase
    ("FishId1006_Samp2_Blank.czi", "FishID1006_Samp2Size_Blank.czi"),
    ("FishID1016_SAmp1_BLank.czi", "FishID1016_Samp1Size_Blank.czi"),
    ("FishID79_samp1_blank.czi", "FishID79_Samp1Size_Blank.czi"),
    ("FishId1270_Samp1_Blanl.czi", "FishID1270_Samp1Size_Blank.czi"),   # Blanl typo
    # KIND 3: SampleSize wording (number after Size)
    ("FishID674_SampleSize1.czi", "FishID674_Samp1Size.czi"),
    ("FishID674_SampleSize2_Blank.czi", "FishID674_Samp2Size_Blank.czi"),
    # KIND 4: parenthesised / dashed id -> concatenate digits
    ("FishID(04-02)_Samp2_Blank.czi", "FishID0402_Samp2Size_Blank.czi"),
    ("FishID(04-02)-Samp1_Blank.czi", "FishID0402_Samp1Size_Blank.czi"),
    # KIND 5: space in name + junk + lowercase samp
    ("FishID 79EggDiamssamp2.czi", "FishID79_Samp2Size.czi"),
    # duplicate-copy suffix
    ("FishID1202_Samp1_Blank (1).czi", "FishID1202_Samp1Size_Blank.czi"),
])
def test_canonical_target(name, expected):
    assert canonical_target(name) == expected


@pytest.mark.parametrize("name", [
    "FishIDEggDiamsSamp3.czi",   # no numeric id
    "FishID_Samp1_Blank.czi",    # no numeric id
    "Untitled63.czi",            # no id and no sample
])
def test_unparseable_returns_none(name):
    assert canonical_target(name) is None


def test_id_drops_leading_zeros_but_keeps_dashed_pair():
    assert extract_fish_id("FishID007_Samp1Size.czi") == "7"
    assert extract_fish_id("FishID(04-02)_Samp2.czi") == "0402"


def test_sample_prefers_sampleSize_form():
    assert extract_sample("FishID674_SampleSize3.czi") == 3
    assert extract_sample("FishID79EggDiamsSamp2.czi") == 2


def test_canonical_files_are_recognized_and_left_alone():
    assert is_canonical("FishID105_Samp1Size.czi")
    assert is_canonical("FishID784_Samp3Size_Blank.czi")
    assert is_canonical("FishID10_Samp1Size..czi")   # tolerated double dot
    assert not is_canonical("FishID79EggDiamsSamp2.czi")


def test_every_target_is_pipeline_parseable():
    """Whatever we rename to must be accepted by the real pipeline parser."""
    samples = [
        "FishID79EggDiamsSamp2.czi", "FishID200_Samp1_Blank.czi",
        "FishID674_SampleSize1.czi", "FishID(04-02)_Samp2_Blank.czi",
        "FishID 79EggDiamssamp2.czi", "FishID1202_Samp1_Blank (1).czi",
    ]
    for name in samples:
        target = canonical_target(name)
        assert target is not None
        parsed = parse_filename(target)
        assert parsed is not None, f"pipeline cannot parse target {target!r}"
        # blank/non-blank status is preserved through the rename
        assert parsed.is_control == ("blan" in name.lower())
