# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the sheet frame and its zones (design log §119, §120).

Every sheet has a frame: a line 5 mm inside the page edge, a 5 mm strip
inside that with the zone labels, and the drawing area within. Zones are
columns 1, 2, 3 … (left to right) and rows A, B, C … (top to bottom; I and
O are left out, as in ISO 5457, so they are not read as 1 and 0). A zone is
named row + column: "B4".

The number of zones follows the page size, one per about 50 mm and an even
number (ISO 5457): A4 portrait 4 × 6, A3 landscape 8 × 6, A1 16 × 12; a
2 m harness table 40 × 16. No Qt here.
"""

from __future__ import annotations

import string
from dataclasses import dataclass

FRAME_INSET_MM = 5.0        # the frame line, inside the page edge
STRIP_MM = 5.0              # the strip with the zone labels, inside the frame line
ZONE_TARGET_MM = 50.0       # about this long per zone
ROW_LETTERS = [c for c in string.ascii_uppercase if c not in "IO"]


@dataclass(frozen=True)
class Frame:
    """A sheet's frame, in page mm."""
    width: float
    height: float
    columns: int
    rows: int
    # A company's own border (design log §164): its drawing area, where it differs from Dendrite's.
    area: tuple[float, float, float, float] | None = None

    @property
    def outer(self) -> tuple[float, float, float, float]:
        """The frame line: left, top, right, bottom."""
        i = FRAME_INSET_MM
        return (i, i, self.width - i, self.height - i)

    @property
    def inner(self) -> tuple[float, float, float, float]:
        """The drawing area, inside the label strip: left, top, right, bottom."""
        if self.area is not None:
            return self.area
        i = FRAME_INSET_MM + STRIP_MM
        return (i, i, self.width - i, self.height - i)

    @property
    def zone_width(self) -> float:
        left, _t, right, _b = self.inner
        return (right - left) / self.columns

    @property
    def zone_height(self) -> float:
        _l, top, _r, bottom = self.inner
        return (bottom - top) / self.rows

    def column_of(self, x: float) -> int:
        """1 … columns; a point in the strip or off the page: the nearest column."""
        left = self.inner[0]
        return min(self.columns, max(1, int((x - left) // self.zone_width) + 1))

    def row_of(self, y: float) -> int:
        """1 … rows (row 1 is A)."""
        top = self.inner[1]
        return min(self.rows, max(1, int((y - top) // self.zone_height) + 1))

    def zone_of(self, x: float, y: float) -> str:
        """'B4': the zone a point on the sheet lies in."""
        return f"{row_letter(self.row_of(y))}{self.column_of(x)}"


def _count(length_mm: float) -> int:
    """An even number of zones of about ZONE_TARGET_MM along a side, at least 2."""
    return max(2, 2 * round(length_mm / ZONE_TARGET_MM / 2))


def frame_for(width_mm: float, height_mm: float) -> Frame:
    return Frame(width_mm, height_mm, _count(width_mm), _count(height_mm))


def row_letter(row: int) -> str:
    """1 → A, 2 → B … (no I, O); after Z: AA, AB …"""
    n = len(ROW_LETTERS)
    out = ""
    k = row
    while k > 0:
        k, rem = divmod(k - 1, n)
        out = ROW_LETTERS[rem] + out
    return out
