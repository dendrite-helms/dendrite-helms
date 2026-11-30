# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Writing a Workbook (tables.py) as Excel, CSV or PDF (design log §105).

Excel   one worksheet per table: company name, report title, project and date
        above it, the logo top right; the header row frozen; BOM pieces as
        grouped rows (Excel's +/−) under their line; amber rows as in the app.
CSV     one file per table; European Excel settings: semicolon separators,
        decimal comma, UTF-8 marked (BOM) so Excel reads Ø and ². Headings
        become a first column (e.g. Category).
PDF     A4 landscape, the tables as sections; a header with the logo, company,
        report and project, a footer with the date and "page x of y".
"""

from __future__ import annotations

import csv
import io
import os
from pathlib import Path

from app.exports.tables import HEADING, PIECE, Header, Row, Table, Workbook

AMBER = "B85C00"
_HEADER_FILL = "E8EBF0"
_HEADING_FILL = "F3F4F6"


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


# ═══════════════════════════════════════════════════════════════════
# EXCEL
# ═══════════════════════════════════════════════════════════════════

def write_xlsx(book: Workbook, path: Path, header: Header) -> Path:
    from openpyxl import Workbook as XlBook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    xl = XlBook()
    xl.remove(xl.active)  # type: ignore[arg-type]  # the empty default sheet
    bold = Font(bold=True)
    amber = Font(color=AMBER)
    amber_bold = Font(color=AMBER, bold=True)
    head_fill = PatternFill("solid", fgColor=_HEADER_FILL)
    heading_fill = PatternFill("solid", fgColor=_HEADING_FILL)
    line = Border(bottom=Side(style="thin", color="9AA3AF"))
    for table in book.tables:
        ws = xl.create_sheet(table.name[:31])
        ncols = len(table.columns)
        ws["A1"] = header.company or ""
        ws["A1"].font = Font(bold=True, size=14)
        ws["A2"] = table.title
        ws["A2"].font = Font(bold=True, size=12)
        ws["A3"] = f"Project: {header.project}    Exported: {header.date}"
        ws["A3"].font = Font(color="6B7280", size=9)
        if header.logo_png:
            _xlsx_logo(ws, header.logo_png, get_column_letter(max(ncols, 2)))
        top = 5
        for c, title in enumerate(table.columns, start=1):
            cell = ws.cell(row=top, column=c, value=title)
            cell.font, cell.fill, cell.border = bold, head_fill, line
            if c - 1 in table.numeric:
                cell.alignment = Alignment(horizontal="right")
        ws.freeze_panes = ws.cell(row=top + 1, column=1)
        widths = [len(t) for t in table.columns]
        r = top
        for row in table.rows:
            r += 1
            for c, value in enumerate(row.values, start=1):
                cell = ws.cell(row=r, column=c, value=value if value != "" else None)
                if row.kind == HEADING:
                    cell.font, cell.fill = bold, heading_fill
                elif row.warn:
                    cell.font = amber_bold if row.kind != PIECE else amber
                if row.kind == PIECE and c == 2:
                    cell.alignment = Alignment(indent=2)
                elif c - 1 in table.numeric:
                    cell.alignment = Alignment(horizontal="right")
                widths[c - 1] = max(widths[c - 1], len(_text(value)) + (4 if row.kind == PIECE and c == 2 else 0))
            if row.kind == PIECE:
                ws.row_dimensions[r].outlineLevel = 1
        if not table.rows:
            ws.cell(row=top + 1, column=1, value=table.empty_text).font = Font(italic=True, color="6B7280")
        ws.sheet_properties.outlinePr.summaryBelow = False      # a line's pieces are below it
        for c, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(c)].width = min(max(w + 2, 8), 60)
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = f"{top}:{top}"
    path.parent.mkdir(parents=True, exist_ok=True)
    xl.save(path)
    return path


def _xlsx_logo(ws, png: bytes, column: str) -> None:
    from openpyxl.drawing.image import Image as XlImage
    try:
        image = XlImage(io.BytesIO(png))
    except Exception:          # an unreadable logo is left out, the export goes on
        return
    height = 48.0
    if image.height:
        image.width = image.width * height / image.height  # type: ignore[misc]
        image.height = height  # type: ignore[misc]
    ws.add_image(image, f"{column}1")


# ═══════════════════════════════════════════════════════════════════
# CSV
# ═══════════════════════════════════════════════════════════════════

def _csv_value(value: object) -> str:
    """European Excel: a decimal comma."""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return f"{value:g}".replace(".", ",")
    return _text(value)


def write_csv(table: Table, path: Path, pieces: bool = False) -> Path:
    """One table as a CSV file (semicolon, decimal comma, UTF-8 with BOM)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        out = csv.writer(fh, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        lead = [table.group_column] if table.group_column else []
        extra = ["Level"] if pieces and any(r.kind == PIECE for r in table.rows) else []
        out.writerow(lead + extra + table.columns)
        group = ""
        for row in table.rows:
            if row.kind == HEADING:
                group = _text(row.values[0])
                continue
            if row.kind == PIECE and not pieces:
                continue
            level = (["piece" if row.kind == PIECE else "line"] if extra else [])
            out.writerow(([group] if lead else []) + level + [_csv_value(v) for v in row.values])
    return path


# ═══════════════════════════════════════════════════════════════════
# PDF
# ═══════════════════════════════════════════════════════════════════

_FONT_CANDIDATES = [
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]
_fonts: tuple[str, str, bool] | None = None   # (regular, bold, has an arrow glyph)


def _pdf_fonts() -> tuple[str, str, bool]:
    """A font with Ø, ², → … (Arial / DejaVu), else ReportLab's Vera (no →)."""
    global _fonts
    if _fonts is not None:
        return _fonts
    import reportlab
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for regular, bold in _FONT_CANDIDATES:
        if os.path.exists(regular):
            try:
                pdfmetrics.registerFont(TTFont("DH-Regular", regular))
                pdfmetrics.registerFont(TTFont("DH-Bold", bold if os.path.exists(bold) else regular))
                _fonts = ("DH-Regular", "DH-Bold", True)
                return _fonts
            except Exception:
                continue
    folder = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
    pdfmetrics.registerFont(TTFont("DH-Regular", os.path.join(folder, "Vera.ttf")))
    pdfmetrics.registerFont(TTFont("DH-Bold", os.path.join(folder, "VeraBd.ttf")))
    _fonts = ("DH-Regular", "DH-Bold", False)
    return _fonts


def write_pdf(book: Workbook, path: Path, header: Header, pieces: bool = True) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import (
        KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table as PdfTable, TableStyle,
    )
    from xml.sax.saxutils import escape

    regular, bold, arrows = _pdf_fonts()

    def plain(text: str) -> str:
        return text if arrows else text.replace("→", "->")

    def clean(text: str) -> str:          # for Paragraphs (their markup)
        return escape(plain(text))

    page_w, page_h = landscape(A4)
    margin = 12 * mm
    body = ParagraphStyle("body", fontName=regular, fontSize=7.5, leading=9.2)
    body_bold = ParagraphStyle("bodyb", parent=body, fontName=bold)
    amber = colors.HexColor("#" + AMBER)
    title_style = ParagraphStyle("title", fontName=bold, fontSize=12, leading=15, spaceAfter=4)
    logo = None
    if header.logo_png:
        try:
            logo = ImageReader(io.BytesIO(header.logo_png))
        except Exception:
            logo = None

    def decorate(canvas, doc) -> None:
        canvas.saveState()
        y = page_h - margin + 2 * mm
        x = margin
        if logo is not None:
            iw, ih = logo.getSize()
            h = 10 * mm
            w = iw * h / ih if ih else h
            canvas.drawImage(logo, x, y - h + 2 * mm, width=w, height=h, mask="auto")
            x += w + 4 * mm
        canvas.setFont(bold, 10)
        canvas.drawString(x, y - 2 * mm, plain(header.company or ""))
        canvas.setFont(regular, 8)
        canvas.drawRightString(page_w - margin, y - 2 * mm, plain(book.title))
        canvas.drawRightString(page_w - margin, y - 6 * mm, plain(f"Project: {header.project}"))
        canvas.setStrokeColor(colors.HexColor("#9AA3AF"))
        canvas.line(margin, y - 9 * mm, page_w - margin, y - 9 * mm)
        canvas.setFont(regular, 7.5)
        canvas.drawString(margin, margin - 6 * mm, f"Exported {header.date}")
        canvas.restoreState()

    from reportlab.pdfgen.canvas import Canvas

    class _Canvas(Canvas):
        """'page x of y': pages are kept until the end, then numbered."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._pages: list[dict] = []

        def showPage(self):          # noqa: N802 (ReportLab's name)
            self._pages.append(dict(self.__dict__))
            self._startPage()  # type: ignore[attr-defined]

        def save(self):
            total = len(self._pages)
            for state in self._pages:
                self.__dict__.update(state)
                self.setFont(regular, 7.5)
                self.drawRightString(page_w - margin, margin - 6 * mm, f"page {self.getPageNumber()} of {total}")
                super().showPage()
            super().save()

    story: list = []
    frame_w = page_w - 2 * margin
    for n, table in enumerate(book.tables):
        if n:
            story.append(PageBreak())
        story.append(Paragraph(clean(table.title), title_style))
        rows = [r for r in table.rows if pieces or r.kind != PIECE]
        if not rows:
            story.append(Paragraph(clean(table.empty_text), body))
            continue
        data = [[Paragraph(clean(c), body_bold) for c in table.columns]]
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + _HEADER_FILL)),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#9AA3AF")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 1.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]
        for i, row in enumerate(rows, start=1):
            data.append(_pdf_row(row, table, body, body_bold, amber, clean))
            if row.kind == HEADING:
                style += [("SPAN", (0, i), (-1, i)),
                          ("BACKGROUND", (0, i), (-1, i), colors.HexColor("#" + _HEADING_FILL))]
            elif row.kind != PIECE:
                style.append(("LINEABOVE", (0, i), (-1, i), 0.25, colors.HexColor("#D1D5DB")))
        widths = _pdf_widths(table, rows, frame_w)
        pdf_table = PdfTable(data, colWidths=widths, repeatRows=1)
        pdf_table.setStyle(TableStyle(style))
        story.append(KeepTogether([pdf_table]) if len(rows) < 8 else pdf_table)
        story.append(Spacer(1, 4 * mm))

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=margin, rightMargin=margin,
                            topMargin=margin + 12 * mm, bottomMargin=margin, title=book.title,
                            author=header.company or "", subject=header.project)
    doc.build(story, onFirstPage=decorate, onLaterPages=decorate, canvasmaker=_Canvas)
    return path


def _pdf_row(row: Row, table: Table, body, body_bold, amber, clean) -> list:
    from reportlab.lib.styles import ParagraphStyle
    if row.kind == HEADING:
        return [_para(_text(row.values[0]), body_bold, clean)] + [""] * (len(table.columns) - 1)
    style = body_bold if row.kind != PIECE and row.warn else body
    if row.warn:
        style = ParagraphStyle("w", parent=style, textColor=amber)
    cells = []
    for c, value in enumerate(row.values):
        cell_style = style
        if c in table.numeric:
            cell_style = ParagraphStyle("n", parent=style, alignment=2)
        elif row.kind == PIECE and c == 1:
            cell_style = ParagraphStyle("p", parent=style, leftIndent=8)
        cells.append(_para(_text(value), cell_style, clean))
    return cells


def _para(text: str, style, clean):
    from reportlab.platypus import Paragraph
    return Paragraph(clean(text), style)


def _pdf_widths(table: Table, rows: list[Row], total: float) -> list[float]:
    """
    Column widths from the measured text: short columns (numbers, IDs) keep
    their natural width, long text columns share what is left and wrap.
    """
    from reportlab.pdfbase.pdfmetrics import stringWidth
    regular, bold, _arrows = _pdf_fonts()
    pad = 8.0
    natural = [stringWidth(c, bold, 7.5) + pad for c in table.columns]
    floor = [max(stringWidth(w, bold, 7.5) for w in c.split() or [""]) + pad for c in table.columns]
    for row in rows:
        if row.kind == HEADING:
            continue
        for c, value in enumerate(row.values):
            text = _text(value)[:70]
            natural[c] = max(natural[c], stringWidth(text, regular, 7.5) + pad + (8 if row.kind == PIECE else 0))
            longest_word = max((stringWidth(w, regular, 7.5) for w in text.split()), default=0.0)
            floor[c] = max(floor[c], min(longest_word, 90.0) + pad)
    if sum(natural) <= total:
        spare = total - sum(natural)
        return [w + spare * w / sum(natural) for w in natural]
    short = [w <= 70 for w in natural]
    fixed = sum(w for w, s_ in zip(natural, short) if s_)
    wide = [w for w, s_ in zip(natural, short) if not s_]
    room = max(total - fixed, sum(f for f, s_ in zip(floor, short) if not s_))
    widths = [w if s_ else max(f, w * room / sum(wide)) for w, f, s_ in zip(natural, floor, short)]
    scale = total / sum(widths)
    return [w * scale for w in widths]
