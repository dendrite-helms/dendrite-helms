# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Net labels lined up in columns (design log section 93): stacked labels at
the same x (horizontal) or the same y (rotated, vertical) start their wire
info at one position; Align Labels, R to rotate, and Wire Info Show / Hide.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QMenu

from app.canvas.items.net_label_item import NetLabelItem
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.instance import InstanceData, PlacementData
from app.models.net import NetLabelData, Point
from app.models.project import project
from app.utils import theme

from test_phase6c import _wire_type
from test_wire_pin_links import _connector, _pin, qapp  # noqa: F401

NAMES = ["IGN_FEED", "Net2", "BATT_+", "CAN_HIGH"]


@pytest.fixture
def win(qapp, tmp_path):
    """Four horizontal wires X1 → X2 and four vertical wires X3 → X4 (rotated connectors)."""
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "cols.dhelms", "Cols")
    sheet = project.create_sheet("S", "logical", "A3", 420, 297)
    comp, pins = _connector("CONN-4", 4)

    def place(d, x, y, rot=0.0):
        i = iq.create_instance(InstanceData(component_id=comp, designation=d))
        iq.create_placement(PlacementData(instance_id=i, sheet_id=sheet, x_mm=x, y_mm=y,
                                          rotation=rot, is_main=True))
        return i
    x1, x2 = place("X1", 40, 60), place("X2", 200, 60)
    x3, x4 = place("X3", 260, 60, 90.0), place("X4", 260, 200, 90.0)
    w = MainWindow()
    w._on_project_opened()
    w._open_sheet(sheet)
    for k in range(4):
        p, q = _pin(w, x1, pins[k]), _pin(w, x2, pins[k])
        w._scene.wire_drawn.emit([p, q] if p.y == q.y else [p, Point(q.x, p.y), q])
        p, q = _pin(w, x3, pins[k]), _pin(w, x4, pins[k])
        w._scene.wire_drawn.emit([p, q] if p.x == q.x else [p, Point(p.x, q.y), q])
    wt = _wire_type("WIRE-1.0mm²-RD", 1.0, "RD")
    for r in db.fetchall("SELECT id FROM wire_connections"):
        wtq.set_wire_type(r["id"], wt)
    w._open_sheet(sheet)
    w.ids = {"sheet": sheet, "X1": x1, "X3": x3, "pins": pins}
    yield w
    if project.is_open:
        project.close_project(save=False)
    w.close()


def _add(win, horizontal=True, x=100.0, y=150.0, names=NAMES, count=4):
    """Labels on the horizontal wires at x, or (rotated) on the vertical wires at y."""
    for k, name in enumerate(names[:count]):
        if horizontal:
            p = _pin(win, win.ids["X1"], win.ids["pins"][k])
            nq.create_net_label(NetLabelData(sheet_id=win.ids["sheet"], net_name=name, x=x, y=p.y))
        else:
            p = _pin(win, win.ids["X3"], win.ids["pins"][k])
            nq.create_net_label(NetLabelData(sheet_id=win.ids["sheet"], net_name=name + "_V",
                                             x=p.x, y=y, rotation=270))
    win._open_sheet(win.ids["sheet"])
    win._sync_wires()


def _labels(win, vertical: bool | None = None):
    items = [it for it in win._scene.items() if isinstance(it, NetLabelItem)]
    if vertical is not None:
        items = [it for it in items if it.is_vertical == vertical]
    return sorted(items, key=lambda it: it.label_data.id)


def _info_lefts(labels):
    return [round(it._refined_rects()[1].left(), 6) for it in labels]


def test_stacked_labels_line_up_their_wire_info(win):
    _add(win)
    labels = _labels(win)
    assert all(it.wire_info_text().startswith("W00") for it in labels)
    lefts = _info_lefts(labels)
    assert len(set(lefts)) == 1, "one column for the wire info"
    longest = max(it.name_end() for it in labels)
    assert lefts[0] == pytest.approx(longest + 1.2), "just after the longest name"
    # A label on its own is laid out as before.
    labels[0].setPos(QPointF(150, labels[0].pos().y()))
    win._scene.relayout_labels()
    assert labels[0].info_column is None
    assert len(set(_info_lefts(labels[1:]))) == 1
    # Classic: no columns.
    theme.set_style(theme.CLASSIC)
    try:
        win._scene.relayout_labels()
        assert all(it.info_column is None for it in labels)
    finally:
        theme.set_style(theme.REFINED)


def test_column_breaks_on_a_gap_and_a_different_size(win):
    _add(win)
    a, b, c, d = _labels(win)
    win._scene.choose_text_scale([d], 2.0)
    assert d.info_column is None, "another text size: not in the column"
    assert len({it.info_column for it in (a, b, c)}) == 1 and a.info_column is not None
    # Far apart vertically (more than 10 label heights): two separate labels.
    b.setPos(QPointF(b.pos().x(), b.pos().y() + 60))
    c.setPos(QPointF(c.pos().x(), c.pos().y() + 60))
    win._scene.relayout_labels()
    assert a.info_column is None
    assert b.info_column == c.info_column is not None


def test_rotated_labels_line_up_on_the_same_y(win):
    _add(win, horizontal=False)
    labels = _labels(win, vertical=True)
    assert len(labels) == 4 and all(it.rotation() == 270 for it in labels)
    assert len(set(_info_lefts(labels))) == 1
    # It reads upwards, to the left of its vertical wire.
    r = labels[0].mapRectToScene(labels[0]._refined_rects()[0])
    assert r.right() < labels[0].pos().x() and r.bottom() < labels[0].pos().y()


def test_r_rotates_selected_labels_and_it_is_saved(win):
    _add(win, count=2)
    a, b = _labels(win)
    win._scene.clearSelection()
    a.setSelected(True)
    assert win._scene._handle_transform_key(Qt.Key.Key_R)
    assert a.is_vertical and not b.is_vertical
    stored = db.fetchone("SELECT rotation FROM net_labels WHERE id = ?", (a.label_data.id,))
    assert stored["rotation"] == 270
    a.rotate()
    assert not a.is_vertical
    win._open_sheet(win.ids["sheet"])
    assert not _labels(win)[0].is_vertical


def test_align_labels_slides_them_along_their_wires(win):
    sheet = win.ids["sheet"]
    for k, x in enumerate((90.0, 120.0, 140.0)):
        p = _pin(win, win.ids["X1"], win.ids["pins"][k])
        nq.create_net_label(NetLabelData(sheet_id=sheet, net_name=NAMES[k], x=x, y=p.y))
    p = _pin(win, win.ids["X3"], win.ids["pins"][0])
    nq.create_net_label(NetLabelData(sheet_id=sheet, net_name="VERT", x=p.x, y=150, rotation=270))
    win._open_sheet(sheet)
    win._sync_wires()
    a, b, c, v = _labels(win)
    moved, skipped = win._scene.align_labels([a, b, c, v], b)
    assert (moved, skipped) == (2, 1), "the vertical one runs the other way"
    assert {it.pos().x() for it in (a, b, c)} == {120.0}
    xs = {r["x_mm"] for r in db.fetchall("SELECT x_mm FROM net_labels WHERE rotation = 0")}
    assert xs == {120.0}, "saved"
    assert len({it.info_column for it in (a, b, c)}) == 1 and a.info_column is not None
    # Off the end of its wire: stays where it is.
    far = NetLabelItem(NetLabelData(id=a.label_data.id, net_name="X", x=500, y=a.pos().y()))
    win._scene.addItem(far)
    assert win._scene.align_labels([a], far) == (0, 1)


def test_wire_info_can_be_hidden(win, monkeypatch):
    _add(win)
    a, b, c, d = _labels(win)
    menu = QMenu()
    choices = win._scene.wire_info_menu(menu, [a, b])
    assert menu.actions()[0].text() == "Wire Info (2 labels)"
    assert [act.text() for act in choices] == ["Show", "Hide"]
    assert [act.isChecked() for act in choices] == [True, False]
    win._scene.set_labels_show_info([a, b], False)
    assert a.wire_info_text() == "" and a._refined_rects()[1] is None
    assert c.info_column is not None and c.info_column == d.info_column, "the rest still line up"
    stored = {r["id"]: r["show_info"] for r in db.fetchall("SELECT id, show_info FROM net_labels")}
    assert stored[a.label_data.id] == 0 and stored[c.label_data.id] == 1
    win._open_sheet(win.ids["sheet"])
    a2 = _labels(win)[0]
    assert not a2.show_info and a2.wire_info_text() == ""
    win._scene.set_labels_show_info([a2], True)
    assert a2.wire_info_text().startswith("W00")


def test_migration_13_column(win):
    assert "show_info" in [r[1] for r in db.conn.execute("PRAGMA table_info(net_labels)")]


def test_rotated_labels_on_wires_drawn_far_apart_still_line_up(win):
    """Reported: vertical wires 12 mm apart — after Align Labels only the slashes lined up."""
    from app.canvas.label_columns import relayout
    items = []
    for k, name in enumerate(("IGN_FEED_V", "Net2_V", "BATT_+_V")):
        it = NetLabelItem(NetLabelData(id=900 + k, net_name=name, x=300 + 12 * k, y=150, rotation=270))
        win._scene.addItem(it)
        it.set_wire_info(name, "WIRE-1.0mm²-RD", f"W0{k + 10}")
        items.append(it)
    relayout(win._scene)
    assert len({it.info_column for it in items}) == 1 and items[0].info_column is not None
    assert len(set(_info_lefts(items))) == 1
