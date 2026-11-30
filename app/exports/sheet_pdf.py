# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — sheets on paper: PDF and the printer (Phase 11c, design log §162).

The scene draws itself onto the page (`SheetScene.printed`: no grid,
selection, hover or page border), so text stays text and lines stay lines.
Around it, in the page's margin: the 100 mm check bar on every page printed
at 1:1, "Printed at 24 % — do not measure" on one that is not, and in red
"NOT RELEASED" / "CHANGED SINCE B — NOT RELEASED" when chosen. Tiles get
corner marks, alignment crosses in their overlaps, their name and their
neighbours'; a map page shows where each goes.

**Black and white:** `MonoPainter` turns every pen black (white stays white)
and every fill white or black by its lightness, as the items paint.

**Pages longer than 200 in** (Acrobat's limit): with `LONG_USER_UNIT` the page
is written at 1/k of its size and pypdf adds /UserUnit k, so it keeps its
true size in readers that follow the PDF standard; with `LONG_REAL_SIZE` it is
written at full size (fine in Preview, browsers and most plotter software).
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QImage, QPageLayout, QPageSize, QPainter, QPagedPaintDevice, QPdfWriter, QPen,
)
from PySide6.QtWidgets import QAbstractGraphicsShapeItem, QGraphicsLineItem

from app.exports import sheet_pages as sp

if TYPE_CHECKING:
    from app.canvas.sheet_scene import SheetScene

LONG_USER_UNIT, LONG_REAL_SIZE = "userunit", "real"
LONG_PAGES = {LONG_USER_UNIT: "UserUnit (PDF standard, true size in Acrobat)",
              LONG_REAL_SIZE: "Real size (Preview, browsers, most plotter software)"}
RED = QColor(200, 0, 0)
_NOTE_MM = 2.0


@dataclass
class SheetJob:
    """One sheet to print: its scene, how, and the texts round it."""
    sheet_id: int
    scene: SheetScene
    label: str                      # "3  Power Distribution"
    mode: str = sp.SIZE             # sheet_pages.SIZE | FIT | TILES
    paper: sp.Paper = "A3"           # for FIT / TILES: a paper name, or (w, h) mm (a printer's)
    release_note: str = ""          # "" | "NOT RELEASED" | "CHANGED SINCE B — NOT RELEASED"

    def pages(self) -> list[sp.Page]:
        return sp.plan(self.scene.page_width_mm, self.scene.page_height_mm, self.mode, self.paper)


@dataclass
class Options:
    black_and_white: bool = False
    long_pages: str = LONG_USER_UNIT
    title: str = ""                 # the PDF's title


@dataclass
class ExtraPage:
    """A page that is not a sheet (cover, sheet index, a report's page): its size in mm and how to draw it."""
    w: float
    h: float
    draw: Callable[[QPainter], None]


def release_note(sheet_id: int) -> str:
    """What a sheet's margin says when it is not released as it stands (§162 point 7)."""
    from app.database import revisions
    st = revisions.status(sheet_id)
    if not st.revision:
        return "NOT RELEASED"
    if st.changed:
        return f"CHANGED SINCE {st.revision} — NOT RELEASED"
    return ""


def percent(scale: float) -> str:
    p = scale * 100
    return f"{p:.0f} %" if p >= 10 else f"{p:.1f} %"


# ── Black and white ───────────────────────────────────────────────────────────

def _lightness(c: QColor) -> float:
    return 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()


def mono_line(c: QColor) -> QColor:
    """Lines and text: black, except the invisible and very light ones (knock-outs, e.g. a double line's core)."""
    if c.alpha() == 0 or _lightness(c) > 0.85:
        return QColor(c)
    return QColor(0, 0, 0, c.alpha())


def mono_fill(c: QColor) -> QColor:
    """Fills: white when light or faint, black when dark."""
    if c.alpha() == 0:
        return QColor(c)
    if c.alpha() < 100 or _lightness(c) > 0.6:
        return QColor(255, 255, 255, c.alpha())
    return QColor(0, 0, 0, c.alpha())


def _as_color(value) -> QColor | None:
    if isinstance(value, QColor):
        return value
    if isinstance(value, Qt.GlobalColor):
        return QColor(value)
    return None


def mono_pen(value):
    if isinstance(value, QPen):
        pen = QPen(value)
        if pen.brush().gradient() is None:
            pen.setColor(mono_line(pen.color()))
        else:
            pen.setColor(QColor("black"))
        return pen
    c = _as_color(value)
    return mono_line(c) if c is not None else value


def mono_brush(value):
    if isinstance(value, QBrush):
        style = value.style()
        if style in (Qt.BrushStyle.NoBrush, Qt.BrushStyle.TexturePattern):
            return value
        if value.gradient() is not None:
            return QBrush(QColor("white"))
        brush = QBrush(value)
        brush.setColor(mono_fill(value.color()))
        return brush
    c = _as_color(value)
    return mono_fill(c) if c is not None else value


class MonoPainter(QPainter):
    """A painter that draws everything black and white (the items paint through it)."""

    def setPen(self, *args) -> None:  # type: ignore[override]
        super().setPen(mono_pen(args[0]) if len(args) == 1 else args[0])

    def setBrush(self, *args) -> None:  # type: ignore[override]
        super().setBrush(mono_brush(args[0]) if len(args) == 1 else args[0])

    def fillRect(self, *args) -> None:  # type: ignore[override]
        *where, what = args
        super().fillRect(*where, mono_brush(what))  # type: ignore[call-overload]

    def fillPath(self, path, brush) -> None:  # type: ignore[override]
        super().fillPath(path, mono_brush(brush))

    def drawImage(self, *args) -> None:  # type: ignore[override]
        args = tuple(a.convertToFormat(QImage.Format.Format_Grayscale8) if isinstance(a, QImage) else a
                     for a in args)
        super().drawImage(*args)  # type: ignore[call-overload]


class _MonoItems:
    """Qt's own shape, line and text items paint in C++, past MonoPainter: their pens for a moment."""

    def __init__(self, scene: SheetScene) -> None:
        self.saved: list[tuple] = []
        for it in scene.items():
            if isinstance(it, QAbstractGraphicsShapeItem):
                self.saved.append((it, it.pen(), it.brush()))
                it.setPen(mono_pen(it.pen()))
                it.setBrush(mono_brush(it.brush()))
            elif isinstance(it, QGraphicsLineItem):
                self.saved.append((it, it.pen(), None))
                it.setPen(mono_pen(it.pen()))

    def restore(self) -> None:
        for it, pen, brush in self.saved:
            it.setPen(pen)
            if brush is not None and isinstance(it, QAbstractGraphicsShapeItem):
                it.setBrush(brush)


# ── Drawing one page (the painter in millimetres on the paper) ────────────────

def _text(painter: QPainter, rect: QRectF, flags, text: str, size: float, bold: bool = False,
          color: QColor | None = None) -> None:
    from app.utils import theme
    painter.setPen(color if color is not None else QColor("black"))
    theme.draw_text_mm(painter, rect, flags, text, theme.mm_font(bold=bold), size)


def _text_width(text: str, size: float, bold: bool = False) -> float:
    from app.utils import theme
    return theme.text_width_mm(theme.mm_font(bold=bold), size, text)


def draw_check_bar(painter: QPainter, x: float, y: float) -> float:
    """The 100 mm check bar at (x, y) (its top left), ten 10 mm blocks; returns its right end, label included."""
    h = 1.4
    pen = QPen(QColor("black"), 0.15)
    painter.setPen(pen)
    for i in range(10):
        painter.setBrush(QBrush(QColor("black") if i % 2 == 0 else QColor("white")))
        painter.drawRect(QRectF(x + i * 10.0, y, 10.0, h))
    label = "check: this bar is 100 mm"
    left_mid = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    _text(painter, QRectF(x + sp.CHECK_BAR_MM + 2.0, y - 1.0, 80.0, h + 2.0), left_mid, label, 1.8)
    return x + sp.CHECK_BAR_MM + 2.0 + _text_width(label, 1.8)


def _band_notes(painter: QPainter, band: QRectF, page: sp.Page, job: SheetJob, extra: str = "") -> None:
    """A page's margin band: the check bar (1:1) or the scale note, the tile text, the release note."""
    left_mid = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    right_mid = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    x = band.left()
    if page.true_size and page.kind != "map":
        x = draw_check_bar(painter, x, band.center().y() - 0.7) + 6.0
    else:
        note = f"Printed at {percent(page.scale)} — do not measure"
        _text(painter, QRectF(x, band.top(), band.width(), band.height()), left_mid, note, _NOTE_MM, bold=True)
        x += _text_width(note, _NOTE_MM, bold=True) + 6.0
    if extra:
        _text(painter, QRectF(x, band.top(), band.right() - x, band.height()), left_mid, extra, _NOTE_MM)
    if job.release_note:
        _text(painter, band, right_mid, job.release_note, _NOTE_MM, bold=True, color=RED)


def _render(painter: QPainter, job: SheetJob, page: sp.Page) -> None:
    painter.save()
    job.scene.render(painter, QRectF(*page.target), QRectF(*page.source), Qt.AspectRatioMode.IgnoreAspectRatio)
    painter.restore()


def _tile_marks(painter: QPainter, page: sp.Page) -> None:
    x, y, w, h = page.target
    thin = QPen(QColor("black"), 0.2)
    painter.setPen(thin)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    gap, length = 1.0, 6.0
    for cx, cy, sx, sy in ((x, y, -1, -1), (x + w, y, 1, -1), (x, y + h, -1, 1), (x + w, y + h, 1, 1)):
        painter.drawLine(QPointF(cx + sx * gap, cy), QPointF(cx + sx * (gap + length), cy))
        painter.drawLine(QPointF(cx, cy + sy * gap), QPointF(cx, cy + sy * (gap + length)))
    # The overlaps: dashed where the neighbour's drawing begins.
    dashed = QPen(QColor(120, 120, 120), 0.15, Qt.PenStyle.DashLine)
    painter.setPen(dashed)
    o = sp.OVERLAP_MM
    sides = page.neighbours()
    if "left" in sides:
        painter.drawLine(QPointF(x + o, y), QPointF(x + o, y + h))
    if "right" in sides:
        painter.drawLine(QPointF(x + w - o, y), QPointF(x + w - o, y + h))
    if "up" in sides:
        painter.drawLine(QPointF(x, y + o), QPointF(x + w, y + o))
    if "down" in sides:
        painter.drawLine(QPointF(x, y + h - o), QPointF(x + w, y + h - o))
    # Alignment crosses, at the same sheet points on both tiles.
    painter.setPen(QPen(QColor("black"), 0.2))
    for mx, my in sp.registration_marks(page):
        px, py = x + (mx - page.source[0]), y + (my - page.source[1])
        painter.drawEllipse(QPointF(px, py), 2.0, 2.0)
        painter.drawLine(QPointF(px - 3.5, py), QPointF(px + 3.5, py))
        painter.drawLine(QPointF(px, py - 3.5), QPointF(px, py + 3.5))


def _tile_page(painter: QPainter, page: sp.Page, job: SheetJob, paper_name: str) -> None:
    _render(painter, job, page)
    _tile_marks(painter, page)
    m = sp.TILE_MARGIN_MM
    x, y, w, h = page.target
    left_mid = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    centre = Qt.AlignmentFlag.AlignCenter
    inset = 9.0                                    # clear of the corner marks
    top = QRectF(x + inset, 1.5, w - 2 * inset, m - 3.0)
    _text(painter, top, left_mid, page.name, 6.0, bold=True)
    info = (f"{job.label} — tile {page.name}: row {sp.row_name(page.row)} of {page.rows}, column {page.col + 1} "
            f"of {page.cols} · {paper_name} · overlap {sp.OVERLAP_MM:g} mm")
    _text(painter, QRectF(top.left() + _text_width(page.name, 6.0, True) + 4.0, top.top(), w, top.height()),
          left_mid, info, 2.2)
    sides = page.neighbours()
    arrows = {"left": ("← " + sides.get("left", ""), QRectF(0, y, m, h)),
              "right": (sides.get("right", "") + " →", QRectF(x + w, y, m, h)),
              "up": ("↑ " + sides.get("up", ""), QRectF(x + w / 2 - 20, top.top(), 40, top.height())),
              "down": ("↓ " + sides.get("down", ""), QRectF(x + w / 2 - 20, y + h + 1.5, 40, m - 3.0))}
    for side, (text, rect) in arrows.items():
        if side in sides:
            _text(painter, rect, centre, text, 2.6, bold=True)
    band = QRectF(x + inset, y + h + 1.5, w - 2 * inset, m - 3.0)
    left = QRectF(band.left(), band.top(), band.width() / 2 - 14, band.height())
    _band_notes(painter, left, page, SheetJob(job.sheet_id, job.scene, job.label))
    if job.release_note:
        right = QRectF(band.center().x() + 14, band.top(), band.width() / 2 - 14, band.height())
        _text(painter, right, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, job.release_note,
              _NOTE_MM, bold=True, color=RED)


def _map_page(painter: QPainter, page: sp.Page, job: SheetJob, paper_name: str) -> None:
    m = sp.TILE_MARGIN_MM
    left_top = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
    n = page.rows * page.cols
    _text(painter, QRectF(m, m - 4.0, page.paper_w - 2 * m, 6.0), left_top,
          f"{job.label} — 1:1 tiles on {paper_name}: {page.rows} row{'s' if page.rows != 1 else ''} × "
          f"{page.cols} column{'s' if page.cols != 1 else ''}, {n} page{'s' if n != 1 else ''}", 3.6, bold=True)
    _text(painter, QRectF(m, m + 3.5, page.paper_w - 2 * m, 12.0), left_top,
          f"Lay the tiles out as shown. Each overlaps its right and lower neighbour by {sp.OVERLAP_MM:g} mm; "
          "lay the crosses in the overlaps over each other. Check the 100 mm bar on each tile before use.", 2.4)
    _render(painter, job, page)
    painter.setPen(QPen(QColor(30, 90, 200), 0.2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for i, (bx, by, bw, bh) in enumerate(page.tiles):
        painter.drawRect(QRectF(bx, by, bw, bh))
        r, c = divmod(i, page.cols)
        size = max(2.0, min(8.0, bh * 0.3, bw * 0.3))
        _text(painter, QRectF(bx, by, bw, bh), Qt.AlignmentFlag.AlignCenter, sp.tile_name(r, c), size, bold=True,
              color=QColor(30, 90, 200))
    x, y, w, h = page.target
    band = QRectF(m, y + h + 1.5, page.paper_w - 2 * m, 5.0)
    _band_notes(painter, band, page, job)


def draw_page(painter: QPainter, page: sp.Page, job: SheetJob) -> None:
    """One page, the painter in millimetres from the paper's top left."""
    paper_name = job.paper if isinstance(job.paper, str) else f"{job.paper[0]:g} × {job.paper[1]:g} mm"
    if page.kind == "map":
        _map_page(painter, page, job, paper_name)
        return
    if page.kind == sp.TILES:
        _tile_page(painter, page, job, paper_name)
        return
    _render(painter, job, page)
    x, y, w, h = page.target
    if page.kind == sp.SIZE:              # the sheet's own 5 mm margin, below its frame
        from app.utils.sheet_zones import FRAME_INSET_MM, STRIP_MM
        band = QRectF(FRAME_INSET_MM + STRIP_MM, page.paper_h - FRAME_INSET_MM + 0.4,
                      page.paper_w - 2 * (FRAME_INSET_MM + STRIP_MM), FRAME_INSET_MM - 0.8)
    else:                                 # fitted: the paper's margin under the drawing
        band = QRectF(x, y + h + 1.0, w, 5.0)
    _band_notes(painter, band, page, job)


# ── Devices ──────────────────────────────────────────────────────────────────

def _set_page(device: QPagedPaintDevice, w: float, h: float) -> None:
    """A page w × h mm, as a standard paper turned when it is one (printers then take their own paper)."""
    size = QPageSize(QSizeF(min(w, h), max(w, h)), QPageSize.Unit.Millimeter, "",
                     QPageSize.SizeMatchPolicy.FuzzyMatch)
    turn = QPageLayout.Orientation.Landscape if w > h else QPageLayout.Orientation.Portrait
    layout = QPageLayout(size, turn, QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
    layout.setMode(QPageLayout.Mode.FullPageMode)
    device.setPageLayout(layout)


def _paint(device: QPagedPaintDevice, jobs: list[SheetJob], opts: Options, dpi: float,
           unit_of: Callable[[sp.Page], int], front: list[ExtraPage] | None = None,
           back: list[ExtraPage] | None = None) -> dict[int, int]:
    """
    The front pages, every job's pages, the back pages onto the device; returns
    {page index: UserUnit factor} for the long ones.
    """
    painter: QPainter | None = None
    units: dict[int, int] = {}
    index = 0
    mono_items: list[_MonoItems] = []

    def begin(w: float, h: float) -> QPainter:
        nonlocal painter
        _set_page(device, w, h)
        if painter is None:
            painter = MonoPainter(device) if opts.black_and_white else QPainter(device)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        else:
            device.newPage()
        return painter

    def extras(pages: list[ExtraPage] | None) -> None:
        nonlocal index
        for extra in pages or []:
            p = begin(extra.w, extra.h)
            p.save()
            p.scale(dpi / 25.4, dpi / 25.4)
            extra.draw(p)
            p.restore()
            index += 1

    try:
        extras(front)
        for job in jobs:
            with job.scene.printed():
                if opts.black_and_white:
                    mono_items.append(_MonoItems(job.scene))
                try:
                    for page in job.pages():
                        k = unit_of(page)
                        painter = begin(page.paper_w / k, page.paper_h / k)
                        if k > 1:
                            units[index] = k
                        painter.save()
                        painter.scale(dpi / 25.4 / k, dpi / 25.4 / k)
                        draw_page(painter, page, job)
                        painter.restore()
                        index += 1
                finally:
                    if mono_items:
                        mono_items.pop().restore()
        extras(back)
    finally:
        if painter is not None:
            painter.end()
    return units


def page_unit(page: sp.Page, opts: Options) -> int:
    """The UserUnit factor a page is written with (1 = at its size)."""
    return sp.user_unit(page.paper_w, page.paper_h) if opts.long_pages == LONG_USER_UNIT else 1


def write_pdf(jobs: list[SheetJob], path: Path, opts: Options | None = None,
              front: list[ExtraPage] | None = None) -> Path:
    """The jobs' sheets as one PDF (vector, text as text), after the front pages (a package's cover and index)."""
    opts = opts or Options()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(suffix=".pdf", dir=str(path.parent))
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        writer = QPdfWriter(str(tmp))
        writer.setCreator("Dendrite HELMS")
        writer.setTitle(opts.title or path.stem)
        dpi = writer.resolution()

        units = _paint(writer, jobs, opts, dpi, lambda page: page_unit(page, opts), front)
        del writer                                  # closes the file
        if units:
            _apply_user_units(tmp, units)
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


def _apply_user_units(path: Path, units: dict[int, int]) -> None:
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject, NumberObject
    writer = PdfWriter(clone_from=PdfReader(str(path)))
    for index, k in units.items():
        writer.pages[index][NameObject("/UserUnit")] = NumberObject(k)
    writer.pdf_header = "%PDF-1.6"                 # UserUnit came with PDF 1.6
    with open(path, "wb") as fh:
        writer.write(fh)


def print_jobs(jobs: list[SheetJob], printer, opts: Options | None = None,
               front: list[ExtraPage] | None = None, back: list[ExtraPage] | None = None) -> None:
    """The jobs on a printer (QPrinter): FIT / TILES on its paper, SIZE on paper the sheet's size."""
    opts = opts or Options()
    printer.setFullPage(True)
    rect = printer.pageLayout().fullRect(QPageLayout.Unit.Millimeter)
    paper = (rect.width(), rect.height())
    for job in jobs:
        if job.mode != sp.SIZE:
            job.paper = paper
    _paint(printer, jobs, opts, printer.resolution(), lambda _page: 1, front, back)


def page_count(jobs: list[SheetJob]) -> int:
    return sum(len(job.pages()) for job in jobs)


def iter_pages(jobs: list[SheetJob]) -> Iterator[tuple[SheetJob, sp.Page]]:
    for job in jobs:
        for page in job.pages():
            yield job, page
