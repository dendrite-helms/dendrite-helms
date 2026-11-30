# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11c part 1 (design log §162): sheets as PDF and on the printer — at
sheet size, fitted, in 1:1 tiles; the check bar and margin notes; UserUnit for
pages longer than 200 in; black and white; the Export PDF / Print dialog.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from pypdf import PdfReader

from app.exports import sheet_pages as sp
from app.exports import sheet_pdf
from app.models.project import project
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)

PT = 25.4 / 72


def _size_mm(page) -> tuple[float, float]:
    unit = float(page.get("/UserUnit", 1))
    return float(page.mediabox.width) * PT * unit, float(page.mediabox.height) * PT * unit


def _text(page) -> str:
    return " ".join(page.extract_text().split())


def _pick(sheet_id: int, mode: str = sp.SIZE, paper: sp.Paper = "A3"):
    from app.windows.dialogs.sheet_output_dialog import Pick
    return Pick(sheet_id, mode, paper)


def _sheet_id(name: str) -> int:
    return next(s["id"] for s in project.get_sheets() if s["name"] == name)


# ── The pages (pure geometry) ────────────────────────────────────────────────

def test_standard_papers_and_sizes_of_their_own():
    assert sp.paper_of(420, 297) == "A3" and sp.paper_of(297, 420) == "A3" and sp.paper_of(1189, 841) == "A0"
    assert sp.paper_of(431.8, 279.4) == "US Tabloid" and sp.is_standard(863.6, 558.8)
    assert not sp.is_standard(2000, 800) and not sp.is_standard(800, 300)
    assert sp.size_text(420, 297) == "A3" and sp.size_text(5000, 1000) == "5000 × 1000 mm"
    whole = sp.plan(420, 297, sp.SIZE)
    assert len(whole) == 1 and whole[0].true_size and (whole[0].paper_w, whole[0].paper_h) == (420, 297)


def test_fit_to_page_scales_onto_the_paper_with_a_margin():
    (page,) = sp.plan(5000, 1000, sp.FIT, "A3")
    assert (page.paper_w, page.paper_h) == (420, 297), "landscape paper for a landscape sheet"
    assert page.scale == pytest.approx((420 - 2 * sp.FIT_MARGIN_MM) / 5000)
    x, y, w, h = page.target
    assert x == pytest.approx(sp.FIT_MARGIN_MM) and y + h / 2 == pytest.approx(297 / 2), "centred"
    assert not page.true_size and sheet_pdf.percent(page.scale) == "8.1 %"


def test_tiles_overlap_and_cover_the_sheet_after_a_map():
    pages = sp.plan(2000, 800, sp.TILES, "A4")
    grid = sp.tile_grid(2000, 800, "A4")
    tiles = pages[1:]
    assert pages[0].kind == "map" and len(tiles) == grid.rows * grid.cols
    assert (grid.paper_w, grid.paper_h) == (297, 210) or (grid.paper_w, grid.paper_h) == (210, 297)
    # Every tile is 1:1 with the margin round it; neighbours overlap by 10 mm.
    assert all(t.true_size and t.target[:2] == (sp.TILE_MARGIN_MM, sp.TILE_MARGIN_MM) for t in tiles)
    a1, a2 = tiles[0], tiles[1]
    assert (a1.name, a2.name) == ("A1", "A2")
    assert a1.source[0] + a1.source[2] - a2.source[0] == pytest.approx(sp.OVERLAP_MM)
    last = tiles[-1]
    assert last.source[0] + last.source[2] >= 2000 and last.source[1] + last.source[3] >= 800, "all covered"
    assert last.name == f"{sp.row_name(grid.rows - 1)}{grid.cols}"
    assert a2.neighbours() == {"left": "A1", "right": "A3", "down": "B2"}
    # The alignment crosses lie on the same sheet points on both tiles.
    shared = set(sp.registration_marks(a1)) & set(sp.registration_marks(a2))
    assert len(shared) == 2
    assert len(pages[0].tiles) == len(tiles), "the map draws every tile"
    assert sp.row_name(25) == "Z" and sp.row_name(26) == "AA"


def test_long_pages_get_a_user_unit():
    assert sp.user_unit(5080, 1000) == 1 and sp.user_unit(5081, 1000) == 2 and sp.user_unit(8000, 1500) == 2
    assert sp.user_unit(10000, 1000) == 2 and sp.user_unit(10200, 1000) == 3


# ── PDFs of real sheets ──────────────────────────────────────────────────────

def test_a_sheet_at_its_size_keeps_its_text_and_says_it_is_not_released(drawn, tmp_path):
    win = drawn["win"]
    sid = _sheet_id("S")
    out = win.output_sheets([_pick(sid)], sheet_pdf.Options(), True, path=tmp_path / "s.pdf")
    reader = PdfReader(str(out))
    assert len(reader.pages) == 1
    w, h = _size_mm(reader.pages[0])
    assert w == pytest.approx(420, abs=0.5) and h == pytest.approx(297, abs=0.5)
    text = _text(reader.pages[0])
    for word in ("X5", "X6", "NOT RELEASED", "100 mm", "Parts"):
        assert word in text, f"{word!r} is text in the PDF"
    assert reader.metadata is not None and reader.metadata.title == "s"
    # Released, it says nothing; without the tick neither.
    from app.database import revisions
    revisions.release(sid, "First issue", "A. Tester")
    out = win.output_sheets([_pick(sid)], sheet_pdf.Options(), True, path=tmp_path / "s2.pdf")
    assert "RELEASED" not in _text(PdfReader(str(out)).pages[0])


def test_printing_leaves_the_selection_and_the_window_alone(drawn, tmp_path):
    win = drawn["win"]
    scene = win._scene
    item = next(it for it in scene.items() if it.flags() & it.GraphicsItemFlag.ItemIsSelectable)
    item.setSelected(True)
    seen = []
    scene.selectionChanged.connect(lambda: seen.append(1))
    with scene.printed():
        assert not scene.selectedItems() and not scene.show_grid and scene.printing
    assert item.isSelected() and scene.show_grid and not scene.printing
    assert seen == [], "the window heard no selection change"
    win.output_sheets([_pick(scene.sheet_id)], sheet_pdf.Options(), path=tmp_path / "p.pdf")
    assert item.isSelected()


def test_closed_sheets_and_harness_tiles(drawn, tmp_path):
    win = drawn["win"]
    hs = project.create_sheet("Body", "harness", "Harness Table", 2000, 800, harness_id=drawn["har"],
                              true_scale=True)
    assert hs not in win._views, "never opened"
    picks = [_pick(_sheet_id("S")), _pick(hs, sp.TILES, "A4")]
    out = win.output_sheets(picks, sheet_pdf.Options(), path=tmp_path / "two.pdf")
    reader = PdfReader(str(out))
    tiles = sp.plan(2000, 800, sp.TILES, "A4")
    assert len(reader.pages) == 1 + len(tiles)
    assert hs not in win._views, "the scene was only for the moment"
    map_text = _text(reader.pages[1])
    assert "1:1 tiles on A4" in map_text and "do not measure" in map_text
    a2 = _text(reader.pages[3])
    assert "tile A2" in a2 and "100 mm" in a2 and "B2" in a2
    w, h = _size_mm(reader.pages[2])
    assert {round(w), round(h)} == {297, 210}


def test_a_long_sheet_keeps_its_true_size_both_ways(drawn, tmp_path):
    win = drawn["win"]
    hs = project.create_sheet("Long", "harness", "Custom", 8000, 1500, harness_id=drawn["har"], true_scale=True)
    out = win.output_sheets([_pick(hs)], sheet_pdf.Options(long_pages=sheet_pdf.LONG_USER_UNIT),
                            path=tmp_path / "unit.pdf")
    reader = PdfReader(str(out))
    page = reader.pages[0]
    assert float(page["/UserUnit"]) == 2 and reader.pdf_header.startswith("%PDF-1.6")
    assert float(page.mediabox.width) * PT < sp.USER_UNIT_LIMIT_MM, "within Acrobat's page limit"
    w, h = _size_mm(page)
    assert w == pytest.approx(8000, rel=1e-3) and h == pytest.approx(1500, rel=1e-3)
    out = win.output_sheets([_pick(hs)], sheet_pdf.Options(long_pages=sheet_pdf.LONG_REAL_SIZE),
                            path=tmp_path / "real.pdf")
    page = PdfReader(str(out)).pages[0]
    assert "/UserUnit" not in page and float(page.mediabox.width) * PT == pytest.approx(8000, rel=1e-3)
    fitted = win.output_sheets([_pick(hs, sp.FIT, "A3")], sheet_pdf.Options(), path=tmp_path / "fit.pdf")
    page = PdfReader(str(fitted)).pages[0]
    assert {round(v) for v in _size_mm(page)} == {420, 297} and "Printed at" in _text(page)


def _colours(path: Path) -> tuple[int, int]:
    """Coloured and black pixels of the PDF's first page."""
    from PySide6.QtCore import QSize
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    doc.load(str(path))
    img = doc.render(0, QSize(1680, 1188))
    doc.close()
    coloured = black = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixelColor(x, y)
            if max(c.red(), c.green(), c.blue()) - min(c.red(), c.green(), c.blue()) > 40:
                coloured += 1
            elif c.red() < 60:
                black += 1
    return coloured, black


def test_black_and_white(drawn, tmp_path):
    win = drawn["win"]
    sid = _sheet_id("S")
    colour = win.output_sheets([_pick(sid)], sheet_pdf.Options(), True, path=tmp_path / "c.pdf")
    mono = win.output_sheets([_pick(sid)], sheet_pdf.Options(black_and_white=True), True, path=tmp_path / "m.pdf")
    assert _colours(colour)[0] > 0, "the red release note at least"
    coloured, black = _colours(mono)
    assert coloured == 0 and black > 0
    assert "NOT RELEASED" in _text(PdfReader(str(mono)).pages[0])
    for c in (sheet_pdf.QColor(255, 191, 0), sheet_pdf.QColor(240, 240, 240)):
        assert sheet_pdf.mono_fill(c).name() == "#ffffff"
    assert sheet_pdf.mono_fill(sheet_pdf.QColor(200, 0, 0)).name() == "#000000"
    assert sheet_pdf.mono_line(sheet_pdf.QColor(255, 140, 0)).name() == "#000000"
    assert sheet_pdf.mono_line(sheet_pdf.QColor(255, 255, 255)).name() == "#ffffff"


def test_the_print_path_draws_on_the_printers_paper(drawn, tmp_path):
    from PySide6.QtGui import QPageLayout, QPageSize
    from PySide6.QtPrintSupport import QPrinter
    win = drawn["win"]
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "printed.pdf"))
    printer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                      sheet_pdf.QMarginsF(0, 0, 0, 0)))
    win.output_sheets([_pick(_sheet_id("S"), sp.FIT)], sheet_pdf.Options(), printer=printer)
    page = PdfReader(str(tmp_path / "printed.pdf")).pages[0]
    assert {round(v) for v in _size_mm(page)} == {297, 210}, "A4, turned to fit the sheet"
    assert "Printed at 65 %" in _text(page), "(210 - 16) / 297"


# ── The dialog and the menu ──────────────────────────────────────────────────

def test_the_dialog(drawn, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from app.windows.dialogs.sheet_output_dialog import SheetOutputDialog
    win = drawn["win"]
    assert win._pdf_act.shortcut().toString() == "Ctrl+Shift+E" and win._pdf_act.isEnabled()
    assert win._print_act.isEnabled()
    hs = project.create_sheet("Body", "harness", "Harness Table", 2000, 800, harness_id=drawn["har"],
                              true_scale=True)
    s = _sheet_id("S")
    dlg = SheetOutputDialog(win, False, s)
    assert [p.sheet_id for p in dlg.picks()] == [s], "this sheet"
    assert s not in dlg._outputs and hs in dlg._outputs, "A3 has no choice; the harness table has"
    assert dlg.output_mode(hs) == sp.SIZE
    dlg.tick(hs)
    dlg.set_output(hs, sp.TILES)
    assert [(p.sheet_id, p.mode, p.paper) for p in dlg.picks()] == [(s, sp.SIZE, "A3"), (hs, sp.TILES, "A4")]
    assert dlg.file_path().name.startswith("Parts – 2 Sheets – ")
    dlg._folder.setText(str(tmp_path))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    dlg._run()
    assert dlg.written is not None and dlg.written.exists()
    assert len(PdfReader(str(dlg.written)).pages) == 1 + len(sp.plan(2000, 800, sp.TILES, "A4"))
    # Printing: every sheet has the choice, Fit to paper by default.
    pdlg = SheetOutputDialog(win, True, s)
    assert pdlg.output_mode(s) == sp.FIT and pdlg._go.text() == "Print…"


def test_the_export_file_name_can_be_typed(drawn, tmp_path, monkeypatch):
    """Hand test 11c-1 E3 (§167): the proposed name is kept until the user types one."""
    from PySide6.QtWidgets import QMessageBox
    from app.windows.dialogs.sheet_output_dialog import SheetOutputDialog
    win = drawn["win"]
    s = _sheet_id("S")
    other = project.create_sheet("T", "logical", "A3", 420, 297)
    dlg = SheetOutputDialog(win, False, s)
    proposed = dlg.proposed_name()
    assert dlg._name.text() == proposed and dlg.file_path().name == proposed and not dlg._auto_name.isEnabled()
    dlg.tick(other)
    assert dlg._name.text().startswith("Parts – 2 Sheets – "), "the proposal follows the choices"
    dlg.set_file_name("Offer 12: pump/kit")
    dlg.tick(other, False)
    assert dlg._name.text() == "Offer 12: pump/kit", "a typed name stays"
    assert dlg.file_path().name == "Offer 12- pump-kit.pdf" and "Offer 12- pump-kit.pdf" in dlg._summary.text()
    dlg._folder.setText(str(tmp_path))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    dlg._run()
    assert dlg.written == tmp_path / "Offer 12- pump-kit.pdf" and dlg.written.exists()
    again = SheetOutputDialog(win, False, s)
    again.set_file_name("x.PDF")
    assert again.file_path().name == "x.PDF"
    again.set_file_name("")
    assert again._name.text() == again.proposed_name() == again.file_path().name, "emptied: automatic again"
