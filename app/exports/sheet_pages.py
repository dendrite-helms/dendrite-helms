# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the pages a sheet is printed on (Phase 11c, design log §162).

Qt-free geometry, in millimetres:

* **At sheet size** — one page the size of the sheet, at 1:1. A sheet of a
  standard paper size (A4–A0, US Letter, Tabloid, ANSI D, ANSI E) always
  comes out like this; any other size may also be fitted or tiled.
* **Fit to page** — the whole sheet scaled onto a chosen paper (a review copy).
* **1:1 tiles** — the sheet cut into pages of a chosen paper at 1:1, each
  overlapping its right and lower neighbour by OVERLAP_MM, after a map page
  showing where each tile goes. Tiles are named by row letter and column
  number ("B3" = second row, third column).

A page longer than USER_UNIT_LIMIT_MM (200 in, Adobe's page limit) is written
with the PDF UserUnit when chosen: `user_unit` gives the factor.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

SIZE, FIT, TILES = "size", "fit", "tiles"
MODES = {SIZE: "1:1 at sheet size", FIT: "Fit to page", TILES: "1:1 tiles"}
PRINT_MODES = {FIT: "Fit to paper", SIZE: "1:1 at sheet size", TILES: "1:1 tiles"}

USER_UNIT_LIMIT_MM = 5080.0        # 200 inches: Acrobat / Reader refuse longer pages
OVERLAP_MM = 10.0                  # tiles overlap their neighbours by this much
TILE_MARGIN_MM = 12.0              # round a tile's drawing: marks, its name, the check bar
FIT_MARGIN_MM = 8.0                # round a fitted sheet: the "printed at" note
MAP_TOP_MM = 22.0                  # the map page's caption above the sheet
CHECK_BAR_MM = 100.0
_SAME_MM = 0.5                     # sizes this close are the same paper

# Papers (portrait sizes; pages are turned as needed).
PAPERS: dict[str, tuple[float, float]] = {
    "A4": (210.0, 297.0), "A3": (297.0, 420.0), "A2": (420.0, 594.0), "A1": (594.0, 841.0),
    "A0": (841.0, 1189.0), "US Letter": (215.9, 279.4), "US Tabloid": (279.4, 431.8),
    "ANSI D": (558.8, 863.6), "ANSI E": (863.6, 1117.6),
}
FIT_PAPERS = ["A4", "A3", "A2", "A1", "A0"]
TILE_PAPERS = ["A4", "A3"]


def paper_of(width_mm: float, height_mm: float) -> str:
    """The standard paper a sheet's size is (either way round), else ''."""
    for name, (w, h) in PAPERS.items():
        if (abs(width_mm - w) <= _SAME_MM and abs(height_mm - h) <= _SAME_MM) or \
                (abs(width_mm - h) <= _SAME_MM and abs(height_mm - w) <= _SAME_MM):
            return name
    return ""


def is_standard(width_mm: float, height_mm: float) -> bool:
    return bool(paper_of(width_mm, height_mm))


def size_text(width_mm: float, height_mm: float) -> str:
    """'A3', or '5000 × 1000 mm' for a size of its own."""
    return paper_of(width_mm, height_mm) or f"{width_mm:g} × {height_mm:g} mm"


Paper = str | tuple[float, float]       # a paper's name, or its size in mm (a printer's)


def landscape(paper: Paper) -> tuple[float, float]:
    w, h = PAPERS[paper] if isinstance(paper, str) else paper
    return max(w, h), min(w, h)


def user_unit(paper_w: float, paper_h: float) -> int:
    """1 for a page within 200 in; else the whole factor that brings its longer side within."""
    longest = max(paper_w, paper_h)
    return 1 if longest <= USER_UNIT_LIMIT_MM else math.ceil(longest / USER_UNIT_LIMIT_MM)


def row_name(row: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    name = ""
    row += 1
    while row:
        row, rest = divmod(row - 1, 26)
        name = chr(ord("A") + rest) + name
    return name


def tile_name(row: int, col: int) -> str:
    return f"{row_name(row)}{col + 1}"


@dataclass(frozen=True)
class Page:
    """One page: the paper, which part of the sheet is shown, and where on the paper."""
    paper_w: float
    paper_h: float
    source: tuple[float, float, float, float]     # x, y, w, h on the sheet
    target: tuple[float, float, float, float]     # x, y, w, h on the paper
    kind: str = SIZE                              # SIZE | FIT | TILES (a tile) | "map"
    row: int = 0
    col: int = 0
    rows: int = 1
    cols: int = 1
    tiles: tuple[tuple[float, float, float, float], ...] = field(default=())   # the map: each tile on the paper

    @property
    def scale(self) -> float:
        return self.target[2] / self.source[2] if self.source[2] else 1.0

    @property
    def name(self) -> str:
        return tile_name(self.row, self.col) if self.kind == TILES else ""

    @property
    def true_size(self) -> bool:
        return abs(self.scale - 1.0) < 1e-6

    def neighbours(self) -> dict[str, str]:
        """A tile's neighbours by side: {'left': 'B2', 'right': 'B4', 'up': 'A3', 'down': 'C3'}."""
        if self.kind != TILES:
            return {}
        out = {}
        if self.col > 0:
            out["left"] = tile_name(self.row, self.col - 1)
        if self.col < self.cols - 1:
            out["right"] = tile_name(self.row, self.col + 1)
        if self.row > 0:
            out["up"] = tile_name(self.row - 1, self.col)
        if self.row < self.rows - 1:
            out["down"] = tile_name(self.row + 1, self.col)
        return out


@dataclass(frozen=True)
class TileGrid:
    paper_w: float
    paper_h: float
    rows: int
    cols: int
    content_w: float           # the drawing on one tile
    content_h: float

    @property
    def step_x(self) -> float:
        return self.content_w - OVERLAP_MM

    @property
    def step_y(self) -> float:
        return self.content_h - OVERLAP_MM


def _count(length: float, content: float) -> int:
    if length <= content:
        return 1
    return math.ceil((length - OVERLAP_MM) / (content - OVERLAP_MM))


def tile_grid(width_mm: float, height_mm: float, paper: Paper) -> TileGrid:
    """The tiles of a paper (turned whichever way needs fewer; landscape on a tie)."""
    best: TileGrid | None = None
    lw, lh = landscape(paper)
    for pw, ph in ((lw, lh), (lh, lw)):
        cw, ch = pw - 2 * TILE_MARGIN_MM, ph - 2 * TILE_MARGIN_MM
        grid = TileGrid(pw, ph, _count(height_mm, ch), _count(width_mm, cw), cw, ch)
        if best is None or grid.rows * grid.cols < best.rows * best.cols:
            best = grid
    assert best is not None
    return best


def _fitted(paper_w: float, paper_h: float, width_mm: float, height_mm: float,
            margin: float, top: float = 0.0) -> tuple[float, float, float, float]:
    room_w, room_h = paper_w - 2 * margin, paper_h - 2 * margin - top
    k = min(room_w / width_mm, room_h / height_mm)
    w, h = width_mm * k, height_mm * k
    return (paper_w - w) / 2, margin + top + (room_h - h) / 2, w, h


def plan(width_mm: float, height_mm: float, mode: str, paper: Paper = "A3") -> list[Page]:
    """The pages a sheet of this size is printed on in this mode."""
    whole = (0.0, 0.0, width_mm, height_mm)
    if mode == FIT:
        pw, ph = landscape(paper)
        if height_mm > width_mm:
            pw, ph = ph, pw
        return [Page(pw, ph, whole, _fitted(pw, ph, width_mm, height_mm, FIT_MARGIN_MM), FIT)]
    if mode == TILES:
        g = tile_grid(width_mm, height_mm, paper)
        m = TILE_MARGIN_MM
        target = _fitted(g.paper_w, g.paper_h, width_mm, height_mm, m, MAP_TOP_MM)
        k = target[2] / width_mm
        boxes = tuple((target[0] + c * g.step_x * k, target[1] + r * g.step_y * k,
                       min(g.content_w, width_mm - c * g.step_x) * k,
                       min(g.content_h, height_mm - r * g.step_y) * k)
                      for r in range(g.rows) for c in range(g.cols))
        pages = [Page(g.paper_w, g.paper_h, whole, target, "map", rows=g.rows, cols=g.cols, tiles=boxes)]
        for r in range(g.rows):
            for c in range(g.cols):
                src = (c * g.step_x, r * g.step_y, g.content_w, g.content_h)
                pages.append(Page(g.paper_w, g.paper_h, src, (m, m, g.content_w, g.content_h), TILES,
                                  r, c, g.rows, g.cols))
        return pages
    return [Page(width_mm, height_mm, whole, whole, SIZE)]


def registration_marks(page: Page) -> list[tuple[float, float]]:
    """
    Where a tile's alignment crosses are, on the sheet: the middle of each
    overlap it shares, a quarter and three quarters along it — the same
    points on both tiles, so they are laid over each other.
    """
    if page.kind != TILES:
        return []
    x, y, w, h = page.source
    marks = []
    half = OVERLAP_MM / 2
    if page.col > 0:
        marks += [(x + half, y + h * 0.25), (x + half, y + h * 0.75)]
    if page.col < page.cols - 1:
        marks += [(x + w - half, y + h * 0.25), (x + w - half, y + h * 0.75)]
    if page.row > 0:
        marks += [(x + w * 0.25, y + half), (x + w * 0.75, y + half)]
    if page.row < page.rows - 1:
        marks += [(x + w * 0.25, y + h - half), (x + w * 0.75, y + h - half)]
    return marks
