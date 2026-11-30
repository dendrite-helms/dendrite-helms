# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Undo and redo (Phase 9, design log §147): the database records how to take
back every change (database/undo.py); one user action is one named step;
the window redraws from the project afterwards.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QPointF

from app.canvas.items.wire_item import WireItem
from app.database.connection import db
from app.database.undo import MAX_STEPS, UndoHistory, undo
from app.models.net import Point
from app.models.project import project
from test_device_layout import _drag
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)


def _dump(conn: sqlite3.Connection) -> list[str]:
    return [line for line in conn.iterdump() if "sqlite_sequence" not in line]


# ── The recorder ─────────────────────────────────────────────────────────────

def _plain() -> tuple[sqlite3.Connection, UndoHistory]:
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE parent (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE child (id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL REFERENCES parent(id) ON DELETE CASCADE,
                            note TEXT, data BLOB);
        CREATE TABLE setting (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE app_settings (key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO parent VALUES (1, 'A1'), (2, 'it''s');
        INSERT INTO child VALUES (1, 1, NULL, x'00ff'), (2, 1, 'two', NULL), (3, 2, 'three', NULL);
        INSERT INTO setting VALUES ('grid', '2.5');
    """)
    history = UndoHistory()
    history.install(conn)
    return conn, history


def test_every_kind_of_change_comes_back():
    conn, h = _plain()
    start = _dump(conn)
    with h.step("Delete A1"):
        conn.execute("DELETE FROM parent WHERE id = 1")                  # its children go with it
    gone = _dump(conn)
    with h.step("Settings"):
        conn.execute("INSERT OR REPLACE INTO setting VALUES ('grid', '5')")   # the replaced row is logged
        conn.execute("UPDATE child SET note = 'x' WHERE id = 3")
        conn.execute("INSERT INTO parent VALUES (7, 'new')")
    end = _dump(conn)
    assert h.undo_names() == ["Settings", "Delete A1"]
    assert h.undo() == "Settings" and _dump(conn) == gone
    assert h.undo() == "Delete A1" and _dump(conn) == start
    assert h.undo() is None
    assert h.redo_names() == ["Delete A1", "Settings"]
    assert h.redo() == "Delete A1" and _dump(conn) == gone
    assert h.redo() == "Settings" and _dump(conn) == end
    assert h.redo() is None and conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_steps_names_redo_and_the_limit():
    conn, h = _plain()
    conn.execute("UPDATE parent SET name = 'B1' WHERE id = 1")           # outside any named step
    h.mark()
    assert h.undo_names() == ["Edit"]
    with h.step("Outer"):
        conn.execute("UPDATE parent SET name = 'C1' WHERE id = 1")
        with h.step("Inner"):                                            # belongs to the outer one
            conn.execute("UPDATE parent SET name = 'D1' WHERE id = 1")
        h.mark()                                                         # ignored inside a step
    assert h.undo_names() == ["Outer", "Edit"]
    with h.step("Nothing"):
        conn.execute("SELECT 1")
    assert h.undo_names() == ["Outer", "Edit"], "a step that changed nothing is no step"
    conn.execute("UPDATE app_settings SET value = 1")
    conn.execute("INSERT INTO app_settings VALUES ('zoom', '2')")
    h.mark()
    assert h.undo_names() == ["Outer", "Edit"], "window and view settings are not edits"

    assert h.undo() == "Outer" and conn.execute("SELECT name FROM parent WHERE id = 1").fetchone()[0] == "B1"
    with h.step("Other"):                                                # a new edit: nothing to redo any more
        conn.execute("UPDATE parent SET name = 'Z' WHERE id = 2")
    assert h.redo() is None and h.undo_names() == ["Other", "Edit"]
    assert conn.execute("SELECT COUNT(DISTINCT step) FROM undo_log").fetchone()[0] == 2

    for i in range(MAX_STEPS + 5):
        with h.step(f"Step {i}"):
            conn.execute("UPDATE parent SET name = ? WHERE id = 1", (str(i),))
    assert len(h.undo_names()) == MAX_STEPS and h.undo_names()[-1] == "Step 5"
    assert conn.execute("SELECT COUNT(DISTINCT step) FROM undo_log").fetchone()[0] == MAX_STEPS


def test_upkeep_rides_with_the_last_step():
    conn, h = _plain()
    with h.background():                                                 # no step yet: not recorded
        conn.execute("UPDATE child SET note = 'derived' WHERE id = 1")
    assert h.undo_names() == []
    with h.step("Rename"):
        conn.execute("UPDATE parent SET name = 'B1' WHERE id = 1")
    with h.background():
        conn.execute("UPDATE child SET note = 'again' WHERE id = 1")
    assert h.undo_names() == ["Rename"]
    assert h.undo() == "Rename"
    assert conn.execute("SELECT note FROM child WHERE id = 1").fetchone()[0] == "derived"
    with h.background():                                                 # after an undo: redo stays possible
        conn.execute("UPDATE child SET note = 'redrawn' WHERE id = 1")
    assert h.redo() == "Rename"
    assert conn.execute("SELECT name FROM parent WHERE id = 1").fetchone()[0] == "B1"


# ── In the window ────────────────────────────────────────────────────────────

def _wires(win) -> list[WireItem]:
    return [it for it in win._scene.items() if isinstance(it, WireItem) and not it.segment.locked]


def test_place_draw_move_delete_undone_and_redone(lib):
    win = lib["win"]
    undo.mark()
    base = len(undo.undo_names())
    states = [_dump(db.conn)]

    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    undo.mark()
    states.append(_dump(db.conn))
    win._scene.wire_drawn.emit([Point(200, 40), Point(200, 90)])
    undo.mark()
    states.append(_dump(db.conn))
    item = _items(lib)["A1"]
    item.setSelected(True)
    centre = item.mapToScene(item.boundingRect().center())
    _drag(win, centre, centre + QPointF(40, 20))
    undo.mark()
    states.append(_dump(db.conn))
    assert states[3] != states[2], "the drag moved A1"
    wire = _wires(win)[0]
    win._scene.clearSelection()
    wire.setSelected(True)
    win._delete_selected()
    undo.mark()
    states.append(_dump(db.conn))
    names = undo.undo_names()[:len(undo.undo_names()) - base]
    assert names == ["Delete", "Move", "Draw Wire", "Place Item"]
    texts = undo.undo_texts()[:4]                     # with what was changed (the History panel)
    assert texts[1] == "Move — A1" and texts[3] == "Place Item — A1", "a device's parts are said with it"
    assert texts[0].startswith("Delete") and texts[2].startswith("Draw Wire")   # a loose wire has no ID
    panel = win._history_panel
    assert panel.texts()[:4] == texts and panel.texts()[-1] == "Project opened"
    assert panel._list.currentRow() == 0
    assert win._undo_act.text() == "Undo Delete" and not win._redo_act.isEnabled()

    def shown() -> tuple[set, int]:
        return set(_items(lib)), len(_wires(win))

    for k, expected in ((3, ({"A1", "A1-X1", "A1-X2"}, 1)), (2, ({"A1", "A1-X1", "A1-X2"}, 1)),
                        (1, ({"A1", "A1-X1", "A1-X2"}, 0)), (0, (set(), 0))):
        win.undo_steps(1)
        assert _dump(db.conn) == states[k], f"undone back to state {k}"
        assert shown() == expected
    assert win._redo_act.text() == "Redo Place Item"
    for k in (1, 2, 3, 4):
        win.redo_steps(1)
        assert _dump(db.conn) == states[k], f"redone to state {k}"
    assert shown() == ({"A1", "A1-X1", "A1-X2"}, 0)

    panel._list.itemClicked.emit(panel._list.item(2))   # History panel: click "Draw Wire" — two steps back
    assert _dump(db.conn) == states[2] and panel._list.currentRow() == 2
    assert panel.texts()[:2] == texts[:2] and undo.redo_names() == ["Move", "Delete"]
    panel._list.itemClicked.emit(panel._list.item(0))   # the top grey row: both redone
    assert _dump(db.conn) == states[4] and panel._list.currentRow() == 0
    win.undo_steps(3)                                   # History: back several at once
    assert _dump(db.conn) == states[1] and win._undo_act.text() == "Undo Place Item"
    win.redo_steps(3)
    assert _dump(db.conn) == states[4]


def test_saving_keeps_the_history_and_showing_sheets_adds_no_steps(lib):
    win = lib["win"]
    undo.mark()
    win._scene.wire_drawn.emit([Point(200, 40), Point(200, 90)])
    undo.mark()
    count = len(undo.undo_names())
    win._save_project()
    win._open_sheet(lib["sheet"])                       # redrawn: upkeep only
    other = project.create_sheet("T", "logical", "A3", 420, 297)
    undo.mark()
    count += 1                                          # the new sheet is a step
    win._open_sheet(other)
    win._open_sheet(lib["sheet"])
    undo.mark()
    assert len(undo.undo_names()) == count and not win._redo_act.isEnabled()
    win.undo_steps(2)                                   # past the save
    assert _wires(win) == [] and other not in win._views
    assert project.is_dirty, "undone past the save: the project differs from the file again"
    assert undo.redo_names() == ["Draw Wire", "Edit"]


def test_a_closed_project_has_no_history(lib):
    win = lib["win"]
    win._scene.wire_drawn.emit([Point(200, 40), Point(200, 90)])
    undo.mark()
    assert undo.undo_name == "Draw Wire"
    win._close_project_silent()
    assert undo.undo_name is None and not undo.installed
    assert win._undo_act.text() == "Undo" and not win._undo_act.isEnabled()


def test_a_designation_changed_in_properties_shows_on_the_sheet_and_is_undone(lib):
    win = lib["win"]
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    undo.mark()
    panel = win._props_panel
    panel.show_instance(a1)
    panel._desig_edit.setText("A7")
    panel._desig_edit.returnPressed.emit()              # Enter applies, like the button
    undo.mark()
    assert set(_items(lib)) == {"A7", "A7-X1", "A7-X2"}, "the sheet shows the new name at once (hand test P1)"
    assert undo.undo_name == "Edit Properties" and undo.undo_texts()[0] == "Edit Properties — A7"
    win._refresh_modified()
    assert "— Edited —" in win.windowTitle()
    win.undo_steps(1)
    assert set(_items(lib)) == {"A1", "A1-X1", "A1-X2"}


def test_the_history_names_the_wire_that_was_drawn_or_deleted(lib):
    win = lib["win"]
    _place(lib, lib["plug"], "X1", 60, 60, harness=lib["har"])
    _place(lib, lib["plug"], "X2", 160, 60, harness=lib["har"])
    undo.mark()
    pins = {(_items(lib)[d].instance_id): d for d in ("X1", "X2")}
    ends = [next(h for h in win._scene.pin_hits() if pins.get(h.instance_id) == d) for d in ("X1", "X2")]
    win._scene.wire_drawn.emit([Point(ends[0].x, ends[0].y), Point(ends[1].x, ends[1].y)])
    undo.mark()
    win._device_tree_panel.reload()                     # wires get their IDs when first listed
    assert undo.undo_texts()[0] == "Draw Wire — W001"
    wire = _wires(win)[0]
    win._scene.clearSelection()
    wire.setSelected(True)
    win._delete_selected()
    undo.mark()
    assert undo.undo_texts()[:2] == ["Delete — W001", "Draw Wire — W001"]
    win.undo_steps(2)
    assert undo.redo_texts() == ["Draw Wire — W001", "Delete — W001"]
