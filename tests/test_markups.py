# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§182 — markups: shapes and text drawn on logical and harness sheets.
Storage and its rules; drawing with the Markup tool (Shift: 45° / square);
typing and editing texts; moving, reshaping, restyling, turning, deleting;
undo; View → Markups; clicks through a box's inside; the tool strip's Markup
group and colour button; released sheets; Claude Code reading them; an older
file opening.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF, Qt

from app.canvas.items.markup_item import MarkupItem
from app.canvas.sheet_scene import SceneMode
from app.database import markup_queries as mq
from app.database.connection import db
from app.database.undo import undo
from app.models.project import project

from test_device_parts import _place, lib, qapp  # noqa: F401  (fixtures)


def _items(win) -> list[MarkupItem]:
    return [it for it in win._scene.items() if isinstance(it, MarkupItem)]


def _draw(win, kind: str, a: tuple, b: tuple, shift: bool = False) -> None:
    win._start_markup(kind)
    layer = win._scene.markups
    layer.press(QPointF(*a))
    layer.drag(QPointF(*b), shift)
    layer.release(QPointF(*b), shift)
    undo.mark()


# ── Storage ─────────────────────────────────────────────────────────────────

def test_storage_and_its_rules(lib):
    sheet = lib["sheet"]
    a = mq.add(sheet, "arrow", 10, 10, 50, 30, colour="blue")
    b = mq.add(sheet, "text", 60, 60, text="Check rating: 15 A?", text_mm=5.0, bold=True)
    assert (a.z, b.z) == (1, 2) and a.colour == "blue" and b.bold and b.words == 'Red text "Check rating: 15 A?"'
    for bad, match in (({"colour": "pink"}, "Colours"), ({"line": "huge"}, "Lines"), ({"text_mm": 4}, "Text sizes")):
        with pytest.raises(mq.MarkupError, match=match):
            mq.add(sheet, "rect", 0, 0, 5, 5, **bad)
    with pytest.raises(mq.MarkupError, match="needs some text"):
        mq.add(sheet, "text", 0, 0, text="  ")
    mq.move([a.id], 5, -5)
    assert (mq.get_markup(a.id).x1, mq.get_markup(a.id).y2) == (15, 25)
    mq.to_back([b.id])
    assert [m.id for m in mq.get_markups(sheet)] == [b.id, a.id]
    mq.to_front([b.id])
    assert [m.id for m in mq.get_markups(sheet)] == [a.id, b.id]
    assert mq.shown(sheet)
    mq.set_shown(sheet, False)
    assert not mq.shown(sheet)
    mq.delete([a.id, b.id])
    assert mq.get_markups(sheet) == []


def test_a_version_40_file_opens(tmp_path, qapp):
    import sqlite3

    from app.database.migrations import SCHEMA_VERSION
    assert SCHEMA_VERSION == 41
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE sheet_markups")
    conn.execute("ALTER TABLE sheets DROP COLUMN show_markups")
    conn.execute("PRAGMA user_version = 40")
    conn.execute("UPDATE project_info SET schema_version = 40")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        sheet = project.create_sheet("S", "logical", "A3", 420, 297)
        assert mq.shown(sheet) and mq.get_markups(sheet) == []
        mq.add(sheet, "line", 0, 0, 10, 10)
    finally:
        project.close_project(save=False)


# ── Drawing ─────────────────────────────────────────────────────────────────

def test_drawing_a_shape_is_one_undo_step(lib):
    win = lib["win"]
    _draw(win, "arrow", (20, 20), (60, 40))
    assert win._scene.mode == SceneMode.MARKUP, "the tool stays on for the next one"
    [m] = mq.get_markups(lib["sheet"])
    assert (m.kind, m.x1, m.y1, m.x2, m.y2, m.colour) == ("arrow", 20, 20, 60, 40, "red")
    assert undo._undo[-1].name == "Draw Arrow"
    assert len(_items(win)) == 1
    _draw(win, "rect", (100, 100), (100.4, 100.2))           # a click, not a drag: nothing kept
    assert len(mq.get_markups(lib["sheet"])) == 1
    win.undo_steps()
    assert mq.get_markups(lib["sheet"]) == [] and _items(win) == []
    win.redo_steps()
    assert len(_items(win)) == 1, "the sheet is rebuilt with it"


def test_shift_gives_45_degrees_and_a_true_square(lib):
    win = lib["win"]
    _draw(win, "line", (10, 10), (50, 14), shift=True)
    _draw(win, "line", (10, 50), (40, 79), shift=True)
    _draw(win, "ellipse", (100, 100), (140, 120), shift=True)
    line, diagonal, circle = mq.get_markups(lib["sheet"])
    assert (line.x2, line.y2) == (50, 10), "straight across"
    assert (diagonal.x2, diagonal.y2) == (40, 80), "45°"
    assert (circle.x2 - circle.x1, circle.y2 - circle.y1) == (40, 40), "a true circle"


def test_typing_a_text_and_editing_it(lib):
    win = lib["win"]
    win._start_markup("text")
    layer = win._scene.markups
    layer.press(QPointF(30, 30))
    assert layer.editing
    layer.editor.setPlainText("Check rating:\n15 A?")
    win._scene.mousePressEvent(_press(QPointF(200, 200)))      # a click elsewhere finishes it
    undo.mark()
    assert not layer.editing
    [m] = mq.get_markups(lib["sheet"])
    assert (m.kind, m.text, m.x1, m.y1) == ("text", "Check rating:\n15 A?", 30, 30)
    assert undo._undo[-1].name == "Draw Text"
    item = _items(win)[0]
    w, h = item.boundingRect().width(), item.boundingRect().height()
    assert h > 2 * 3.5 and w > 10, "two lines, 3.5 mm capitals"
    layer.edit_text(item)
    layer.editor.setPlainText("Checked")
    layer.finish_text()
    undo.mark()
    assert mq.get_markup(m.id).text == "Checked" and undo._undo[-1].name == "Edit Text"
    layer.edit_text(item)
    layer.editor.setPlainText("   ")
    layer.finish_text()
    assert mq.get_markups(lib["sheet"]) == [], "emptied: it goes"


def _press(pos: QPointF):
    from PySide6.QtWidgets import QGraphicsSceneMouseEvent
    ev = QGraphicsSceneMouseEvent(QGraphicsSceneMouseEvent.Type.GraphicsSceneMousePress)
    ev.setScenePos(pos)
    ev.setButton(Qt.MouseButton.LeftButton)
    ev.setButtons(Qt.MouseButton.LeftButton)
    return ev


def test_typing_keys_go_to_the_text_not_the_tools(lib):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    win = lib["win"]
    win._start_markup("text")
    layer = win._scene.markups
    layer.press(QPointF(30, 30))
    win._scene.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_W, Qt.KeyboardModifier.NoModifier, "W"))
    assert win._scene.mode == SceneMode.MARKUP, "W did not start the wire tool"
    win._scene.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert not layer.editing


# ── Changing them ───────────────────────────────────────────────────────────

def test_moving_reshaping_and_snapping(lib):
    win = lib["win"]
    _draw(win, "rect", (20, 20), (60, 40))
    item = _items(win)[0]
    item.setPos(QPointF(30.3, 50.2))                          # snapped to the 0.5 mm grid
    assert (item.pos().x(), item.pos().y()) == (30.5, 50.0)
    win._scene.markups.store_moved()
    undo.mark()
    m = mq.get_markup(item.markup_id)
    assert (m.x1, m.y1, m.x2, m.y2) == (30.5, 50, 70.5, 70) and undo._undo[-1].name == "Move Markup"
    item.setSelected(True)
    assert item.grip_at(QPointF(70.5, 70)) == 4, "the bottom-right grip"
    item.reshape(4, QPointF(90, 80))
    win._scene.markups._on_reshaped(item)
    undo.mark()
    m = mq.get_markup(item.markup_id)
    assert (m.x2, m.y2) == (90, 80) and undo._undo[-1].name == "Resize Markup"
    assert win._scene.markups.nudge(1.0, 0)
    assert mq.get_markup(item.markup_id).x1 == 31.5, "arrow keys move it"


def test_only_the_outline_takes_clicks(lib):
    win = lib["win"]
    _draw(win, "rect", (20, 20), (80, 60))
    win._set_scene_mode(SceneMode.SELECT)
    scene = win._scene
    assert not any(isinstance(it, MarkupItem) for it in scene.items(QPointF(50, 40))), "inside: what is under it"
    assert any(isinstance(it, MarkupItem) for it in scene.items(QPointF(20, 40))), "its edge"


def test_restyle_colour_turn_and_delete(lib):
    from app.canvas import markups as mk
    win = lib["win"]
    _draw(win, "arrow", (20, 20), (60, 40))
    win._start_markup("text")
    layer = win._scene.markups
    layer.press(QPointF(100, 100))
    layer.editor.setPlainText("Note")
    layer.finish_text()
    win._set_scene_mode(SceneMode.SELECT)
    arrow, text = sorted(_items(win), key=lambda it: it.markup.kind)
    win._scene.clearSelection()
    arrow.setSelected(True)
    text.setSelected(True)
    layer.restyle([arrow, text], "Change Markup Line", line="thick", dashed=True, text_mm=7.0)
    assert (mq.get_markup(arrow.markup_id).line, mq.get_markup(arrow.markup_id).dashed) == ("thick", True)
    assert mq.get_markup(text.markup_id).text_mm == 7.0 and mq.get_markup(text.markup_id).line == "medium"
    win._set_markup_colour("blue")                           # the colour button / Draw → Markup ▸ Colour
    assert mk.current_colour() == "blue"
    assert {mq.get_markup(i).colour for i in (arrow.markup_id, text.markup_id)} == {"blue"}
    assert win._markup_colour_acts["blue"].isChecked()
    assert layer.turn_selected() == 1 and mq.get_markup(text.markup_id).angle == 90
    assert win._scene.delete_selected()
    assert mq.get_markups(lib["sheet"]) == []
    mk.save_colour("red")


def test_view_switch_hides_them_per_sheet(lib):
    win = lib["win"]
    _draw(win, "ellipse", (20, 20), (60, 40))
    win._markups_act.setChecked(False)
    assert not mq.shown(lib["sheet"]) and not any(it.isVisible() for it in _items(win))
    win._open_sheet(lib["sheet"])                              # rebuilt: still hidden
    assert win._markups_act.isEnabled() and not win._markups_act.isChecked()
    assert _items(win) and not any(it.isVisible() for it in _items(win))
    _draw(win, "line", (100, 100), (140, 100))                 # drawing shows them again
    assert mq.shown(lib["sheet"]) and all(it.isVisible() for it in _items(win))


def test_markups_on_a_harness_sheet(lib):
    win = lib["win"]
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    win._open_sheet(hs)
    assert all(act.isEnabled() for act in win._markup_acts.values())
    _draw(win, "rect", (50, 50), (120, 90))
    win._harness_editor.load()                                 # the harness refreshing leaves them
    assert len(_items(win)) == 1
    win._set_scene_mode(SceneMode.SELECT)
    _items(win)[0].setSelected(True)
    assert win._scene.delete_selected() and mq.get_markups(hs) == []


def test_selected_with_items_and_dragged_together(lib):
    win = lib["win"]
    _place(lib, lib["plug"], "X5", 100, 100)
    win._open_sheet(lib["sheet"])
    _draw(win, "arrow", (60, 60), (95, 95))
    win._set_scene_mode(SceneMode.SELECT)
    scene = win._scene
    from app.canvas.items.placement_item import PlacementItem
    x5 = next(it for it in scene.items() if isinstance(it, PlacementItem))
    arrow = _items(win)[0]
    scene._band_origin = QPointF(40, 40)
    scene._finish_band(QPointF(200, 200))
    assert x5.isSelected() and arrow.isSelected(), "the box takes markups too"
    # Dragging the arrow takes X5 along (and X5 the arrow): one step, both stored.
    from PySide6.QtTest import QTest
    view = win._active_view.canvas
    view.resize(1200, 900)
    view.show()
    start = view.mapFromScene(arrow.mapToScene(QPointF(17.5, 17.5)))     # the middle of its line
    end = view.mapFromScene(arrow.mapToScene(QPointF(17.5, 17.5)) + QPointF(20, 10))
    undo.mark()
    x5_before = QPointF(x5.pos())
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(view.viewport(), end)
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
    undo.mark()
    m = mq.get_markup(arrow.markup_id)
    moved = QPointF(m.x1 - 60, m.y1 - 60)
    assert abs(moved.x()) > 5 and abs(moved.y()) > 2, "the arrow moved and was stored"
    assert abs((x5.pos() - x5_before).x() - moved.x()) < 0.6, "X5 moved with it"


# ── Tool strip ──────────────────────────────────────────────────────────────

def test_the_tool_strip_markup_group(lib):
    win = lib["win"]
    strip = win._tool_strip
    names = [a.text() for a in strip.actions() if not a.isSeparator() and a.isVisible()]
    assert ["Line", "Arrow", "Rectangle", "Circle", "Text", "Markup Colour"] == \
        [n for n in names if n in ("Line", "Arrow", "Rectangle", "Circle", "Text", "Markup Colour")]
    arrow = next(a for a in strip.actions() if a.text() == "Arrow")
    arrow.trigger()
    assert win._scene.mode == SceneMode.MARKUP and win._scene.markups.kind == "arrow" and arrow.isChecked()
    text = next(a for a in strip.actions() if a.text() == "Text")
    text.trigger()
    assert text.isChecked() and not arrow.isChecked(), "another shape: its button pressed"
    win._set_scene_mode(SceneMode.SELECT)
    assert not text.isChecked()
    assert strip._colour_button is not None and strip._colour_button.menu() is win._markup_colour_menu


def test_a_strip_customized_before_gets_the_group_once(lib):
    from app.utils.settings import app_settings
    from app.windows import tool_strip as ts
    qs = app_settings("ToolStrip")
    qs.setValue("items", ["File/Save", ts.SEPARATOR, ts.DRAWING, ts.SEPARATOR, "Edit/Undo"])
    qs.remove("markup_offered")
    qs.remove("crosshair_offered")                # nor the Crosshair button yet (§187): it follows the group
    assert ts.saved_items() == ["File/Save", ts.SEPARATOR, ts.DRAWING, ts.SEPARATOR, ts.MARKUP, ts.SEPARATOR,
                                ts.CROSSHAIR, ts.SEPARATOR, "Edit/Undo"]
    ts.save_items(["File/Save"])
    assert ts.saved_items() == ["File/Save"], "removed again, it stays away"
    qs.remove("items")
    qs.remove("markup_offered")
    qs.remove("crosshair_offered")


# ── Released sheets, Claude Code ────────────────────────────────────────────

def test_a_markup_changes_a_released_sheet(lib):
    from app.database import revisions as rv
    sheet = lib["sheet"]
    rv.release(sheet, "First release")
    m = mq.add(sheet, "arrow", 10, 10, 40, 40)
    old = db.fetchone("SELECT snapshot_json FROM sheet_revisions WHERE sheet_id = ? ORDER BY id DESC LIMIT 1",
                      (sheet,))
    import json
    before = json.loads(old["snapshot_json"])
    now = rv.snapshot(sheet)
    assert "Red arrow added" in rv.differences(before, now)
    counts = dict(rv.count_settings(), markups=False)
    assert rv.differences(before, now, counts) == [], "the tick off: markups do not count"
    mq.update(m.id, colour="blue")
    later = rv.snapshot(sheet)
    assert any("look" in d for d in rv.differences(now, later))


def test_claude_code_reads_them(lib):
    from app.ai_access import tools
    sheet = lib["sheet"]
    mq.add(sheet, "text", 10, 10, text="Check rating: 15 A?")
    mq.add(sheet, "ellipse", 20, 20, 40, 40, colour="green")
    info = next(s for s in tools.get_project()["sheets"] if s["name"] == "S")
    assert info["markups"] == {"notes": ["Check rating: 15 A?"], "shapes": ["Green circle"]}
    win = lib["win"]
    win._open_sheet(sheet)
    for it in _items(win):
        it.setSelected(True)
    kinds = [s for s in tools.get_view(win)["selection"] if s["kind"] == "markup"]
    assert {"kind": "markup", "what": 'Red text "Check rating: 15 A?"', "text": "Check rating: 15 A?"} in kinds
