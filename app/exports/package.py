# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — several sheets as one PDF, and the drawing package
(Phase 11c part 2, design log §162 points 2–4).

One PDF of the chosen sheets, in which

* every **sheet port** is a link to its matching port on another sheet of the
  PDF (the first in the Sheet tree's order): a click shows that sheet — on a
  large sheet, the part round the port;
* **bookmarks** list the sheets, nested like the sheet folders.

A **package** adds, as chosen: a **cover** (A4 landscape: logo, company,
project, customer, vehicle type, standard, the date and what is in it), a
**sheet index** (No., Title, Type, Size, Rev., Rev. date, Status, Page —
grouped under the sheet folders, then the reports; every line a link) and the
**reports** (the Export Reports workbooks as PDF, as exported there), after
the sheets.

Order: cover, index, sheets, reports. The cover and index are drawn by the
same painter as the sheets; the reports come from ReportLab and are joined
on with pypdf, which also adds the links and bookmarks.
"""

from __future__ import annotations

import datetime
import math
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPageLayout, QPainter, QPen

from app.exports import run
from app.exports import sheet_pages as sp
from app.exports import sheet_pdf
from app.exports.publications import PACKAGE_TITLE
from app.exports.sheet_pdf import ExtraPage, Options, SheetJob

A4_W, A4_H = 297.0, 210.0
MARGIN_MM = 15.0
ROW_MM = 5.6
INDEX_TOP_MM = 36.0
INDEX_ROWS = int((A4_H - MARGIN_MM - INDEX_TOP_MM) // ROW_MM)       # rows on an index page
LARGE_MM = 600.0             # a link into a longer page shows the part round the port, not the whole page
WINDOW_MM = (420.0, 297.0)   # … this much of it
GREY = QColor(110, 110, 110)
LINK_BLUE = QColor(20, 70, 170)

# The index's columns: (heading, width mm, right-aligned)
_COLUMNS = (("No.", 20.0, False), ("Title", 92.0, False), ("Type", 22.0, False), ("Size", 36.0, False),
            ("Rev.", 16.0, False), ("Rev. date", 24.0, False), ("Status", 42.0, False), ("Page", 15.0, True))


@dataclass
class Spec:
    """What is put round the sheets."""
    title: str = PACKAGE_TITLE          # on the cover and the index: "Drawing Package", or a publication's name
    cover: bool = False
    index: bool = False
    reports: run.Choice | None = None
    pieces: bool = True                 # BOM lines with what each counts
    version: str = ""                   # a project version's cover and index say "Project version V3"


@dataclass
class Entry:
    """A line of the index and a bookmark: a sheet folder, a sheet, the Reports heading or a report."""
    kind: str                           # "folder" | "sheet" | "heading" | "report"
    depth: int
    text: str
    sheet_id: int = 0
    report: int = -1
    cells: list[str] = field(default_factory=list)      # a sheet's / report's other columns
    page: int = -1                      # the PDF page it leads to (0-based)


@dataclass
class Link:
    page: int                           # the PDF page it is on (0-based)
    rect: tuple[float, float, float, float]     # x, y, w, h in mm from the page's top left
    target: int                         # the page it leads to
    window: tuple[float, float, float, float] | None = None    # the part of the target to show (mm), None = all


@dataclass
class Report:
    title: str
    path: Path
    pages: int


@dataclass
class Layout:
    """Which PDF page everything is on."""
    front: int = 0                                      # cover + index pages
    index_pages: int = 0
    places: dict[int, list[tuple[sp.Page, int]]] = field(default_factory=dict)   # sheet id → [(page, pdf page)]
    report_first: list[int] = field(default_factory=list)
    total: int = 0

    def first(self, sheet_id: int) -> int:
        return self.places[sheet_id][0][1]


# ── What is in it ────────────────────────────────────────────────────────────

def sheet_tree(sheet_ids: list[int]) -> list[Entry]:
    """The sheets under their folders, in the Sheet tree's order; folders with none of the sheets left out."""
    from app.database.connection import db
    from app.database.sheet_folder_queries import get_folders
    wanted = set(sheet_ids)
    folders = get_folders()
    sheets = [dict(r) for r in db.fetchall(
        "SELECT id, name, COALESCE(number, '') AS number, folder_id, order_index FROM sheets")]
    folder_ids = {f["id"] for f in folders}

    def children(parent: int | None, depth: int) -> list[Entry]:
        nodes: list[tuple[int, int, int, dict]] = []
        for f in folders:
            if (f["parent_id"] if f["parent_id"] in folder_ids else None) == parent:
                nodes.append((f["order_index"], 0, f["id"], f))
        for s in sheets:
            if (s["folder_id"] if s["folder_id"] in folder_ids else None) == parent and s["id"] in wanted:
                nodes.append((s["order_index"], 1, s["id"], s))
        out: list[Entry] = []
        for _order, is_sheet, _id, row in sorted(nodes, key=lambda n: n[:3]):
            if is_sheet:
                label = f"{row['number']}  {row['name']}".strip()
                out.append(Entry("sheet", depth, label, sheet_id=row["id"]))
            else:
                below = children(row["id"], depth + 1)
                if below:
                    out.append(Entry("folder", depth, row["name"]))
                    out += below
        return out

    return children(None, 0)


def in_tree_order(jobs: list[SheetJob]) -> list[SheetJob]:
    """The jobs as the Sheet tree lists them, folder by folder — the order of the pages, index and bookmarks."""
    order = {e.sheet_id: i for i, e in enumerate(sheet_tree([j.sheet_id for j in jobs])) if e.kind == "sheet"}
    return sorted(jobs, key=lambda j: order.get(j.sheet_id, len(order)))


def _sheet_cells(sheet_id: int) -> list[str]:
    """No., Title, Type, Size, Rev., Rev. date, Status for the index."""
    from app.database import revisions
    from app.database import title_block as tb
    from app.models.project import project
    s = project.get_sheet(sheet_id) or {}
    st = revisions.status(sheet_id)
    history = revisions.history(sheet_id)
    title = tb.sheet_fields(sheet_id).get("title", "") or s.get("name", "")
    if not st.revision:
        status = "Draft"
    elif st.changed:
        status = f"Changed since {st.revision}"
    else:
        status = "Released"
    return [str(s.get("number") or ""), title, "Harness" if s.get("sheet_type") == "harness" else "Logical",
            sp.size_text(s.get("page_width_mm", 0), s.get("page_height_mm", 0)), st.shown,
            history[-1].date[:10] if history else "", status]


def entries(jobs: list[SheetJob], reports: list[Report]) -> list[Entry]:
    out = sheet_tree([j.sheet_id for j in jobs])
    for e in out:
        if e.kind == "sheet":
            e.cells = _sheet_cells(e.sheet_id)
    if reports:
        out.append(Entry("heading", 0, "Reports"))
        for i, r in enumerate(reports):
            out.append(Entry("report", 1, r.title, report=i,
                             cells=["", r.title, "Report", "A4", "", "", f"{r.pages} page{'s' if r.pages != 1 else ''}"]))
    return out


def counts_text(jobs: list[SheetJob], reports: int) -> str:
    """ "19 sheets · 3 reports · 15 released, 3 changed since release, 1 draft" """
    from app.database import revisions
    released = changed = drafts = 0
    for j in jobs:
        st = revisions.status(j.sheet_id)
        if not st.revision:
            drafts += 1
        elif st.changed:
            changed += 1
        else:
            released += 1
    parts = [f"{len(jobs)} sheet{'s' if len(jobs) != 1 else ''}"]
    if reports:
        parts.append(f"{reports} report{'s' if reports != 1 else ''}")
    states = [text for n, text in ((released, f"{released} released"),
                                   (changed, f"{changed} changed since release"),
                                   (drafts, f"{drafts} draft{'s' if drafts != 1 else ''}")) if n]
    if states:
        parts.append(", ".join(states))
    return " · ".join(parts)


def index_page_count(jobs: list[SheetJob], spec: Spec) -> int:
    if not spec.index:
        return 0
    n = len(sheet_tree([j.sheet_id for j in jobs]))
    books = report_count(spec)
    if books:
        n += 1 + books
    return max(1, math.ceil(n / INDEX_ROWS))


def report_count(spec: Spec) -> int:
    c = spec.reports
    if c is None:
        return 0
    return len(c.harnesses) * len(c.workbooks & {run.BOM, run.MANUFACTURING}) + (1 if c.infrastructure else 0)


def layout(jobs: list[SheetJob], spec: Spec, report_pages: list[int]) -> Layout:
    lay = Layout()
    lay.index_pages = index_page_count(jobs, spec)
    lay.front = (1 if spec.cover else 0) + lay.index_pages
    n = lay.front
    for job in jobs:
        lay.places[job.sheet_id] = []
        for page in job.pages():
            lay.places[job.sheet_id].append((page, n))
            n += 1
    for count in report_pages:
        lay.report_first.append(n)
        n += count
    lay.total = n
    return lay


# ── The front pages ──────────────────────────────────────────────────────────

def _font(bold: bool = False):
    from app.utils import theme
    return theme.mm_font(bold=bold)


def _width(text: str, size: float, bold: bool = False) -> float:
    from app.utils import theme
    return theme.text_width_mm(_font(bold), size, text)


def _fitted(text: str, size: float, width: float, bold: bool = False) -> str:
    """The text, cut with … when it is wider than its column."""
    if _width(text, size, bold) <= width:
        return text
    while text and _width(text + "…", size, bold) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _text(painter: QPainter, x: float, y: float, w: float, h: float, text: str, size: float, bold: bool = False,
          color: QColor | None = None, right: bool = False) -> None:
    from app.utils import theme
    flags = (Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter
    painter.setPen(color if color is not None else QColor("black"))
    theme.draw_text_mm(painter, QRectF(x, y, w, h), flags, _fitted(text, size, w, bold), _font(bold), size)


def _project_line(spec: Spec) -> str:
    from app.models.project import project
    name = project.name or "Project"
    version = f" — Project version {spec.version}" if spec.version else ""
    return f"{name} — {spec.title}{version} — {datetime.date.today().isoformat()}"


def draw_cover(painter: QPainter, spec: Spec, counts: str) -> None:
    from app.database import title_block as tb
    from app.database.connection import db
    from app.exports.logo import decode
    from app.models.project import project
    fields = tb.project_fields()
    painter.setPen(QPen(QColor("black"), 0.35))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(QRectF(10, 10, A4_W - 20, A4_H - 20))
    x, w = 24.0, A4_W - 48.0
    y = 24.0
    png = decode(str(db.get_project_setting("company_logo_png", "") or ""))
    image = QImage.fromData(png) if png else QImage()
    if not image.isNull() and image.height():
        h = 24.0
        lw = min(90.0, image.width() * h / image.height())
        h = lw * image.height() / image.width()
        painter.drawImage(QRectF(x, y, lw, h), image)
    if fields.get("company"):
        _text(painter, x, y + 28.0, w, 9.0, fields["company"], 5.5, bold=True)
    _text(painter, x, 76.0, w, 16.0, project.name or "Project", 11.0, bold=True)
    _text(painter, x, 96.0, w, 10.0, spec.title, 7.0)
    if spec.version:
        _text(painter, x, 108.0, w, 9.0, f"Project version {spec.version}", 6.0, bold=True)
    painter.setPen(QPen(QColor("black"), 0.2))
    painter.drawLine(QRectF(x, 124.0, w, 0).topLeft(), QRectF(x, 124.0, w, 0).topRight())
    col = w / 4
    for i, (caption, key) in enumerate((("Project number", "project_number"), ("Customer", "customer"),
                                        ("Vehicle type", "vehicle_type"), ("Standard", "standard"))):
        cx = x + i * col
        _text(painter, cx, 128.0, col - 4.0, 5.0, caption, 2.6, color=GREY)
        _text(painter, cx, 133.5, col - 4.0, 7.0, fields.get(key, "") or "–", 4.2, bold=True)
    painter.setPen(QPen(QColor("black"), 0.2))
    painter.drawLine(QRectF(x, 146.0, w, 0).topLeft(), QRectF(x, 146.0, w, 0).topRight())
    _text(painter, x, 170.0, w, 6.0,
          f"{'Released' if spec.version else 'Exported'} {datetime.date.today().isoformat()}", 3.6)
    _text(painter, x, 177.0, w, 6.0, counts, 3.6)


def _column_x() -> list[float]:
    xs, x = [], MARGIN_MM
    for _name, width, _right in _COLUMNS:
        xs.append(x)
        x += width
    return xs


def draw_index_page(painter: QPainter, spec: Spec, rows: list[Entry], number: int, of: int,
                    page_index: int, links: list[Link]) -> None:
    """One page of the sheet index; every sheet and report line becomes a link."""
    full = A4_W - 2 * MARGIN_MM
    _text(painter, MARGIN_MM, MARGIN_MM, full / 2, 8.0, "Sheet Index", 5.5, bold=True)
    _text(painter, MARGIN_MM + full / 2, MARGIN_MM, full / 2, 8.0, _project_line(spec), 2.8, color=GREY, right=True)
    xs = _column_x()
    head_y = INDEX_TOP_MM - ROW_MM - 1.0
    for (name, width, right), x in zip(_COLUMNS, xs):
        _text(painter, x + 1.0, head_y, width - 2.0, ROW_MM, name, 2.8, bold=True, right=right)
    painter.setPen(QPen(QColor("black"), 0.3))
    painter.drawLine(QRectF(MARGIN_MM, INDEX_TOP_MM - 0.6, full, 0).topLeft(),
                     QRectF(MARGIN_MM, INDEX_TOP_MM - 0.6, full, 0).topRight())
    for i, e in enumerate(rows):
        y = INDEX_TOP_MM + i * ROW_MM
        indent = e.depth * 4.0
        if e.kind in ("folder", "heading"):
            _text(painter, xs[0] + 1.0 + indent, y, full - indent - 2.0, ROW_MM, e.text, 3.0, bold=True)
            continue
        for c, ((_name, width, right), x) in enumerate(zip(_COLUMNS, xs)):
            if c == len(_COLUMNS) - 1:
                value = str(e.page + 1) if e.page >= 0 else ""
            else:
                value = e.cells[c] if c < len(e.cells) else ""
            pad = indent if c == 1 else 0.0
            color = LINK_BLUE if c == 1 else None
            _text(painter, x + 1.0 + pad, y, width - 2.0 - pad, ROW_MM, value, 2.8, color=color, right=right)
        painter.setPen(QPen(QColor(205, 205, 205), 0.12))
        painter.drawLine(QRectF(MARGIN_MM, y + ROW_MM, full, 0).topLeft(),
                         QRectF(MARGIN_MM, y + ROW_MM, full, 0).topRight())
        if e.page >= 0:
            links.append(Link(page_index, (MARGIN_MM, y, full, ROW_MM), e.page))
    if of > 1:
        _text(painter, MARGIN_MM, A4_H - MARGIN_MM + 3.0, full, 5.0, f"Sheet Index — page {number} of {of}", 2.4,
              color=GREY, right=True)


def front_pages(jobs: list[SheetJob], spec: Spec, lay: Layout, rows: list[Entry],
                links: list[Link]) -> list[ExtraPage]:
    """The cover and the index's pages; drawing an index page adds its links."""
    out: list[ExtraPage] = []
    reports = sum(1 for e in rows if e.kind == "report")
    if spec.cover:
        counts = counts_text(jobs, reports)
        out.append(ExtraPage(A4_W, A4_H, lambda p: draw_cover(p, spec, counts)))
    for n in range(lay.index_pages):
        chunk = rows[n * INDEX_ROWS:(n + 1) * INDEX_ROWS]
        index = len(out)
        out.append(ExtraPage(A4_W, A4_H, lambda p, c=chunk, i=n, at=index:
                             draw_index_page(p, spec, c, i + 1, lay.index_pages, at, links)))
    return out


# ── Links between sheet ports ────────────────────────────────────────────────

def _destination(places: list[tuple[sp.Page, int]], x: float, y: float
                 ) -> tuple[int, tuple[float, float, float, float] | None]:
    """The page of a sheet that shows the point (x, y), and the part of it to show (mm on the page) if it is large."""
    drawn = [(p, i) for p, i in places if p.kind != "map"] or places
    page, index = drawn[0]
    for p, i in drawn:
        sx, sy, sw, sh = p.source
        if sx <= x <= sx + sw and sy <= y <= sy + sh:
            page, index = p, i
            break
    if max(page.paper_w, page.paper_h) <= LARGE_MM:
        return index, None
    px, py = _on_page(page, x, y)
    ww, wh = min(WINDOW_MM[0], page.paper_w), min(WINDOW_MM[1], page.paper_h)
    left = min(max(px - ww / 2, 0.0), page.paper_w - ww)
    top = min(max(py - wh / 2, 0.0), page.paper_h - wh)
    return index, (left, top, ww, wh)


def _on_page(page: sp.Page, x: float, y: float) -> tuple[float, float]:
    sx, sy, sw, sh = page.source
    tx, ty, tw, th = page.target
    return tx + (x - sx) * tw / sw, ty + (y - sy) * th / sh


def port_links(jobs: list[SheetJob], lay: Layout) -> list[Link]:
    """Every sheet port drawn on a page → its matching port on another sheet of the PDF."""
    from app.canvas.items.port_item import SheetPortItem
    from app.database import net_queries as nq
    out: list[Link] = []
    for job in jobs:
        for item in job.scene.items():
            if not isinstance(item, SheetPortItem):
                continue
            partner = next((o for o, _name in nq.matching_ports(item.port_data) if o.sheet_id in lay.places), None)
            if partner is None:
                continue
            target, window = _destination(lay.places[partner.sheet_id], partner.x, partner.y)
            r = item.sceneBoundingRect()
            for page, index in lay.places[job.sheet_id]:
                if page.kind == "map":
                    continue
                sx, sy, sw, sh = page.source
                part = r.intersected(QRectF(sx, sy, sw, sh))
                if part.isEmpty():
                    continue
                x0, y0 = _on_page(page, part.left(), part.top())
                x1, y1 = _on_page(page, part.right(), part.bottom())
                out.append(Link(index, (x0, y0, x1 - x0, y1 - y0), target, window))
    return out


# ── Reports ──────────────────────────────────────────────────────────────────

def report_pdfs(spec: Spec, folder: Path) -> list[Report]:
    """The chosen workbooks as PDFs in `folder` (as Export Reports writes them)."""
    from pypdf import PdfReader

    from app.exports import writers
    if spec.reports is None:
        return []
    head = run.header()
    out: list[Report] = []
    for i, book in enumerate(run.workbooks(spec.reports, spec.pieces)):
        path = writers.write_pdf(book, folder / f"report{i}.pdf", head, spec.pieces)
        out.append(Report(book.title, path, len(PdfReader(str(path)).pages)))
    return out


def _report_extras(reports: list[Report]) -> list[ExtraPage]:
    """A printer gets the reports' pages as pictures of their PDF (300 dpi)."""
    from PySide6.QtCore import QSize
    from PySide6.QtPdf import QPdfDocument
    out: list[ExtraPage] = []
    for r in reports:
        doc = QPdfDocument()
        doc.load(str(r.path))

        def draw(painter: QPainter, d: QPdfDocument, n: int) -> None:
            image = d.render(n, QSize(round(A4_W / 25.4 * 300), round(A4_H / 25.4 * 300)))
            painter.fillRect(QRectF(0, 0, A4_W, A4_H), QColor("white"))
            painter.drawImage(QRectF(0, 0, A4_W, A4_H), image)

        for n in range(doc.pageCount()):
            out.append(ExtraPage(A4_W, A4_H, lambda p, d=doc, i=n: draw(p, d, i)))
    return out


# ── Writing ──────────────────────────────────────────────────────────────────

def _plan(jobs: list[SheetJob], spec: Spec, folder: Path) -> tuple[list[Report], Layout, list[Entry]]:
    reports = report_pdfs(spec, folder)
    lay = layout(jobs, spec, [r.pages for r in reports])
    rows = entries(jobs, reports)
    for e in rows:
        if e.kind == "sheet":
            e.page = lay.first(e.sheet_id)
        elif e.kind == "report":
            e.page = lay.report_first[e.report]
    pending = -1                                    # a folder / heading leads to what follows it
    for e in reversed(rows):
        if e.kind in ("folder", "heading"):
            e.page = pending
        else:
            pending = e.page
    return reports, lay, rows


def write(jobs: list[SheetJob], path: Path, opts: Options | None = None, spec: Spec | None = None) -> Path:
    """The jobs' sheets as one PDF with port links and bookmarks, and what the spec puts round them."""
    opts = opts or Options()
    spec = spec or Spec()
    jobs = in_tree_order(jobs)
    path.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="dendrite-package-"))
    try:
        reports, lay, rows = _plan(jobs, spec, work)
        links: list[Link] = []
        front = front_pages(jobs, spec, lay, rows, links)
        if not opts.title:
            opts.title = path.stem
        sheets = sheet_pdf.write_pdf(jobs, work / "sheets.pdf", opts, front)
        links += port_links(jobs, lay)
        units = {index: sheet_pdf.page_unit(page, opts)
                 for places in lay.places.values() for page, index in places}
        heights = {index: page.paper_h for places in lay.places.values() for page, index in places}
        fd, tmp_name = tempfile.mkstemp(suffix=".pdf", dir=str(path.parent))
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            _join(sheets, reports, tmp, opts.title, spec, lay, rows, links, units, heights)
            tmp.replace(path)
        finally:
            if tmp.exists():
                tmp.unlink()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return path


def _join(sheets: Path, reports: list[Report], out: Path, title: str, spec: Spec, lay: Layout, rows: list[Entry],
          links: list[Link], units: dict[int, int], heights: dict[int, float]) -> None:
    from pypdf import PdfReader, PdfWriter
    from pypdf.annotations import Link as PdfLink
    from pypdf.generic import Fit
    writer = PdfWriter()
    writer.append(PdfReader(str(sheets)), import_outline=False)
    for r in reports:
        writer.append(PdfReader(str(r.path)), import_outline=False)

    def box(page: int, rect: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        """mm from the page's top left → PDF units from its bottom left."""
        f = 72.0 / 25.4 / units.get(page, 1)
        h = heights.get(page, A4_H)
        x, y, w, hh = rect
        return (x * f, (h - y - hh) * f, (x + w) * f, (h - y) * f)

    for link in links:
        if link.window is not None:
            left, bottom, right, top = box(link.target, link.window)
            fit = Fit.fit_rectangle(left, bottom, right, top)
        else:
            fit = Fit.fit()
        writer.add_annotation(link.page, PdfLink(rect=box(link.page, link.rect), border=[0, 0, 0],
                                                 target_page_index=link.target, fit=fit))

    # Bookmarks, nested like the folders.
    if spec.cover:
        writer.add_outline_item("Cover", 0)
    if spec.index:
        writer.add_outline_item("Sheet Index", 1 if spec.cover else 0)
    parents: dict[int, object] = {}
    for e in rows:
        if e.page < 0:
            continue
        item = writer.add_outline_item(e.text, e.page, parent=parents.get(e.depth - 1))  # type: ignore[arg-type]
        parents[e.depth] = item
        for deeper in [d for d in parents if d > e.depth]:
            del parents[deeper]
    if len(rows) > 1:
        writer.page_mode = "/UseOutlines"           # the bookmarks open with the file
    writer.add_metadata({"/Title": title, "/Creator": "Dendrite HELMS", "/Producer": "Dendrite HELMS"})
    if any(k > 1 for k in units.values()):
        writer.pdf_header = "%PDF-1.6"              # UserUnit came with PDF 1.6
    with open(out, "wb") as fh:
        writer.write(fh)


def print_package(jobs: list[SheetJob], printer, opts: Options | None = None, spec: Spec | None = None) -> None:
    """The package on a printer: cover and index, the sheets, then the reports' pages from their PDF."""
    spec = spec or Spec()
    jobs = in_tree_order(jobs)
    rect = printer.pageLayout().fullRect(QPageLayout.Unit.Millimeter)
    for job in jobs:                                 # fit / tiles on the printer's paper: the index counts them
        if job.mode != sp.SIZE:
            job.paper = (rect.width(), rect.height())
    work = Path(tempfile.mkdtemp(prefix="dendrite-package-"))
    try:
        reports, lay, rows = _plan(jobs, spec, work)
        front = front_pages(jobs, spec, lay, rows, [])
        sheet_pdf.print_jobs(jobs, printer, opts, front, _report_extras(reports))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def page_count(jobs: list[SheetJob], spec: Spec) -> int:
    """Pages before the reports (their count is known once they are written)."""
    return (1 if spec.cover else 0) + index_page_count(jobs, spec) + sheet_pdf.page_count(jobs)
