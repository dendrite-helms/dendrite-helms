# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Project Navigator reports: double-click a row to show it on a sheet, whichever
sheet is open (design log section 99). Fixture as in test_reports: X1, X2, X3
in Engine Harness, wires X1:1 → X2:1 (W001), X1:2 → X3:1, the jumper X1:3 →
X1:4; the logical sheet is open at the start.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import Qt

from app.canvas.items.placement_item import PlacementItem
from app.canvas.items.wire_item import WireItem
from app.database import instance_queries as iq
from app.database import wire_type_queries as wtq

from test_accessories import _acc
from test_harness_sheet import win  # noqa: F401
from test_reports import _comp, h  # noqa: F401
from test_wire_pin_links import _place, qapp  # noqa: F401


@pytest.fixture
def nav(win, h):
    from app.windows.project_navigator import ProjectNavigatorWindow
    wtq.set_wire_type(win.ids["w12"], h["W10"])
    wtq.set_wire_type(win.ids["w13"], h["W10"])
    wtq.set_wire_type(win.ids["jumper"], h["W05"])
    n = ProjectNavigatorWindow(win)
    n.show()
    yield n
    n.close()


def _bom(nav, choice="Harness — Engine Harness"):
    nav._tabs.setCurrentWidget(nav._bom)
    combo = nav._bom._combo
    combo.setCurrentIndex(combo.findText(choice))
    return nav._bom


def _row(tree, text, col=1):
    """The first row (any depth) with this text in a column."""
    stack = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    while stack:
        item = stack.pop(0)
        if item.text(col) == text:
            return item
        stack[0:0] = [item.child(i) for i in range(item.childCount())]
    raise AssertionError(f"no row {text!r}")


def _dbl(tree, item):
    tree.itemDoubleClicked.emit(item, 0)


def _selected_nodes(win):
    ed = win._harness_editor
    return sorted(it.instance_id for it in ed.nodes.values() if it.isSelected())


def _selected_segments(win):
    ed = win._harness_editor
    return sorted(it.segment.label for it in ed.segments.values() if it.isSelected())


def _choose(monkeypatch, panel, text):
    monkeypatch.setattr(panel, "_exec_menu", lambda menu, _at: next(
        a for a in menu.actions() if a.text() == text))


def _right_click(tree, item):
    tree.expandAll()
    tree.scrollToItem(item)
    rect = tree.visualItemRect(item)
    assert rect.isValid(), "the row is on screen"
    tree.customContextMenuRequested.emit(rect.center())


# ── BOM ───────────────────────────────────────────────────────────────────────

def test_bom_line_and_piece_open_the_harness_sheet(win, nav):
    assert win._harness_editor is None, "starts on the logical sheet"
    bom = _bom(nav)
    _dbl(bom._tree, _row(bom._tree, "DT04-2P", 0))        # the line: every piece
    assert win._current_sheet_id == win.ids["hsheet"]
    assert _selected_nodes(win) == sorted([win.ids["X2"], win.ids["X3"]])
    _dbl(bom._tree, _row(bom._tree, "X3"))                 # one piece
    assert _selected_nodes(win) == [win.ids["X3"]]


def test_bom_wire_pieces_select_their_route_or_connector(win, nav):
    bom = _bom(nav)
    _dbl(bom._tree, _row(bom._tree, "W001"))
    assert _selected_segments(win) == ["S1", "S2"]
    assert "S1 + S2" in win.statusBar().currentMessage()
    jumper = next(p.text for ln in bom.current_bom().lines for p in ln.pieces   # type: ignore[union-attr]
                  if p.ref == ("wire", win.ids["jumper"]))
    _dbl(bom._tree, _row(bom._tree, jumper))
    assert _selected_segments(win) == [] and _selected_nodes(win) == [win.ids["X1"]]


def test_bom_terminal_piece_shows_its_connector_and_category_rows_do_nothing(win, nav):
    from app.database.connection import db
    term = _comp("TERM-N", "terminal", "T-9")
    db.execute("UPDATE wire_connections SET from_terminal_id = ?, to_terminal_id = ? WHERE id = ?",
               (term, term, win.ids["w12"]))
    bom = _bom(nav)
    _dbl(bom._tree, _row(bom._tree, "Connectors", 0))
    assert win._harness_editor is None, "a category row shows nothing"
    _dbl(bom._tree, _row(bom._tree, "X2:1 (W001)"))
    assert _selected_nodes(win) == [win.ids["X2"]]


def test_bom_accessory_piece(win, nav, h):
    from test_accessories import _span
    t = dict(h)
    t["sheet"] = win.ids["hsheet"]
    t["conduit"] = _acc("CONDUIT-N", "conduit", inner_diameter_mm=13.0, outer_diameter_mm=16.0)
    p = _span(t, "s3", 0.0, "s3", 0.5)
    bom = _bom(nav)
    _dbl(bom._tree, _row(bom._tree, "S3"))
    assert win._harness_editor.accessories.items[p.id].isSelected()


def test_bom_right_click_shows_on_the_logical_sheet(win, nav, monkeypatch):
    bom = _bom(nav)
    _dbl(bom._tree, _row(bom._tree, "X2"))                 # now on the harness sheet
    _choose(monkeypatch, bom, "Show on Logical Sheet")
    _right_click(bom._tree, _row(bom._tree, "X2"))
    assert win._current_sheet_id == win.ids["logical"]
    sel = [it for it in win._scene.selectedItems() if isinstance(it, PlacementItem)]
    assert [it.instance_id for it in sel] == [win.ids["X2"]]
    _right_click(bom._tree, _row(bom._tree, "FLRY-1.0-RD", 0))   # a wire line: both wires
    wires = {it.segment_id for it in win._scene.selectedItems() if isinstance(it, WireItem)}
    assert len(wires) == 2
    _choose(monkeypatch, bom, "Show on Harness Sheet")
    _right_click(bom._tree, _row(bom._tree, "X2"))
    assert win._current_sheet_id == win.ids["hsheet"] and _selected_nodes(win) == [win.ids["X2"]]


def test_device_bom_goes_to_the_logical_sheet(win, nav):
    from app.models.instance import VehicleSection
    sec = iq.create_vehicle_section(VehicleSection(name="Engine Bay"))
    ecu = _comp("ECU-N", "device", "ECU-7")
    a1 = _place(ecu, "A1", win.ids["logical"], 300.0, 200.0)
    inst = iq.get_instance(a1)
    inst.vehicle_section_id = sec
    iq.update_instance(inst)
    win._open_sheet(win.ids["logical"])     # as the app does after a change: the open sheet reloads
    win._open_sheet(win.ids["hsheet"])
    bom = _bom(nav, "Section — Engine Bay")
    _dbl(bom._tree, _row(bom._tree, "ECU-7", 0))
    assert win._current_sheet_id == win.ids["logical"]
    assert [it.instance_id for it in win._scene.selectedItems() if isinstance(it, PlacementItem)] == [a1]


# ── Wire list, segments ───────────────────────────────────────────────────────

def test_wire_list_double_click_shows_the_route(win, nav, monkeypatch):
    nav._tabs.setCurrentWidget(nav._wire_list)
    tree = nav._wire_list._tree
    _dbl(tree, _row(tree, "W001", 0))
    assert win._current_sheet_id == win.ids["hsheet"] and _selected_segments(win) == ["S1", "S2"]
    _choose(monkeypatch, nav._wire_list, "Show on Logical Sheet")
    _right_click(tree, _row(tree, "W001", 0))
    assert win._current_sheet_id == win.ids["logical"]
    assert len([it for it in win._scene.selectedItems() if isinstance(it, WireItem)]) == 1
    opened = []
    monkeypatch.setattr(win, "open_wire_properties", lambda seg, sheet: opened.append((seg, sheet)))
    _choose(monkeypatch, nav._wire_list, "Wire Properties…")
    _right_click(tree, _row(tree, "W001", 0))
    assert opened


def test_segments_double_click(win, nav):
    nav._tabs.setCurrentWidget(nav._segments)
    tree = nav._segments._tree
    _dbl(tree, _row(tree, "S3", 0))
    assert win._current_sheet_id == win.ids["hsheet"] and _selected_segments(win) == ["S3"]


# ── Not on a harness sheet; the Nets tab (section 100) ────────────────────────

def _net_row(nav, connection_id):
    tree = nav._net_list._tree
    for i in range(tree.topLevelItemCount()):
        net = tree.topLevelItem(i)
        for j in range(net.childCount()):
            show = net.child(j).data(0, Qt.ItemDataRole.UserRole + 2)
            if show and show[1] == [("wire", connection_id)]:
                return net, net.child(j)
    raise AssertionError("wire not in the net list")


def test_connector_not_yet_on_the_harness_sheet_goes_to_the_logical_sheet(win, nav):
    x4 = _place(iq.get_instance(win.ids["X2"]).component_id, "X4", win.ids["logical"], 300.0, 40.0)
    inst = iq.get_instance(x4)
    inst.harness_id = win.ids["H"]
    iq.update_instance(inst)
    win._open_sheet(win.ids["logical"])
    win._open_sheet(win.ids["hsheet"])
    bom = _bom(nav)
    _dbl(bom._tree, _row(bom._tree, "X4"))
    assert win._current_sheet_id == win.ids["logical"]
    assert [it.instance_id for it in win._scene.selectedItems() if isinstance(it, PlacementItem)] == [x4]
    assert win.statusBar().currentMessage().startswith("Not on the harness sheet yet")
    _dbl(bom._tree, _row(bom._tree, "X2"))                 # drawn there: the harness sheet
    assert win._current_sheet_id == win.ids["hsheet"]


def test_nets_tab_opens_the_logical_sheet_from_a_harness_sheet(win, nav, monkeypatch):
    wtq.set_wire_harness(win.ids["w13"], None)             # deliberately in no harness
    win._open_sheet(win.ids["hsheet"])
    nav._tabs.setCurrentWidget(nav._net_list)
    net, wire = _net_row(nav, win.ids["w13"])
    _dbl(nav._net_list._tree, net)                         # the net row: its wires
    assert win._current_sheet_id == win.ids["logical"]
    sel = [it for it in win._scene.selectedItems() if isinstance(it, WireItem)]
    assert len(sel) == 1
    win._open_sheet(win.ids["hsheet"])
    _dbl(nav._net_list._tree, _net_row(nav, win.ids["w12"])[1])   # a harness wire: still logical
    assert win._current_sheet_id == win.ids["logical"]
    _choose(monkeypatch, nav._net_list, "Show on Harness Sheet")
    _right_click(nav._net_list._tree, _net_row(nav, win.ids["w12"])[1])
    assert win._current_sheet_id == win.ids["hsheet"] and _selected_segments(win) == ["S1", "S2"]


def test_wire_properties_for_a_wire_not_on_the_open_harness_sheet(win, nav, monkeypatch):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    monkeypatch.setattr(WirePropertiesDialog, "exec", lambda self: 0)
    wtq.set_wire_harness(win.ids["w13"], None)
    win._open_sheet(win.ids["hsheet"])
    nav._tabs.setCurrentWidget(nav._net_list)
    _choose(monkeypatch, nav._net_list, "Wire Properties…")
    _right_click(nav._net_list._tree, _net_row(nav, win.ids["w13"])[1])
    assert win._current_sheet_id == win.ids["logical"], "not routed here: its own sheet"
    assert any(isinstance(it, WireItem) for it in win._scene.selectedItems())
