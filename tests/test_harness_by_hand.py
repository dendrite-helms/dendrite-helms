# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§177: a harness sheet's items turned by hand — Sheet → Orient Items by Hand;
items keep their look when it is switched on; R turns, Y / X mirror (one
undo step); off again, they face their segments; file version 40.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import Qt

from app.database import harness_queries as hq
from app.database.connection import db
from app.database.undo import undo
from test_ai_access import drawn  # noqa: F401  (fixture)
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)
from test_test_contacts import _contact_part, _place_set


def _way(item) -> tuple[float, float]:
    w = item._contact_way()
    return round(w.x(), 6), round(w.y(), 6)


def _sheet(lib):
    from app.models.project import project
    _place_set(lib, _contact_part(), "TP1", 1, 220, 240, harness=lib["har"])
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    tp = db.fetchone("SELECT id FROM component_instances WHERE designation = 'TP1.1'")["id"]
    node = hq.add_connector_node(hs, tp, 200, 100)
    left = hq.add_breakout(hs, 150, 100)
    hq.add_segment(left.id, node.id)
    lib["win"]._open_sheet(hs)
    return hs, node, left


def test_turned_by_hand_on_a_harness_sheet(drawn):
    lib = drawn
    hs, node, left = _sheet(lib)
    win = lib["win"]
    editor = win._harness_editor
    item = editor.nodes[node.id]
    item.setSelected(True)
    assert _way(item) == (1.0, 0.0)
    assert editor.turn_selected(Qt.Key.Key_R) is True and _way(item) == (1.0, 0.0), "automatic: R only explains"
    assert win._by_hand_act.isEnabled() and not win._by_hand_act.isChecked()
    win._by_hand_act.setChecked(True)
    assert hq.orient_by_hand(hs) and _way(item) == (1.0, 0.0), "switched on: it keeps its look"
    undo.mark()
    steps = len(undo._undo)
    editor.turn_selected(Qt.Key.Key_R)
    undo.mark()
    assert _way(item) == (0.0, 1.0) and len(undo._undo) == steps + 1, "R: 90° clockwise, one step"
    editor.turn_selected(Qt.Key.Key_X)
    assert _way(item) == (0.0, -1.0), "X: mirrored top / bottom"
    editor.turn_selected(Qt.Key.Key_Y)
    assert _way(item) == (0.0, -1.0), "Y: mirrored left / right (an upright lead stays)"
    hq.move_node(left.id, 200, 40)                              # the segment moves: a hand turn stays
    win._open_sheet(hs)
    item = win._harness_editor.nodes[node.id]
    assert _way(item) == (0.0, -1.0)
    win._by_hand_act.setChecked(False)
    assert _way(win._harness_editor.nodes[node.id]) == (0.0, 1.0), "off: it faces its segment (from above)"
    win._by_hand_act.setChecked(True)
    assert _way(win._harness_editor.nodes[node.id]) == (0.0, -1.0), "on again: the hand turn is back"


def test_a_version_39_file_opens(tmp_path, qapp):
    import sqlite3

    from app.database.migrations import SCHEMA_VERSION
    from app.models.project import project
    assert SCHEMA_VERSION >= 40
    path = tmp_path / "old.dhelms"
    project.new_project(path, "Old")
    project.save_project()
    project.close_project(save=False)
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE sheets DROP COLUMN orient_by_hand")
    conn.execute("ALTER TABLE harness_nodes DROP COLUMN hand_angle")
    conn.execute("PRAGMA user_version = 39")
    conn.execute("UPDATE project_info SET schema_version = 39")
    conn.commit()
    conn.close()
    project.open_project(path)
    try:
        assert "orient_by_hand" in [r[1] for r in db.fetchall("PRAGMA table_info(sheets)")]
        assert "hand_angle" in [r[1] for r in db.fetchall("PRAGMA table_info(harness_nodes)")]
    finally:
        project.close_project(save=False)


def test_shift_selects_on_a_harness_sheet(drawn):
    """Shift+click adds / removes, Shift+left-drag draws a box — as on logical sheets; a drag moves them all."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QTransform
    from PySide6.QtTest import QTest
    from app.models.project import project
    lib = drawn
    win = lib["win"]
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    a = hq.add_breakout(hs, 100, 100)
    b = hq.add_breakout(hs, 130, 100)
    c = hq.add_breakout(hs, 250, 200)
    win._open_sheet(hs)
    view = win._canvas
    view.resize(1000, 700)
    view.show()
    view.setTransform(QTransform.fromScale(4, 4))
    view.centerOn(QPointF(150, 130))
    vp = view.viewport()
    shift, none, left = Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.NoModifier, Qt.MouseButton.LeftButton
    start, end = view.mapFromScene(QPointF(85, 85)), view.mapFromScene(QPointF(145, 115))
    QTest.mousePress(vp, left, shift, start)
    QTest.mouseMove(vp, end)
    QTest.mouseRelease(vp, left, shift, end)
    editor = win._harness_editor
    chosen = {it.node_id for it in win._scene.selectedItems() if hasattr(it, "node_id")}
    assert chosen == {a.id, b.id}, "the box selects what is inside it"
    QTest.mouseClick(vp, left, shift, view.mapFromScene(QPointF(130, 100)))
    chosen = {it.node_id for it in win._scene.selectedItems() if hasattr(it, "node_id")}
    assert chosen == {a.id}, "Shift+click takes one out again"
    QTest.mouseClick(vp, left, shift, view.mapFromScene(QPointF(130, 100)))
    p0 = view.mapFromScene(QPointF(100, 100))
    QTest.mousePress(vp, left, none, p0)
    for k in range(1, 6):
        QTest.mouseMove(vp, view.mapFromScene(QPointF(100 + 4 * k, 100 + 2 * k)))
    QTest.mouseRelease(vp, left, none, view.mapFromScene(QPointF(120, 110)))
    nodes = {n.id: n for n in hq.get_nodes(hs)}
    assert nodes[a.id].x > 110 and nodes[b.id].x > 140, "a drag moves the whole selection"
    assert (nodes[c.id].x, nodes[c.id].y) == (250, 200), "the one not selected stays"
    assert editor is win._harness_editor
