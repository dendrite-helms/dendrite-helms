# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Nets in the Properties panel (design log §138): the selected items' pins with
their nets, renamed by typing; selected wires with their nets, Same Net for
All, and wire properties for several wires at once.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QMessageBox

from app.database import component_queries as cq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.models.component import Component
from app.models.net import Point
from test_wire_pin_links import _pin, _place, qapp, win  # noqa: F401  (fixtures)


def _wire(win, a: Point, b: Point) -> int:
    from app.canvas.items.wire_item import WireItem
    before = {it.segment_id for it in win._scene.items() if isinstance(it, WireItem)}
    route = [a, Point(a.x - 10, a.y), Point(a.x - 10, 120.0), Point(b.x - 10, 120.0), Point(b.x - 10, b.y), b]
    win._scene.wire_drawn.emit(route if a.x != b.x else [a, b])
    (seg,) = {it.segment_id for it in win._scene.items() if isinstance(it, WireItem)} - before
    return seg


def _two_wires(win) -> tuple[int, int]:
    p = win.ids
    w1 = _wire(win, _pin(win, p["X1"], p["X1_pins"][0]), _pin(win, p["X2"], p["X2_pins"][0]))
    a = _pin(win, p["X1"], p["X1_pins"][1])
    w2 = _wire(win, a, Point(a.x - 20, a.y))
    return w1, w2


def _net(seg: int) -> str:
    from app.database.connection import db
    r = db.fetchone("SELECT n.name FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
                    "JOIN nets n ON n.id = wc.net_id WHERE ws.id = ?", (seg,))
    return r["name"] if r else ""


def _select(win, cls, ids, attr):
    win._scene.clearSelection()
    for it in win._scene.items():
        if isinstance(it, cls) and getattr(it, attr) in ids:
            it.setSelected(True)


def _type_into(table, row, col, text):
    table.item(row, col).setText(text)
    QApplication.processEvents()          # the rename runs after the editor has closed


# ── Pins and Nets ─────────────────────────────────────────────────────────────

def test_pins_with_their_nets(win):
    from app.canvas.items.placement_item import PlacementItem
    w1, _w2 = _two_wires(win)
    _select(win, PlacementItem, [win.ids["X1"]], "instance_id")
    panel = win._props_panel
    table = panel._pins_box.table
    assert not panel._pins_box.isHidden() and table.rowCount() == 2
    assert table.item(0, 0).text() == "1" and table.item(0, 2).text() == _net(w1)
    assert table.item(0, 3).text().startswith("W")

    _type_into(table, 0, 2, "CAN_H")
    assert _net(w1) == "CAN_H"
    assert "renamed to CAN_H on every sheet" in win.statusBar().currentMessage()
    assert panel._pins_box.table.item(0, 2).text() == "CAN_H"


def test_a_name_another_net_has_asks_first(win):
    from app.canvas.items.placement_item import PlacementItem
    w1, w2 = _two_wires(win)
    nq.rename_net(next(s.net_id for s in nq.get_wire_segments_for_sheet(win.ids["sheet"]) if s.id == w2), "GND")
    win._sync_wires()
    _select(win, PlacementItem, [win.ids["X1"]], "instance_id")
    table = win._props_panel._pins_box.table
    before = _net(w1)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
        _type_into(table, 0, 2, "GND")
    assert _net(w1) == before and table.item(0, 2).text() == before, "No: nothing changes"
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        _type_into(table, 0, 2, "GND")
    assert _net(w1) == "GND"


def test_several_items_and_pins_without_wires(win):
    from PySide6.QtCore import Qt

    from app.canvas.items.placement_item import PlacementItem
    _wire(win, _pin(win, win.ids["X1"], win.ids["X1_pins"][0]), _pin(win, win.ids["X2"], win.ids["X2_pins"][0]))
    _select(win, PlacementItem, [win.ids["X1"], win.ids["X2"]], "instance_id")
    table = win._props_panel._pins_box.table
    assert [table.item(r, 0).text() for r in range(table.rowCount())] == ["X1:1", "X1:2", "X2:1", "X2:2"]
    assert table.item(1, 2).text() == "—"
    assert not table.item(1, 2).flags() & Qt.ItemFlag.ItemIsEditable, "no wire, no net to name"
    assert table.item(0, 2).text() == table.item(2, 2).text(), "one wire: one net"


# ── Wires ────────────────────────────────────────────────────────────────────

def test_selected_wires_show_and_rename(win):
    from app.canvas.items.wire_item import WireItem
    w1, w2 = _two_wires(win)
    _select(win, WireItem, [w1, w2], "segment_id")
    panel = win._props_panel
    assert panel._stack.currentIndex() == 2
    page = panel._wires_page
    assert page._title.text() == "2 wires selected" and page.table.rowCount() == 2
    assert {page.table.item(r, 3).text() for r in range(2)} == {"X2:1", "—"}
    row = next(r for r in range(2) if page.table.item(r, 3).text() == "—")
    _type_into(page.table, row, 1, "SPARE")
    assert _net(w2) == "SPARE"


def test_same_net_for_all(win):
    from app.canvas.items.wire_item import WireItem
    w1, w2 = _two_wires(win)
    assert _net(w1) != _net(w2)
    _select(win, WireItem, [w1, w2], "segment_id")
    page = win._props_panel._wires_page
    with patch("app.windows.panels.net_tables.QInputDialog.getItem", return_value=("PWR", True)), \
            patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as asked:
        page._same_net()
    assert asked.call_count == 1, "one question for all"
    assert _net(w1) == _net(w2) == "PWR"
    assert "2 wires now on net PWR" in win.statusBar().currentMessage()


def test_properties_for_several_wires(win):
    from app.canvas.items.wire_item import WireItem
    w1, w2 = _two_wires(win)
    wt = cq.create_component(Component(name="WIRE-0.5", component_type="wire",
                                       attributes={"cross_section_mm2": 0.5}))
    c1 = wtq.ensure_segment_connection(w1)
    wtq.apply_wire_properties(c1.id, None, 3.0, None, None)
    _select(win, WireItem, [w1, w2], "segment_id")
    page = win._props_panel._wires_page
    assert page._current.text() == "" and page._current.placeholderText() == "— several —"
    page._type.setCurrentIndex(page._type.findData(wt))
    page.apply()
    a, b = (wtq.get_wire_connection(wtq.ensure_segment_connection(s).id) for s in (w1, w2))
    assert a.wire_type_id == b.wire_type_id == wt
    assert (a.expected_current_a, b.expected_current_a) == (3.0, None), "left as it was: kept"
    assert "2 wires changed." in win.statusBar().currentMessage()

    _select(win, WireItem, [w1, w2], "segment_id")
    page._current.setText("7.5")
    page.apply()
    a, b = (wtq.get_wire_connection(wtq.ensure_segment_connection(s).id) for s in (w1, w2))
    assert a.expected_current_a == b.expected_current_a == 7.5 and a.wire_type_id == wt

    _select(win, WireItem, [w1], "segment_id")
    assert win._props_panel._wires_page._single.isVisibleTo(win._props_panel)
