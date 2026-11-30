# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 7c — exports (design log §105): per harness a BOM workbook (Components,
Wire List) and a Manufacturing workbook (Wire List, Connector Pin Table,
Unconnected Pins, Unassigned, Connections, Design Rules, Segments); an
Infrastructure workbook; Excel / CSV (European) / PDF; company name and
logo per project; the NOT_IN_HARNESS design rule. Fixture as test_reports:
X1 (4 pins), X2, X3 (2 pins) in Engine Harness, wires X1:1 → X2:1, X1:2 →
X3:1 and the jumper X1:3 → X1:4; S1 500, S2 800, S3 300 mm.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import manufacturing_queries as mq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.exports import build, run, writers
from app.exports.tables import HEADING, PIECE
from app.models.component import TerminalGroup, TerminalGroupEntry, TerminalGroupSeal

from test_harness_sheet import win  # noqa: F401
from test_reports import _comp, h  # noqa: F401
from test_wire_pin_links import _place, qapp  # noqa: F401


@pytest.fixture
def typed(win, h):
    """Wire types, and a terminal group with a seal and a cavity plug on X2 / X3 (one part)."""
    wtq.set_wire_type(win.ids["w12"], h["W10"])          # OD 1.9
    wtq.set_wire_type(win.ids["w13"], h["W05"])          # no OD
    wtq.set_wire_type(win.ids["jumper"], h["W05"])
    term = _comp("TERM-E", "terminal", "T-77", min_cross_section_mm2=0.35, max_cross_section_mm2=1.5)
    group = cq.create_terminal_group(TerminalGroup(
        name="GRP-E", cavity_plug_part_num="PLUG-E",
        entries=[TerminalGroupEntry(terminal_component_id=term, min_cross_section_mm2=0.35,
                                    max_cross_section_mm2=1.5)],
        seals=[TerminalGroupSeal(min_wire_diameter_mm=1.5, max_wire_diameter_mm=2.2, seal_part_number="SEAL-E")]))
    x2 = iq.get_instance(win.ids["X2"])
    cq.set_pins_terminal_group([p.id for p in cq.get_pins(x2.component_id)], group)
    db.execute("UPDATE wire_connections SET to_terminal_id = ? WHERE id = ?", (term, win.ids["w12"]))
    db.commit()
    return h


def _table(book, name):
    return next(t for t in book.tables if t.name == name)


# ── Workbooks ─────────────────────────────────────────────────────────────────

def test_bom_workbook_has_components_and_wire_list(win, typed):
    book = build.bom_workbook(win.ids["H"])
    assert (book.kind, book.subject) == ("BOM", "Engine Harness")
    assert [t.name for t in book.tables] == ["Components", "Wire List"]
    comp = _table(book, "Components")
    headings = [r.values[0] for r in comp.rows if r.kind == HEADING]
    assert headings[:2] == ["Connectors", "Wires"]
    wire = next(r for r in comp.lines() if r.values[0] == "FLRY-1.0-RD")
    assert wire.values[4] == 1300 and wire.values[5] == "mm", "wire totals per type, for ordering"
    assert any(r.kind == PIECE and r.values[1].startswith("W001") for r in comp.rows)
    assert not any(r.kind == PIECE for r in build.bom_workbook(win.ids["H"], pieces=False).tables[0].rows)
    wl = _table(book, "Wire List")
    assert [r.values[0] for r in wl.rows] == ["W001", "W002", "W003"], "each wire, for cutting"


def test_manufacturing_workbook(win, typed):
    book = build.manufacturing_workbook(win.ids["H"])
    assert [t.name for t in book.tables] == ["Wire List", "Connector Pin Table", "Unconnected Pins",
                                             "HV Assembly", "Unassigned", "Connections", "Design Rules",
                                             "Segments"]
    assert _table(book, "HV Assembly").empty_text == "No HV connectors in this harness."
    for name in ("Connector Pin Table", "Unconnected Pins"):     # library entries are components (D1)
        assert _table(book, name).columns[:2] == ["Connector", "Component"]
    pins = {(r.connector, r.cavity): r for r in mq.pin_table(win.ids["H"])}
    x2 = pins[("X2", "1")]
    assert (x2.wire, x2.terminal, x2.seal, x2.to) == ("W001", "TERM-E", "SEAL-E", "X1:1")
    x3 = pins[("X3", "1")]
    assert x3.wire == "W002" and "seal: wire diameter missing" in x3.note and x3.warn
    assert pins[("X2", "2")].note == "empty — cavity plug PLUG-E"
    unconnected = {(r.values[0], r.values[2]) for r in _table(book, "Unconnected Pins").rows}
    assert unconnected == {("X2", "2"), ("X3", "2")}
    issues = [(r.values[0], r.values[1]) for r in _table(book, "Unassigned").rows]
    assert ("Wire end without a terminal", "X1:1") in issues
    assert ("Seal cannot be chosen", "X3:1") in issues
    nets = {r.values[0]: r for r in _table(book, "Connections").rows}
    assert any(r.values[1] == "X1:1, X2:1" for r in nets.values())
    assert _table(book, "Segments").empty_text


def test_manufacturing_segments_and_connectors_not_drawn(win, typed):
    book = build.manufacturing_workbook(win.ids["H"])
    segs = {r.values[0]: r.values for r in _table(book, "Segments").rows}
    assert segs["S1"][4] == 2 and segs["S1"][5] == "W001, W002"
    issues = [r.values[0] for r in _table(book, "Unassigned").rows]
    assert "Not on the harness sheet" not in issues, "X1–X3 are drawn"
    x4 = _place(iq.get_instance(win.ids["X2"]).component_id, "X4", win.ids["logical"], 300.0, 40.0)
    inst = iq.get_instance(x4)
    inst.harness_id = win.ids["H"]
    iq.update_instance(inst)
    issues = [(r.values[0], r.values[1]) for r in _table(build.manufacturing_workbook(win.ids["H"]),
                                                         "Unassigned").rows]
    assert ("Not on the harness sheet", "X4") in issues
    rules = _table(book, "Design Rules")
    assert all(r.values[2] in ("Engine Harness", "Logic") for r in rules.rows)


def test_design_rules_are_only_the_harness_ones(win, typed):
    from app.models.net import DrcViolation
    from app.database import net_queries as nq
    real = nq.run_basic_drc

    def fake(sheet_id):                      # on the logical sheet: only what names the harness counts
        extra = [DrcViolation("TEST", "warning", "Net Elsewhere: not ours.", sheet_id),
                 DrcViolation("TEST", "warning", "X2 is ours.", sheet_id)]
        return real(sheet_id) + (extra if sheet_id == win.ids["logical"] else [])
    import app.database.net_queries
    original = app.database.net_queries.run_basic_drc
    app.database.net_queries.run_basic_drc = fake
    try:
        messages = [f.message for f in mq.design_rules(win.ids["H"])]
    finally:
        app.database.net_queries.run_basic_drc = original
    assert "X2 is ours." in messages and "Net Elsewhere: not ours." not in messages


def test_infrastructure_workbook(win):
    from app.models.instance import VehicleSection
    bay = iq.create_vehicle_section(VehicleSection(name="Engine Bay"))
    iq.create_vehicle_section(VehicleSection(name="Rear"))                 # empty: no worksheet
    ecu = _comp("ECU-X", "device", "ECU-5")
    a1 = _place(ecu, "A1", win.ids["logical"], 300.0, 200.0)
    inst = iq.get_instance(a1)
    inst.vehicle_section_id = bay
    iq.update_instance(inst)
    book = build.infrastructure_workbook()
    assert [t.name for t in book.tables] == ["All Devices", "Engine Bay"]
    line = _table(book, "Engine Bay").lines()[0]
    assert line.values[0] == "ECU-5" and line.values[4] == 1


# ── Writers ───────────────────────────────────────────────────────────────────

def _header(**kw):
    from app.exports.tables import Header
    return Header(project="Proj", date="2026-10-11", **kw)


def _png() -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QColor, QImage
    image = QImage(60, 20, QImage.Format.Format_ARGB32)
    image.fill(QColor("#2F6FD0"))
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")  # type: ignore[call-overload]
    return bytes(data.data())


def test_excel(win, typed, tmp_path):
    import openpyxl
    path = writers.write_xlsx(build.bom_workbook(win.ids["H"]), tmp_path / "b.xlsx",
                              _header(company="ACME", logo_png=_png()))
    wb = openpyxl.load_workbook(path)
    assert wb.sheetnames == ["Components", "Wire List"]
    ws = wb["Components"]
    assert (ws["A1"].value, ws["A2"].value) == ("ACME", "Harness BOM — Engine Harness")
    assert "Proj" in ws["A3"].value and ws["A5"].value == "Part number"
    assert ws.freeze_panes == "A6"
    pieces = [r for r in range(6, ws.max_row + 1) if ws.row_dimensions[r].outlineLevel == 1]
    assert pieces and ws.cell(pieces[0], 2).alignment.indent == 2, "pieces grouped and indented"
    amber = [r for r in range(6, ws.max_row + 1) if ws.cell(r, 1).font.color is not None
             and str(ws.cell(r, 1).font.color.rgb).endswith(writers.AMBER)]
    assert amber, "a line with a note is amber"
    assert len(ws._images) == 1, "the logo"
    qty = next(ws.cell(r, 5).value for r in range(6, ws.max_row + 1) if ws.cell(r, 1).value == "FLRY-1.0-RD")
    assert qty == 1300, "numbers stay numbers"


def test_csv_european(win, typed, tmp_path):
    from app.database import report_queries as rq
    db.set_project_setting("bom_length_unit", "m")
    table = build.components_table(rq.harness_bom(win.ids["H"]))
    path = writers.write_csv(table, tmp_path / "c.csv")
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "UTF-8 marked for Excel"
    lines = raw.decode("utf-8-sig").splitlines()
    assert lines[0] == "Category;Part number;Name;Internal P/N;Description;Qty;Unit;Note"
    wire = next(ln for ln in lines if "FLRY-1.0-RD" in ln)
    assert wire.startswith("Wires;FLRY-1.0-RD;") and ";1,3;m;" in wire, "decimal comma"
    assert not any("W001" in ln for ln in lines), "totals only"
    with_pieces = writers.write_csv(table, tmp_path / "p.csv", pieces=True).read_text("utf-8-sig").splitlines()
    assert with_pieces[0].startswith("Category;Level;") and any(";piece;" in ln and "W001" in ln
                                                                for ln in with_pieces)


def test_pdf(win, typed, tmp_path):
    from PySide6.QtPdf import QPdfDocument
    path = writers.write_pdf(build.manufacturing_workbook(win.ids["H"]), tmp_path / "m.pdf",
                             _header(company="ACME Harness", logo_png=_png()))
    assert path.read_bytes().startswith(b"%PDF")
    doc = QPdfDocument()
    doc.load(str(path))
    assert doc.pageCount() == 8, "a section per worksheet"
    first = doc.getAllText(0).text()
    assert "ACME Harness" in first and "Wire List — Engine Harness" in first and "page 1 of 8" in first


# ── Files, the dialog ─────────────────────────────────────────────────────────

def test_file_names_and_separate_files_per_harness(win, typed, tmp_path):
    second = iq.get_all_harnesses()
    ids = [hh.id for hh in second]                 # Engine Harness and Body Harness
    choice = run.Choice(ids, {run.BOM, run.MANUFACTURING})
    date = run.header().date
    planned = run.planned_files(choice, run.XLSX, tmp_path)
    written = run.export(choice, run.XLSX, tmp_path)
    assert sorted(written) == sorted(planned) and len(written) == 4
    assert tmp_path / f"Harness – Engine Harness – BOM – {date}.xlsx" in written
    csvs = run.export(run.Choice([win.ids["H"]], {run.BOM}), run.CSV, tmp_path / "csv")
    assert sorted(p.name for p in csvs) == sorted(
        [f"Harness – Engine Harness – BOM – Components – {date}.csv",
         f"Harness – Engine Harness – BOM – Wire List – {date}.csv"])
    assert run.safe('A/B: "C"') == 'A-B- -C-'
    assert run.default_folder().name == "Exports"


def test_export_dialog(win, typed, tmp_path, monkeypatch):
    from app.windows.dialogs.export_dialog import ExportDialog
    from PySide6.QtWidgets import QCheckBox
    dlg = ExportDialog(win, win.ids["H"])
    # A real check box per harness and Infrastructure (reported: only the first row showed one on macOS).
    boxes = [box for box, _what in dlg._targets]
    assert all(isinstance(b, QCheckBox) for b in boxes) and len(boxes) == 3   # 2 harnesses + Infrastructure
    assert [b.isChecked() for b in boxes] == [False, True, False]            # Body, Engine, Infrastructure
    dlg._check_harnesses(True)
    assert len(dlg.choice().harnesses) == 2
    dlg._check_harnesses(False)
    boxes[1].setChecked(True)
    choice = dlg.choice()
    assert choice.harnesses == [win.ids["H"]] and choice.workbooks == {run.BOM, run.MANUFACTURING}
    assert "2 files" in dlg._summary.text()
    dlg.set_format(run.CSV)
    assert not dlg._pieces.isChecked(), "CSV: totals only by default"
    assert "9 files" in dlg._summary.text(), "one per worksheet"
    dlg.set_format(run.XLSX)
    assert dlg._pieces.isChecked()
    dlg._folder.setText(str(tmp_path))
    done = []
    monkeypatch.setattr(dlg, "_show_done", lambda files, folder: done.append(files))
    dlg._export()
    assert len(done[0]) == 2 and all(p.exists() for p in done[0])
    again = ExportDialog(win, win.ids["H"])
    again._folder.setText(str(tmp_path))
    asked = []
    monkeypatch.setattr(again, "_ask_replace", lambda existing: asked.append(existing) or False)
    again._export()
    assert len(asked[0]) == 2 and again.written == [], "cancelled: nothing written"


def test_navigator_export_button_ticks_the_harness(win, typed, monkeypatch):
    from app.windows.project_navigator import ProjectNavigatorWindow
    opened = []
    monkeypatch.setattr(win, "open_export_dialog", lambda hid, infra, parent=None: opened.append((hid, infra)))
    nav = ProjectNavigatorWindow(win)
    nav._tabs.setCurrentWidget(nav._bom)
    combo = nav._bom._combo
    combo.setCurrentIndex(combo.findText("Harness — Engine Harness"))
    nav._bom._request_export()
    combo.setCurrentIndex(combo.findText("Infrastructure — all devices"))
    nav._bom._request_export()
    assert opened == [(win.ids["H"], False), (None, True)]
    nav.close()
    assert win._export_act.isEnabled() and win._export_act.shortcut().toString()


# ── Company name and logo; the design rule ────────────────────────────────────

def test_company_name_and_logo_per_project(win, tmp_path):
    from app.windows.dialogs.project_settings_dialog import ProjectSettingsDialog
    svg = tmp_path / "logo.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="50">'
                   '<rect width="200" height="50" fill="#2F6FD0"/></svg>')
    dlg = ProjectSettingsDialog(win)
    dlg._company.setText("Dendrite Engineering")
    assert dlg.set_logo_file(svg)
    dlg._accept()
    head = run.header()
    assert head.company == "Dendrite Engineering" and head.logo_png and head.logo_png.startswith(b"\x89PNG")
    dlg = ProjectSettingsDialog(win)
    dlg._clear_logo()
    dlg._accept()
    assert run.header().logo_png is None


def test_not_in_harness_design_rule(win):
    from app.database import net_queries as nq
    rules = [v for v in nq.run_basic_drc(win.ids["logical"]) if v.rule == "NOT_IN_HARNESS"]
    assert rules and "1 connector / splice (X9)" in rules[0].message, "X9 is in no harness"
    inst = iq.get_instance(win.ids["X9"])
    inst.harness_id = win.ids["H"]
    iq.update_instance(inst)
    assert not [v for v in nq.run_basic_drc(win.ids["logical"]) if v.rule == "NOT_IN_HARNESS"]


# ── The project's name (window title, exports) ────────────────────────────────

def test_project_name_in_project_settings(win, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from app.models.project import project
    from app.windows.dialogs import project_settings_dialog as psd
    monkeypatch.setattr(psd.ProjectSettingsDialog, "exec",
                        lambda self: (self._name.setText("Phase 7 Demo"), self._accept(), self.result())[-1])
    win._project_settings()
    assert project.name == "Phase 7 Demo"
    assert win.windowTitle().startswith("Phase 7 Demo")
    assert run.header().project == "Phase 7 Demo", "the exports follow"
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    dlg = psd.ProjectSettingsDialog(win)
    dlg._name.setText("  ")
    dlg._accept()
    assert warned and project.name == "Phase 7 Demo", "an empty name is refused"


def test_demo_projects_are_named_after_their_file():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from build_demo_project import demo_name
    assert demo_name(Path("Phase7bDemo.dhelms")) == "Phase 7b Demo"
    assert demo_name(Path("Phase7cDemo.dhelms")) == "Phase 7c Demo"
