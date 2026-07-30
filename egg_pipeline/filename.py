"""Parse fish ID and sample number from CZI filenames.

Verified pattern (Phase 0): ``FishID<id>_Samp<n>Size<extra>.czi`` matches all 341
files. ``extra`` captures rare suffixes (e.g. ``_Blank`` control images); the
trailing ``\\.+`` tolerates the double-dot ``FishID10_Samp1Size..czi``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Non-greedy 'extra' so it does not swallow the dot(s) before the extension.
FILENAME_RE = re.compile(
    r"^FishID(?P<fish_id>\d+)_Samp(?P<sample>\d+)Size(?P<extra>.*?)\.+czi$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedName:
    fish_id: int
    sample: int
    extra: str          # "" for normal files, e.g. "_Blank" for controls
    filename: str

    @property
    def is_control(self) -> bool:
        return "blank" in self.extra.lower()


def parse_filename(path) -> ParsedName | None:
    """Return a ParsedName, or None if the name does not match the pattern."""
    name = Path(path).name
    m = FILENAME_RE.match(name)
    if not m:
        return None
    return ParsedName(
        fish_id=int(m.group("fish_id")),
        sample=int(m.group("sample")),
        extra=m.group("extra"),
        filename=name,
    )
