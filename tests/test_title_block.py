# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Phase 11a (design log §156, §159): the standard title block — its fields
from the project and the sheet, shown on new sheets and off on sheets from
before; the dialog; nothing placed on it; new sheets landscape, Make
Landscape on an empty sheet; Claude Code fills the fields.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.database import net_queries as nq
from app.database import title_block as tb
from app.database.connection import db
from app.database.undo import undo
from app.models.project import project
from app.utils.settings import set_user_name
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)


def test_the_block_sits_bottom_right_and_its_boxes_fill_it():
    left, top, right, bottom = tb.block_rect(420, 297)
    assert (right - left, bottom - top) == (tb.WIDTH_MM, tb.HEIGHT_MM) == (180.0, 40.0)
    assert (right, bottom) == (410.0, 287.0), "in the corner of the drawing area"
    assert tb.block_rect(10000, 1000)[2] - tb.block_rect(10000, 1000)[0] == 180.0, "the same on a harness table"
    cells = tb.cells({"title": "Power", "sheet_of": "3 of 19"})
    assert abs(sum(c.w * c.h for c in cells) - tb.WIDTH_MM * tb.HEIGHT_MM) < 1e-6, "no gaps, no overlaps"
    assert all(0 <= c.x and c.x + c.w <= tb.WIDTH_MM and 0 <= c.y and c.y + c.h <= tb.HEIGHT_MM for c in cells)
    by_key = {c.key: c for c in cells}
    assert by_key["title"].value == "Power" and by_key["sheet"].caption == "Sheet  (3 of 19)"
    assert by_key["_drawn"].value == "Drawn" and by_key["logo"].style == "logo"


def test_a_new_sheet_shows_it_filled_from_the_project_and_the_sheet(lib):
    set_user_name("A. Tester")
    try:
        new = project.create_sheet("Lighting", "logical", "A3", 420, 297)
    finally:
        set_user_name("")
    assert tb.shown(new) == (True, True)
    tb.set_project_fields(company="ACME", project_number="P-14", customer="Contoso", vehicle_type="Van",
                          standard="LV 112")
    v = tb.values(new)
    assert (v["company"], v["project"], v["project_number"], v["standard"]) == ("ACME", "Parts", "P-14", "LV 112")
    assert v["title"] == "Lighting", "no title typed: the sheet's name"
    assert v["drawn_by"] == "A. Tester" and len(v["drawn_date"]) == 10, "this computer's user, the day it was made"
    assert v["scale"] == "NTS" and v["revision"] == "–" and v["sheet_of"] == "2 of 2"   # a draft (§160)
    assert tb.set_sheet_fields(new, title="Lamps", checked_by="  M.  P. ") == ["title", "checked_by"]
    assert tb.values(new)["title"] == "Lamps" and tb.sheet_fields(new)["checked_by"] == "M. P."
    assert tb.set_sheet_fields(new, title="Lamps") == [], "nothing changed"
    with pytest.raises(ValueError, match="at most 80 characters"):
        tb.set_sheet_fields(new, title="x" * 81)
    hs = project.create_sheet("Body", "harness", "Harness Table", 2000, 800, harness_id=lib["har"], true_scale=True)
    assert tb.values(hs)["scale"] == "1:1"
    # The window draws it, and the strip's sheet label gives way to it.
    win = lib["win"]
    win._open_sheet(new)
    scene = win._scene
    assert scene.title_block is not None and scene.title_block_rect().width() == 180.0
    assert scene.title_block_rect().height() == 40.0 + 24.0, "the empty revision table is there from the start"
    assert {c.key: c.value for c in scene.title_block}["company"] == "ACME"


def test_sheets_from_before_have_none_until_switched_on(tmp_path, qapp):
    """A version 29 file: the upgrade adds the columns, the title block stays off."""
    from app.database.migrations import SCHEMA_VERSION
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    for column in ("show_title_block", "show_frame", "drawn_date", "checked_date", "approved_date"):
        conn.execute(f"ALTER TABLE sheets DROP COLUMN {column}")
    conn.execute("PRAGMA user_version = 29")
    conn.execute("UPDATE project_info SET schema_version = 29")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION >= 30
        assert tb.shown(sheet) == (False, True), "off on a sheet from before, the frame as it was"
        assert tb.under_block(sheet) == []
        tb.set_shown(sheet, title_block=True)
        assert tb.shown(sheet) == (True, True)
    finally:
        project.close_project(save=False)


def test_the_dialog_edits_the_sheet_and_the_project(lib, monkeypatch):
    from app.windows.dialogs.title_block_dialog import TitleBlockDialog
    win = lib["win"]
    opened = []
    monkeypatch.setattr(TitleBlockDialog, "exec", lambda self: opened.append(self.sheet_id) or 0)
    dlg = TitleBlockDialog(lib["sheet"], win)
    dlg._edits["title"].setText("Pump wiring")
    dlg._edits["approved_by"].setText("K. Ivanova")
    dlg._edits["approved_date"].setText("2026-11-20")
    dlg._project_edits["customer"].setText("Contoso")
    dlg._show_frame.setChecked(False)
    dlg._accept()
    assert dlg.changed
    v = tb.values(lib["sheet"])
    assert (v["title"], v["approved_by"], v["approved_date"], v["customer"]) == \
        ("Pump wiring", "K. Ivanova", "2026-11-20", "Contoso")
    assert tb.shown(lib["sheet"]) == (True, False)
    win._refresh_title_blocks()
    assert win._scene.show_frame is False and win._scene.title_block is not None
    same = TitleBlockDialog(lib["sheet"], win)
    same._accept()
    assert not same.changed
    # Double-click the title block asks for the dialog; on an item there it does not.
    asked = []
    win._scene.title_block_requested.connect(lambda: asked.append(1))
    block = win._scene.title_block_rect()

    class _Click:
        def __init__(self, pos):
            self._pos = pos
        def button(self):
            from PySide6.QtCore import Qt
            return Qt.MouseButton.LeftButton
        def scenePos(self):
            return self._pos
        def accept(self):
            pass
    win._scene.mouseDoubleClickEvent(_Click(block.center()))
    assert asked == [1] and opened == [lib["sheet"]], "the window opens the dialog for this sheet"


def test_nothing_is_put_on_the_title_block(drawn):
    lib = drawn
    win = lib["win"]
    from app.windows import sheet_carry
    scene = win._scene
    block = scene.title_block_rect()
    shapes = sheet_carry.CarryShapes(boxes=[(sheet_carry._body(_items(lib)["X6"]), "X6")])
    here = sheet_carry._body(_items(lib)["X6"]).center()
    dx, dy = block.center().x() - here.x(), block.center().y() - here.y()
    assert sheet_carry.collision(scene, shapes, dx, dy) == "X6 would lie on the title block"
    tb.set_shown(lib["sheet"], title_block=False)
    win._refresh_title_blocks()
    assert sheet_carry.collision(scene, shapes, dx, dy) == "", "switched off: free again"
    tb.set_shown(lib["sheet"], title_block=True)
    win._refresh_title_blocks()
    # Claude Code's placing keeps clear of it too.
    for i in range(12):
        win.ai_edit(f"Fill {i}", [{"op": "place_item", "component": "DT04-2P", "sheet": "S"}])
    assert not any(sheet_carry._body(it).intersects(block) for it in _items(lib).values())
    # An item dragged there by hand is not stopped, but the rule check says so.
    _place(lib, lib["plug"], "X90", block.center().x(), block.center().y(), harness=lib["har"])
    found = [d for d in nq.run_basic_drc(lib["sheet"]) if d.rule == "TITLE_BLOCK"]
    assert len(found) == 1 and found[0].message.startswith("X90 lies under the title block")


def test_new_sheets_are_landscape(lib):
    from app.windows.dialogs.new_sheet_dialog import NewSheetDialog
    dlg = NewSheetDialog(lib["win"])
    sizes = [dlg._size_combo.itemData(i) for i in range(dlg._size_combo.count())]
    assert all(s.width_mm >= s.height_mm for s in sizes if s is not None)
    a4 = next(s for s in sizes if s is not None and s.name == "A4")
    assert (a4.width_mm, a4.height_mm) == (297, 210)
    dlg._size_combo.setCurrentIndex(dlg._size_combo.count() - 1)        # Custom…
    dlg._custom_w.setValue(300)
    dlg._custom_h.setValue(800)
    assert dlg._swap_note.text() == "Sheets are landscape: created as 800 × 300 mm."
    assert (dlg.page_size.width_mm, dlg.page_size.height_mm) == (800, 300)
    dlg._custom_h.setValue(200)
    assert dlg._swap_note.text() == ""


def test_make_landscape_only_on_an_empty_sheet(drawn):
    lib = drawn
    win = lib["win"]
    db.execute("UPDATE sheets SET page_width_mm = 297, page_height_mm = 420 WHERE id = ?", (lib["sheet"],))
    db.commit()
    undo.mark()
    assert win._make_landscape(lib["sheet"]) is False
    assert "move them to another sheet first" in win.statusBar().currentMessage()
    empty = project.create_sheet("Old", "logical", "A4", 210, 297)
    win._open_sheet(empty)
    assert win._landscape_act.isEnabled()
    assert win._make_landscape(empty) is True
    sheet = project.get_sheet(empty)
    assert (sheet["page_width_mm"], sheet["page_height_mm"]) == (297, 210)
    assert (win._scene.page_width_mm, win._scene.page_height_mm) == (297, 210)
    assert not win._landscape_act.isEnabled()
    with pytest.raises(ValueError, match="landscape already"):
        tb.make_landscape(empty)
    undo.mark()
    win.undo_steps(1)
    back = project.get_sheet(empty)
    assert (back["page_width_mm"], back["page_height_mm"]) == (210, 297), "undone: portrait again"


def test_claude_code_fills_the_fields(lib):
    from app.ai_access import tools
    from app.ai_access.tools import ToolRefusal
    win = lib["win"]
    out = win.ai_edit("Title blocks", [
        {"op": "set_project_fields", "project_number": "P-2026-014", "customer": "Contoso"},
        {"op": "set_title_block", "sheet": "S", "title": "Pump wiring", "checked_by": "M. Petrov"}])
    assert out["changes"] == ['Project fields: project number "P-2026-014", customer "Contoso"',
                              'Title block of S: title "Pump wiring", checked by "M. Petrov"']
    assert tools.get_project()["title_block_fields"]["project_number"] == "P-2026-014"
    assert {c.key: c.value for c in win._scene.title_block}["title"] == "Pump wiring", "the sheet shows it"
    with pytest.raises(ToolRefusal, match='No sheet "Nowhere"'):
        win.ai_edit("Wrong", [{"op": "set_title_block", "sheet": "Nowhere", "title": "x"}])
    with pytest.raises(ToolRefusal, match="Give at least one field"):
        win.ai_edit("Empty", [{"op": "set_title_block", "sheet": "S"}])
    win.undo_steps(1)
    assert tb.values(lib["sheet"])["title"] == "S" and tb.project_fields()["customer"] == ""


# ── The bottom strip (§161) ─────────────────────────────────────────────────

def test_the_strip_fills_its_band_with_the_logo_in_the_middle():
    from types import SimpleNamespace
    left, top, right, bottom = tb.block_rect(420, 297, tb.STRIP)
    assert (left, top, right, bottom) == (10.0, 267.0, 410.0, 287.0), "the drawing area's full width, 20 mm high"
    rows = [SimpleNamespace(revision=r, date="2026-11-14", description=f"Change {r}", released_by="T")
            for r in "ABCD"]
    for width in (400.0, 277.0, 1189.0):
        cells = tb.cells({"title": "Power", "sheet_of": "3 of 19"}, tb.STRIP, width, rows)
        assert abs(sum(c.w * c.h for c in cells) - width * tb.STRIP_HEIGHT_MM) < 1e-3, "no gaps, no overlaps"
        assert all(c.x >= -1e-6 and c.x + c.w <= width + 1e-6 and c.y + c.h <= 20 + 1e-6 for c in cells)
        logo = next(c for c in cells if c.key == "logo")
        assert abs(logo.x + logo.w / 2 - width / 2) < 1e-6, "the logo in the middle"
        assert all(c.w > 5 for c in cells), "everything has room, A4 too"
    by_key = {c.key: c for c in cells}
    assert [by_key[f"rev_revision_{i}"].value for i in range(3)] == ["B", "C", "D"], "the last three"
    assert by_key["sheet"].caption == "Sheet (3/19)" and by_key["title"].value == "Power"
    # Harness tables: A0's width at the bottom right; an old A4 portrait sheet keeps the standard block.
    left, _t, right, _b = tb.block_rect(10000, 1000, tb.STRIP)
    assert (right - left, right) == (1189.0, 9990.0)
    assert tb.layout_on(210, 297, tb.STRIP) == tb.STANDARD and tb.block_rect(210, 297, tb.STRIP)[2] - \
        tb.block_rect(210, 297, tb.STRIP)[0] == 180.0
    assert tb.layout_on(297, 210, tb.STRIP) == tb.STRIP


def test_a_project_switched_to_the_strip(drawn):
    lib = drawn
    win = lib["win"]
    from app.database import revisions as rv
    from app.windows import sheet_carry
    from app.windows.dialogs.revision_dialogs import RevisionSettingsDialog
    from app.windows.dialogs.title_block_dialog import TitleBlockDialog
    assert tb.layout() == tb.STANDARD
    rv.release(lib["sheet"], "First release")
    dlg = RevisionSettingsDialog(win)
    dlg._layouts[tb.STRIP].setChecked(True)
    dlg._accept()
    assert dlg.changed and tb.layout() == tb.STRIP
    win._refresh_title_blocks()
    scene = win._scene
    assert scene.title_block_layout == tb.STRIP and scene.revision_rows == [], "the strip has its own rows"
    rect = scene.title_block_rect()
    assert (rect.left(), rect.top(), rect.width(), rect.height()) == (10.0, 267.0, 400.0, 20.0)
    assert {c.key: c.value for c in scene.title_block}["rev_revision_0"] == "A"
    assert not rv.status(lib["sheet"]).changed, "the layout is a project field: not counted by default"
    # Nothing goes on it, and what lies under it is reported.
    shapes = sheet_carry.CarryShapes(boxes=[(sheet_carry._body(_items(lib)["X6"]), "X6")])
    body = sheet_carry._body(_items(lib)["X6"])
    dx, dy = 200 - body.center().x(), 285 - body.bottom()          # inside the frame, on the strip
    assert sheet_carry.collision(scene, shapes, dx, dy) == "X6 would lie on the title block"
    _place(lib, lib["plug"], "X91", 30, 277, harness=lib["har"])
    assert tb.under_block(lib["sheet"]) == ["X91"]
    # Back to the standard layout from the Title Block dialog.
    back = TitleBlockDialog(lib["sheet"], win)
    back._layout.setCurrentIndex(back._layout.findData(tb.STANDARD))
    back._accept()
    assert back.changed and tb.layout() == tb.STANDARD
    win._refresh_title_blocks()
    assert win._scene.title_block_layout == tb.STANDARD and [r.revision for r in win._scene.revision_rows] == ["A"]
