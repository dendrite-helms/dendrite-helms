# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11d part 1 (design log §164): company frames — a title block drawn in
the editor with the title block's fields, borders per paper size with their
own zones, the project's choice as a third layout, the default for new
projects, the editor's frame mode, the Company Frames dialog and schema 35.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import company_frames as cf
from app.database import title_block as tb
from app.database.connection import db
from app.models import symbol as sm
from app.models.project import project

from test_device_parts import lib, qapp  # noqa: F401  (fixtures)


def test_the_standard_drawings_to_start_from():
    block = cf.standard_block()
    assert sm.bounds({"shapes": block["shapes"]}) == (0.0, 0.0, 180.0, 64.0), "180 × 40 mm and a 24 mm table"
    fields = sm.fields_in(block)
    assert {"PROJECT", "TITLE", "REVISION", "SHEET", "SHEET_OF", "REV1", "REV3_CHANGE", "DRAWN_BY"} <= fields
    assert cf.unknown_fields(block) == [] and any(s.get("logo") for s in block["shapes"])
    border = cf.standard_border(420, 297)
    assert sm.bounds({"shapes": [s for s in border["shapes"] if s["t"] != "text"]}) == (5.0, 5.0, 415.0, 292.0)
    assert cf.standard_zones(420, 297) == (8, 6, (10.0, 10.0, 410.0, 287.0))
    assert cf.known_field("rev8_by") and not cf.known_field("REV9") and not cf.known_field("DRAWING_NO")


def test_a_company_frame_in_the_project(lib):
    sheet = lib["sheet"]                                    # A3, 420 × 297
    assert cf.chosen() is None and tb.layout() == tb.STANDARD
    frame = cf.create("ACME")
    with pytest.raises(cf.FrameRefused, match="already"):
        cf.create("acme")
    cf.use(frame.id)
    assert cf.chosen().id == frame.id and tb.layout() == tb.COMPANY and tb.layout_choice() == f"company:{frame.id}"
    assert tb.layout_choices()[f"company:{frame.id}"] == "Company frame: ACME"
    # The title block: bottom right of Dendrite's drawing area, as large as it was drawn.
    assert cf.block_rect(420, 297) == (230.0, 223.0, 410.0, 287.0)
    assert tb.block_rect(420, 297, tb.COMPANY) == (230.0, 223.0, 410.0, 287.0)
    assert tb.sheet_cells(sheet) == ([], tb.COMPANY)
    values = cf.field_values(sheet)
    assert values["PROJECT"] == "Parts" and values["SHEET_SIZE"] == "A3" and values["STATUS"] == "Draft"
    assert values["SHEET_OF"] == "1 of 1" and values["SHEET_COUNT"] == "1" and values["REV1"] == ""
    # A smaller title block of its own.
    cf.save_block(frame.id, {"shapes": [{"t": "rect", "p": [50, 50, 120, 30]},
                                        {"t": "text", "p": [52, 60], "s": "{PROJECT} / {DRAWING_NO}", "mw": 40}]})
    frame = cf.get(frame.id)
    assert cf.block_size(frame) == (120.0, 30.0) and frame.block["shapes"][0]["p"][:2] == [0.0, 0.0]
    assert cf.unknown_fields(frame.block) == ["DRAWING_NO"] and frame.block["shapes"][1]["mw"] == 40.0
    assert cf.block_rect(420, 297) == (290.0, 257.0, 410.0, 287.0)
    # A border for A3 with the company's own zones: port references follow them.
    assert cf.frame_of(420, 297).columns == 8
    with pytest.raises(cf.FrameRefused, match="smaller than the title block"):
        cf.set_border(frame.id, 420, 297, cf.standard_border(420, 297), 12, 8, (20, 10, 100, 30))
    cf.set_border(frame.id, 420, 297, cf.standard_border(420, 297), 12, 8, (20, 10, 410, 287))
    f = cf.frame_of(420, 297)
    assert (f.columns, f.rows, f.inner) == (12, 8, (20.0, 10.0, 410.0, 287.0))
    assert f.zone_of(25, 15) == "A1" and f.zone_of(405, 280) == "H12"
    assert cf.frame_of(297, 210).columns == 6, "another size keeps Dendrite's border"
    cf.remove_border(frame.id, 420, 297)
    assert cf.frame_of(420, 297).columns == 8
    # The built-in layouts again; deleting the frame in use goes back to the standard block.
    tb.set_layout(tb.STRIP)
    assert cf.chosen() is None and tb.layout() == tb.STRIP
    tb.set_layout(f"company:{frame.id}")
    assert tb.layout() == tb.COMPANY
    cf.delete(frame.id)
    assert cf.chosen() is None and tb.layout() == tb.STANDARD and cf.all_frames() == []


def test_the_sheet_draws_the_company_frame(lib):
    win = lib["win"]
    frame = cf.create("ACME")
    cf.set_border(frame.id, 420, 297, cf.standard_border(420, 297), 12, 8, (20, 10, 410, 287))
    cf.use(frame.id)
    db.execute("UPDATE sheets SET show_title_block = 1 WHERE id = ?", (lib["sheet"],))
    win._open_sheet(lib["sheet"])
    scene = win._scene
    assert scene.title_block_layout == tb.COMPANY and scene.company_frame["values"]["PROJECT"] == "Parts"
    assert scene.company_frame["border"] is not None and scene.frame.columns == 12
    rect = scene.title_block_rect()
    assert (rect.left(), rect.top(), rect.right(), rect.bottom()) == (230.0, 223.0, 410.0, 287.0)
    from PySide6.QtGui import QImage, QPainter
    img = QImage(420, 297, QImage.Format.Format_ARGB32)
    img.fill(0xFFFFFFFF)
    p = QPainter(img)
    scene.render(p, source=scene.page_rect)          # the page onto 420 × 297 px: 1 px per mm
    p.end()
    assert img.pixelColor(231, 250).lightness() < 200 or img.pixelColor(230, 250).lightness() < 200, \
        "the title block's left edge is drawn"
    # Title block switched off on the sheet: no block, the border stays.
    tb.set_shown(lib["sheet"], title_block=False)
    win._refresh_title_blocks()
    assert scene.company_frame["block"] is None and scene.title_block_rect() is None
    assert scene.company_frame["border"] is not None


def test_a_text_fits_its_width(qapp):
    from app.canvas.symbol_drawing import fitted
    assert fitted("Short", 2.8, 60) == ("Short", 1.0)
    text, squeeze = fitted("Power Distribution Front Left", 2.8, 30)
    assert text == "Power Distribution Front Left" and 0.6 <= squeeze < 1.0
    text, squeeze = fitted("Power Distribution Front Left Including Auxiliary Heater", 2.8, 30)
    assert text.endswith("…") and text.startswith("Power Distribution") and squeeze == 0.6
    assert fitted("Anything", 2.8, 0) == ("Anything", 1.0), "no width given: no limit"


def test_the_default_frame_for_new_projects(lib, tmp_path):
    frame = cf.create("ACME")
    cf.set_border(frame.id, 420, 297, cf.standard_border(420, 297), 12, 8, (20, 10, 410, 287))
    cf.set_default(frame.id)
    try:
        assert cf.default_name() == "ACME"
        project.close_project(save=False)
        project.new_project(tmp_path / "next.dhelms", "Next")
        used = cf.chosen()
        assert used is not None and used.name == "ACME" and list(used.borders) == ["420x297"]
        assert tb.layout() == tb.COMPANY
        entry = cf.to_portable(used)
        again = cf.from_portable(json.loads(json.dumps(entry)))
        assert again.name == "ACME 2" and again.borders["420x297"].columns == 12
    finally:
        cf.set_default(None)
    assert cf.default_name() == ""


def test_the_editors_frame_mode_and_the_dialog(lib, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from app.windows import symbol_editor as se
    from app.windows.dialogs.company_frames_dialog import CompanyFramesDialog, ZonesDialog
    ed = se.SymbolEditor(cf.standard_block(), "ACME — Title Block", frame=True)
    assert ed._buttons[se.PIN].isHidden() and ed._buttons[se.SPOT].isHidden() and not ed._buttons[se.FIELD].isHidden()
    assert ed._fields() == cf.FIELDS and ed.checklist.count() > 15
    ed.scene.add_elem({"t": "text", "p": [5, 5], "s": "{DRAWING_NO}", "h": 2.5, "a": "left"})
    ed._snapshot()
    assert "not a field Dendrite fills" in ed.checklist.item(0).text()
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or QMessageBox.StandardButton.No)
    ed._save()
    assert asked and "{DRAWING_NO}" in asked[0] and ed.result() != se.SymbolEditor.DialogCode.Accepted
    ed.undo()
    ed._save()
    assert ed.result() == se.SymbolEditor.DialogCode.Accepted

    dlg = CompanyFramesDialog()
    assert dlg.frames.count() == 0 and not dlg._buttons["use"].isEnabled()
    frame = cf.create("ACME")
    dlg.reload(frame.id)
    assert dlg.frames.count() == 1 and "180 × 64 mm" in dlg.block_note.text()
    dlg._use()
    assert cf.chosen().id == frame.id and dlg.frames.item(0).text().startswith("✓")
    assert dlg._buttons["use"].text().startswith("Stop Using")
    cf.set_border(frame.id, 420, 297, cf.standard_border(420, 297), 12, 8, (20, 10, 410, 287))
    dlg.reload(frame.id)
    assert dlg.borders.count() == 1 and "12 × 8 zones" in dlg.borders.item(0).text()
    zones = ZonesDialog("A3", 420, 297, 12, 8, (20, 10, 410, 287))
    assert zones.area() == (20.0, 10.0, 410.0, 287.0)
    path = tmp_path / "acme.dhframe"
    path.write_text(json.dumps(cf.to_portable(cf.get(frame.id))))
    dlg.import_file(str(path))
    assert [f.name for f in cf.all_frames()] == ["ACME", "ACME 2"]


def test_the_layout_choosers_offer_company_frames(lib):
    from app.windows.dialogs.title_block_dialog import TitleBlockDialog
    frame = cf.create("ACME")
    dlg = TitleBlockDialog(lib["sheet"])
    keys = [dlg._layout.itemData(i) for i in range(dlg._layout.count())]
    assert keys == ["standard", "strip", f"company:{frame.id}"]


def test_a_version_34_file_gets_company_frames(tmp_path, qapp):
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE company_frames")
    conn.execute("PRAGMA user_version = 34")
    conn.execute("UPDATE project_info SET schema_version = 34")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert cf.all_frames() == [] and cf.create("ACME").id > 0
    finally:
        project.close_project(save=False)


# ── Custom fields, and borders for any page size (§164, after the first hand questions) ──

def test_custom_fields(lib):
    sheet = lib["sheet"]
    other = project.create_sheet("Other", "logical", "A3", 420, 297)
    assert cf.custom_fields() == [] and not cf.known_field("DRAWING_NO")
    cf.set_custom_fields([cf.CustomField("drawing no", "Drawing no.", True), cf.CustomField("DEPARTMENT", "", False)])
    fields = cf.custom_fields()
    assert [(f.key, f.label, f.per_sheet) for f in fields] == [("DRAWING_NO", "Drawing no.", True),
                                                               ("DEPARTMENT", "DEPARTMENT", False)]
    assert cf.known_field("drawing_no") and cf.all_fields()["DRAWING_NO"] == "Drawing no.  (per sheet)"
    for bad, word in (("PROJECT", "Dendrite's own"), ("REV2_DATE", "Dendrite's own"), ("9X", "capital letters")):
        with pytest.raises(cf.FrameRefused, match=word):
            cf.set_custom_fields([cf.CustomField(bad, "", False)])
    with pytest.raises(cf.FrameRefused, match="twice"):
        cf.set_custom_fields([cf.CustomField("A1", "", False), cf.CustomField("a1", "", True)])
    assert cf.set_custom_values({"DRAWING_NO": "DV-014-03", "DEPARTMENT": "E/E"}, sheet) is True
    assert cf.set_custom_values({"DRAWING_NO": "DV-014-03"}, sheet) is False
    cf.set_custom_values({"DRAWING_NO": "DV-014-04"}, other)
    assert cf.field_values(sheet)["DRAWING_NO"] == "DV-014-03" and cf.field_values(other)["DRAWING_NO"] == "DV-014-04"
    assert cf.field_values(other)["DEPARTMENT"] == "E/E", "one value for the project"
    assert cf.unknown_fields({"shapes": [{"t": "text", "p": [0, 0], "s": "{DRAWING_NO} {NOPE}"}]}) == ["NOPE"]
    # The Title Block dialog shows and stores them; the frame editor's Field list has them.
    from app.windows.dialogs.title_block_dialog import CustomFieldsDialog, TitleBlockDialog
    dlg = TitleBlockDialog(sheet)
    assert list(dlg._custom_edits) == ["DRAWING_NO", "DEPARTMENT"] and dlg._custom_edits["DRAWING_NO"].text() == "DV-014-03"
    dlg._custom_edits["DEPARTMENT"].setText("Body")
    dlg._accept()
    assert dlg.changed and cf.custom_values(other)["DEPARTMENT"] == "Body"
    define = CustomFieldsDialog()
    assert define.table.rowCount() == 2
    define.add_row("CHECK_NO", "Check no.", True)
    define._accept()
    assert [f.key for f in cf.custom_fields()] == ["DRAWING_NO", "DEPARTMENT", "CHECK_NO"]
    from app.windows import symbol_editor as se
    assert "CHECK_NO" in se.SymbolEditor(cf.standard_block(), "T", frame=True)._fields()


def test_a_border_for_any_page_size(lib):
    project.create_sheet("Long", "harness", "Custom", 7000, 1500)
    project.create_sheet("Old", "logical", "A3", 297, 420)
    sizes = cf.border_sizes()
    assert (420.0, 297.0) in sizes and (297.0, 420.0) in sizes and (7000.0, 1500.0) in sizes
    assert cf.size_label(297, 420) == "A3 portrait (297 × 420 mm)" and cf.size_label(7000, 1500) == "7000 × 1500 mm"
    frame = cf.create("ACME")
    cf.use(frame.id)
    columns, rows, area = cf.standard_zones(7000, 1500)
    cf.set_border(frame.id, 7000, 1500, cf.standard_border(7000, 1500, columns=70), 70, rows, area)
    cf.set_border(frame.id, 297, 420, cf.standard_border(297, 420), 4, 6, cf.standard_zones(297, 420)[2])
    assert cf.frame_of(7000, 1500).columns == 70 and cf.frame_of(297, 420).columns == 4
    assert cf.frame_of(420, 297).columns == 8, "A3 landscape has no border of its own here"
    assert cf.frame_of(5000, 1000).columns == 100, "another harness length keeps Dendrite's border"
    from app.windows.dialogs.company_frames_dialog import CompanyFramesDialog
    dlg = CompanyFramesDialog()
    texts = [dlg.borders.item(i).text() for i in range(dlg.borders.count())]
    assert texts == ["A3 portrait (297 × 420 mm) — 4 × 6 zones", "7000 × 1500 mm — 70 × 30 zones"]


def test_a_version_35_file_gets_the_sheets_custom_fields(tmp_path, qapp):
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE sheets DROP COLUMN custom_fields_json")
    conn.execute("PRAGMA user_version = 35")
    conn.execute("UPDATE project_info SET schema_version = 35")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        cf.set_custom_fields([cf.CustomField("DRAWING_NO", "", True)])
        cf.set_custom_values({"DRAWING_NO": "1"}, sheet)
        assert cf.custom_values(sheet) == {"DRAWING_NO": "1"}
    finally:
        project.close_project(save=False)
