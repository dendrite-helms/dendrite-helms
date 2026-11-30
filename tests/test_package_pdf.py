# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11c part 2 (design log §162 points 2–4, 8c): several sheets as one PDF
with sheet ports as links and bookmarks; the drawing package (cover, sheet
index, reports); named publications kept in the project.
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

from app.database import net_queries as nq
from app.database import sheet_folder_queries as fq
from app.exports import package, run
from app.exports import publications as pubs
from app.exports import sheet_pages as sp
from app.exports import sheet_pdf
from app.models.net import SheetPortData
from app.models.project import project
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)
from test_sheet_pdf import _pick, _sheet_id, _size_mm, _text

PT = 25.4 / 72


def _outline(reader: PdfReader) -> list[tuple[int, str, int]]:
    """(depth, title, page number from 1) of every bookmark."""
    out: list[tuple[int, str, int]] = []

    def walk(items, depth: int) -> None:
        for it in items:
            if isinstance(it, list):
                walk(it, depth + 1)
            else:
                out.append((depth, str(it.title), (reader.get_destination_page_number(it) or 0) + 1))

    walk(reader.outline, 0)
    return out


def _links(reader: PdfReader, page: int) -> list[tuple[tuple[float, ...], int, str]]:
    """(rect in mm from the page's bottom left, target page from 1, fit) of a page's links."""
    numbers = {p.indirect_reference.idnum: i + 1 for i, p in enumerate(reader.pages)}  # type: ignore[union-attr]
    out = []
    for ref in reader.pages[page - 1].get("/Annots") or []:
        a = ref.get_object()
        dest = a["/Dest"]
        out.append((tuple(round(float(v) * PT, 1) for v in a["/Rect"]), numbers[dest[0].idnum], str(dest[1])))
    return out


def _port(sheet_id: int, name: str, x: float, y: float) -> int:
    return nq.create_sheet_port(SheetPortData(sheet_id=sheet_id, port_name=name, net_name="", direction="out",
                                              x=x, y=y))


def _project(drawn) -> dict[str, int]:
    """S (A3) at the top; folder Power with P1 (A4) and P2 (A3); a harness table 2000 × 800; ports S ↔ P2."""
    s = _sheet_id("S")
    folder = fq.create_folder("Power")
    p1 = project.create_sheet("P1", "logical", "A4", 297, 210)
    p2 = project.create_sheet("P2", "logical", "A3", 420, 297)
    fq.move_sheet(p1, folder)
    fq.move_sheet(p2, folder)
    hs = project.create_sheet("Body", "harness", "Harness Table", 2000, 800, harness_id=drawn["har"],
                              true_scale=True)
    _port(s, "LINK", 100, 200)
    _port(p2, "LINK", 300, 100)
    _port(p1, "ALONE", 50, 50)
    drawn["win"]._open_sheet(p1)          # S, drawn before its port was added, is drawn again when printed
    return {"s": s, "p1": p1, "p2": p2, "hs": hs, "folder": folder}


# ── Sheet ports as links, bookmarks ──────────────────────────────────────────

def test_chosen_sheets_get_port_links_and_bookmarks(drawn, tmp_path):
    win, ids = drawn["win"], _project(drawn)
    out = win.output_sheets([_pick(ids["s"]), _pick(ids["p1"]), _pick(ids["p2"])], sheet_pdf.Options(),
                            path=tmp_path / "chosen.pdf")
    reader = PdfReader(str(out))
    assert len(reader.pages) == 3 and "Sheet Index" not in _text(reader.pages[0]), "no cover, no index"
    (there,) = _links(reader, 1)
    (back,) = _links(reader, 3)
    assert there[1] == 3 and back[1] == 1 and there[2] == "/Fit", "each port leads to its partner's page"
    left, bottom, right, top = there[0]
    assert left <= 100 <= right and bottom <= 297 - 200 <= top, "the link lies on the port"
    assert _links(reader, 2) == [], "a port with no partner in the PDF is no link"
    assert _outline(reader) == [(0, "1  S", 1), (0, "Power", 2), (1, "2  P1", 2), (1, "3  P2", 3)]
    # Without its partner in the PDF a port is not a link; one sheet alone is written as before.
    alone = win.output_sheets([_pick(ids["s"]), _pick(ids["p1"])], sheet_pdf.Options(), path=tmp_path / "two.pdf")
    assert _links(PdfReader(str(alone)), 1) == []


def test_pages_follow_the_sheet_tree(drawn):
    ids = _project(drawn)
    project.create_sheet("Last", "logical", "A3", 420, 297)
    fq.move_sheet(ids["s"], ids["folder"])                    # S is now last in the folder
    tree = package.sheet_tree([s["id"] for s in project.get_sheets()])
    assert [(e.kind, e.depth, e.text.split("  ")[-1]) for e in tree] == [
        ("folder", 0, "Power"), ("sheet", 1, "P1"), ("sheet", 1, "P2"), ("sheet", 1, "S"),
        ("sheet", 0, "Body"), ("sheet", 0, "Last")]
    assert [e.text for e in package.sheet_tree([ids["hs"]])] == ["4  Body"], "a folder with none of the sheets"


def test_a_link_into_a_large_sheet_shows_the_part_round_the_port(drawn, tmp_path):
    win, ids = drawn["win"], _project(drawn)
    _port(ids["hs"], "FAR", 1990, 795)
    _port(ids["p1"], "FAR", 100, 100)
    win._open_sheet(ids["s"])
    out = win.output_sheets([_pick(ids["p1"]), _pick(ids["hs"])], sheet_pdf.Options(), path=tmp_path / "far.pdf")
    reader = PdfReader(str(out))
    link = next(a.get_object() for a in reader.pages[0]["/Annots"])
    dest = link["/Dest"]
    assert str(dest[1]) == "/FitR"
    left, bottom, right, top = (float(v) * PT for v in dest[2:6])
    assert right - left == pytest.approx(420, abs=1) and top - bottom == pytest.approx(297, abs=1)
    assert left <= 1990 <= right and bottom <= 800 - 795 <= top and right == pytest.approx(2000, abs=1)
    # As tiles, the link leads to the tile the port is on.
    tiles = win.output_sheets([_pick(ids["p1"]), _pick(ids["hs"], sp.TILES, "A4")], sheet_pdf.Options(),
                              path=tmp_path / "tiles.pdf")
    reader = PdfReader(str(tiles))
    (_rect, target, fit) = _links(reader, 1)[0]
    assert fit == "/Fit" and target == len(reader.pages), "the last tile: bottom right"


# ── The package ──────────────────────────────────────────────────────────────

def _spec(drawn, **over) -> package.Spec:
    values = dict(cover=True, index=True, reports=run.Choice([drawn["har"]], {run.BOM}, True))
    values.update(over)
    return package.Spec(**values)


def test_the_package_has_a_cover_an_index_and_the_reports(drawn, tmp_path):
    from app.database import revisions
    from app.database import title_block as tb
    win, ids = drawn["win"], _project(drawn)
    tb.set_project_fields(company="ACME", project_number="P-7", customer="Customer X")
    revisions.release(ids["p1"], "First issue", "T")
    picks = [_pick(ids["s"]), _pick(ids["p1"]), _pick(ids["p2"]), _pick(ids["hs"], sp.FIT, "A3")]
    out = win.output_sheets(picks, sheet_pdf.Options(), path=tmp_path / "package.pdf", spec=_spec(drawn))
    reader = PdfReader(str(out))
    cover, index = _text(reader.pages[0]), _text(reader.pages[1])
    for text in ("ACME", "Parts", "Drawing Package", "P-7", "Customer X", "4 sheets · 2 reports",
                 "1 released, 3 drafts"):
        assert text in cover, text
    for text in ("Sheet Index", "Power", "P1", "Released", "Draft", "2000 × 800 mm", "Harness", "Reports",
                 "Harness BOM — Body", "Infrastructure BOM"):
        assert text in index, text
    assert {round(v) for v in _size_mm(reader.pages[0])} == {297, 210}
    marks = _outline(reader)
    assert [m[1] for m in marks] == ["Cover", "Sheet Index", "1  S", "Power", "2  P1", "3  P2", "4  Body",
                                     "Reports", "Harness BOM — Body", "Infrastructure BOM"]
    assert marks[2][2] == 3 and marks[4][2] == 4 and marks[6][2] == 6 and marks[8][2] == 7
    assert "Harness BOM" in _text(reader.pages[marks[8][2] - 1])
    assert "Infrastructure" in _text(reader.pages[marks[9][2] - 1])
    assert len(reader.pages) > marks[9][2] - 1
    rows = _links(reader, 2)
    assert sorted(t for _r, t, _f in rows) == sorted([3, 4, 5, 6, marks[8][2], marks[9][2]]), "every line a link"
    assert reader.metadata is not None and reader.metadata.title == "package"
    assert _links(reader, 3)[0][1] == 5, "S's port → P2, after the cover and index"


def test_a_package_without_cover_or_reports_and_a_version(drawn, tmp_path):
    win, ids = drawn["win"], _project(drawn)
    out = win.output_sheets([_pick(ids["s"]), _pick(ids["p2"])], sheet_pdf.Options(), path=tmp_path / "a.pdf",
                            spec=package.Spec(title="Service manual", index=True))
    reader = PdfReader(str(out))
    assert len(reader.pages) == 3 and "Service manual" in _text(reader.pages[0])
    assert "Reports" not in _text(reader.pages[0])
    out = win.output_sheets([_pick(ids["s"])], sheet_pdf.Options(), path=tmp_path / "b.pdf",
                            spec=package.Spec(cover=True, version="3"))
    assert "Project version 3" in _text(PdfReader(str(out)).pages[0])


def test_a_long_index_runs_over_pages_and_a_long_sheet_keeps_its_unit(drawn, tmp_path):
    win, ids = drawn["win"], _project(drawn)
    extra = [project.create_sheet(f"N{i}", "logical", "A4", 297, 210) for i in range(package.INDEX_ROWS)]
    from app.database import instance_queries as iq
    from app.models.instance import HarnessData
    long_id = project.create_sheet("Long", "harness", "Custom", 8000, 1500,
                                   harness_id=iq.create_harness(HarnessData(name="Long")), true_scale=True)
    picks = [_pick(i) for i in (ids["s"], *extra, long_id)]
    out = win.output_sheets(picks, sheet_pdf.Options(), path=tmp_path / "long.pdf",
                            spec=package.Spec(index=True))
    reader = PdfReader(str(out))
    assert "page 1 of 2" in _text(reader.pages[0]) and "page 2 of 2" in _text(reader.pages[1])
    last = reader.pages[-1]
    assert last.get("/UserUnit") == 2 and {round(v) for v in _size_mm(last)} == {8000, 1500}
    assert reader.pdf_header == "%PDF-1.6"
    assert _links(reader, 2)[-1][1] == len(reader.pages)


def test_printing_a_package(drawn, tmp_path):
    from PySide6.QtGui import QPageLayout, QPageSize
    from PySide6.QtPrintSupport import QPrinter
    win, ids = drawn["win"], _project(drawn)
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "printed.pdf"))
    printer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                      sheet_pdf.QMarginsF(0, 0, 0, 0)))
    win.output_sheets([_pick(ids["s"], sp.FIT), _pick(ids["p1"], sp.FIT)], sheet_pdf.Options(), printer=printer,
                      spec=_spec(drawn))
    reader = PdfReader(str(tmp_path / "printed.pdf"))
    assert "Drawing Package" in _text(reader.pages[0]) and "Sheet Index" in _text(reader.pages[1])
    assert "Printed at" in _text(reader.pages[2])
    assert len(reader.pages) >= 6, "cover, index, two sheets, and the two reports' pages as pictures"
    assert all({round(v) for v in _size_mm(p)} == {297, 210} for p in reader.pages)


# ── Publications ─────────────────────────────────────────────────────────────

def test_publications_are_kept_in_the_project(drawn):
    ids = _project(drawn)
    assert pubs.all_publications() == []
    default = pubs.default_package()
    assert default.package and default.report_harnesses == [drawn["har"]] and default.workbooks == ["BOM"]
    assert default.infrastructure and default.title == "Drawing Package"
    pub = pubs.Publication(name="  Service  manual ", what=pubs.CHOSEN,
                           sheets=[[ids["s"], sp.SIZE], [ids["hs"], sp.TILES]], report_harnesses=[drawn["har"], 999])
    pubs.save(pub)
    pubs.save(pubs.Publication(name="Alpha", sheets=[[ids["p1"], sp.SIZE]]))
    assert [p.name for p in pubs.all_publications()] == ["Alpha", "Service manual"]
    got = pubs.get("Service manual")
    assert got is not None and got.sheet_modes() == [(ids["s"], sp.SIZE), (ids["hs"], sp.TILES)]
    assert got.title == "Service manual"
    project.delete_sheet(ids["hs"])
    present = pubs.present(got)
    assert present.sheet_modes() == [(ids["s"], sp.SIZE)] and present.report_harnesses == [drawn["har"]]
    pubs.save(pubs.Publication(name="Alpha", sheets=[[ids["p2"], sp.SIZE]]))       # replaces
    again = pubs.get("Alpha")
    assert again is not None and again.sheet_modes() == [(ids["p2"], sp.SIZE)] and len(pubs.all_publications()) == 2
    pubs.delete("Alpha")
    assert [p.name for p in pubs.all_publications()] == ["Service manual"]
    with pytest.raises(ValueError):
        pubs.save(pubs.Publication(name="  "))


def test_the_dialog_makes_packages_and_publications(drawn, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from app.windows.dialogs.sheet_output_dialog import SheetOutputDialog
    win, ids = drawn["win"], _project(drawn)
    monkeypatch.setattr(run, "default_folder", lambda: tmp_path)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    dlg = SheetOutputDialog(win, False, ids["s"])
    assert [p.sheet_id for p in dlg.picks()] == [ids["s"]] and dlg._pack.isHidden()
    dlg.choose_package()
    assert len(dlg.picks()) == 4 and not dlg._pack.isHidden(), "a package starts with every sheet"
    assert dlg.file_path().name.startswith("Parts – Drawing Package – ")
    assert "plus cover, sheet index, 2 reports" in dlg._summary.text()
    dlg.tick(ids["hs"], False)
    dlg._package.setChecked(True)
    assert len(dlg.picks()) == 3, "…once: the ticks are the user's after that"
    dlg._run()
    assert dlg.written is not None
    reader = PdfReader(str(dlg.written))
    assert "Drawing Package" in _text(reader.pages[0]) and "Sheet Index" in _text(reader.pages[1])

    # Saved under a name, chosen again in a new dialog, and made from the File menu.
    dlg = SheetOutputDialog(win, False, ids["s"])
    dlg.choose_package()
    dlg.tick(ids["p1"], False)
    dlg.set_output(ids["hs"], sp.FIT)
    dlg._cover.setChecked(False)
    dlg._manufacturing.setChecked(True)
    dlg.save_publication("Service manual")
    assert dlg._pub.currentData() == "Service manual"
    assert dlg.file_path().name.startswith("Parts – Service manual – ")
    saved = pubs.get("Service manual")
    assert saved is not None and saved.package and not saved.cover and saved.workbooks == ["BOM", "Manufacturing"]
    assert sorted(saved.sheet_modes()) == [(ids["s"], sp.SIZE), (ids["p2"], sp.SIZE), (ids["hs"], sp.FIT)]

    fresh = SheetOutputDialog(win, False, ids["p1"])
    assert fresh._this.isChecked() and fresh._pub.count() == 2
    fresh._pub.setCurrentIndex(1)
    assert fresh._package.isChecked() and not fresh._cover.isChecked() and fresh._manufacturing.isChecked()
    assert sorted((p.sheet_id, p.mode) for p in fresh.picks()) == [(ids["s"], sp.SIZE), (ids["p2"], sp.SIZE),
                                                                    (ids["hs"], sp.FIT)]

    win._fill_publication_menu()
    assert [a.text() for a in win._publication_menu.actions()] == ["Service manual"]
    written = win.export_publication("Service manual", ask=False)
    assert written is not None and written.parent == tmp_path and written.name.startswith("Parts – Service manual")
    reader = PdfReader(str(written))
    first = _text(reader.pages[0])
    assert "Sheet Index" in first and "Service manual" in first and "Manufacturing Specification — Body" in first
    project.delete_sheet(ids["s"])
    project.delete_sheet(ids["p2"])
    project.delete_sheet(ids["hs"])
    assert win.export_publication("Service manual", ask=False) is None, "none of its sheets are left"
    pubs.delete("Service manual")
    win._fill_publication_menu()
    assert not win._publication_menu.actions()[0].isEnabled()

    # Printing has the package too, and no publications row.
    pdlg = SheetOutputDialog(win, True, ids["p1"])
    assert pdlg._package.text().startswith("Package") and pdlg._pub.parent() is not pdlg._table


def test_a_saved_publication_is_an_undo_step_and_marks_the_project(drawn, monkeypatch):
    from app.database.undo import undo
    from app.windows.dialogs import sheet_output_dialog as sod
    win, ids = drawn["win"], _project(drawn)
    undo.mark()

    def run_dialog(self) -> int:
        self.tick(ids["p2"])
        self.save_publication("Review")
        return 0

    monkeypatch.setattr(sod.SheetOutputDialog, "exec", run_dialog)
    win.open_sheet_output()
    assert pubs.get("Review") is not None and win.isWindowModified()
    undo.mark()
    assert undo.undo_name == "Edit Publications"
    undo.undo()
    assert pubs.get("Review") is None
