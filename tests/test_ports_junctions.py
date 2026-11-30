# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Sheet ports join nets across sheets (a port names the net of the wire it
sits on; same-named nets on any sheet are one net), and T-junctions (a wire
ending on the middle of another wire joins its net). Through the real
MainWindow / SheetScene, headless.
"""
import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QMessageBox

from app.canvas.items.port_item import SheetPortItem
from app.canvas.sheet_scene import SceneMode
from app.database import net_queries as nq
from app.database.connection import db
from app.models.net import Point
from app.models.project import project

from test_wire_pin_links import _connector, _pin, _place, _wires, qapp  # noqa: F401


@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "ports.dhelms", "Ports")
    a = project.create_sheet("Sheet A", "logical", "A4", 210, 297)
    b = project.create_sheet("Sheet B", "logical", "A4", 210, 297)
    comp, pins = _connector("DT04-2P", 2)
    x1 = _place(comp, "X1", a, 20.0, 40.0)
    x2 = _place(comp, "X2", b, 20.0, 40.0)
    w = MainWindow()
    w._on_project_opened()
    w.ids = {"A": a, "B": b, "X1": x1, "X2": x2, "pins": pins}
    yield w
    if project.is_open:
        project.close_project(save=False)
    w.close()


def _wire_to(win, inst, end: Point) -> None:
    start = _pin(win, win.ids[inst], win.ids["pins"][0])
    win._scene.wire_drawn.emit([start, Point(end.x, start.y), end] if end.y != start.y
                               else [start, end])


def _place_port(win, monkeypatch, name, x, y, net=""):
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    monkeypatch.setattr(SheetPortDialog, "exec", lambda self: 1)
    monkeypatch.setattr(SheetPortDialog, "port_name", property(lambda self: name))
    monkeypatch.setattr(SheetPortDialog, "net_name", property(lambda self: net or name))
    monkeypatch.setattr(SheetPortDialog, "direction", property(lambda self: "bidir"))
    win._on_port_placed(x, y)


def _net_of(win) -> str:
    (wire,) = _wires(win)
    return db.fetchone("SELECT n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
                       "WHERE wc.id = ?", (wire.segment.connection_id,))["name"]


def _two_sheets_with_ports(win, monkeypatch, net_b=""):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "CAN_H", 80.8, 59.4)          # dropped near the wire end
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, "CAN_H", 89.5, 70.6, net=net_b)


def test_port_snaps_onto_wire_and_names_its_net(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    assert _net_of(win).startswith("Net")
    _place_port(win, monkeypatch, "CAN_H", 80.8, 59.4)
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    assert (port.port_data.x, port.port_data.y) == (80.0, 60.0), "snapped onto the wire end"
    assert _net_of(win) == "CAN_H"


def test_matching_ports_join_nets_across_sheets(win, monkeypatch):
    from app.windows.panels.net_list_panel import NetListPanel
    _two_sheets_with_ports(win, monkeypatch)
    assert _net_of(win) == "CAN_H"
    panel = NetListPanel()
    panel.reload()
    tops = [panel._tree.topLevelItem(i) for i in range(panel._tree.topLevelItemCount())]
    (can,) = [t for t in tops if t.text(0) == "CAN_H"]
    assert can.childCount() == 2, "one net, a wire on each sheet"
    assert can.text(1) == "2 sheets: Sheet A, Sheet B"
    assert {can.child(i).text(1) for i in range(2)} == {"Sheet A", "Sheet B"}
    rules = {v.rule for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s])}
    assert not rules & {"PORT_OPEN", "PORT_UNMATCHED", "PORT_NET"}


def test_automatic_names_never_join_across_sheets(win):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    name_a = _net_of(win)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    assert _net_of(win) != name_a, "automatic names are unique in the project"
    from app.windows.panels.net_list_panel import NetListPanel
    panel = NetListPanel()
    panel.reload()
    assert panel._tree.topLevelItemCount() == 2


def test_port_drc(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _place_port(win, monkeypatch, "LONELY", 150, 150)           # on no wire, no partner
    rules = {v.rule for v in nq.run_basic_drc(win.ids["A"])}
    assert {"PORT_OPEN", "PORT_UNMATCHED"} <= rules
    _two_sheets_with_ports(win, monkeypatch, net_b="CAN_LOW")    # same port, other net
    errors = [v for v in nq.run_basic_drc(win.ids["B"]) if v.rule == "PORT_NET"]
    assert errors and errors[0].severity == "error"


def test_wire_tool_ends_on_a_port(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _place_port(win, monkeypatch, "CAN_H", 100, 100)
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    start = _pin(win, win.ids["X1"], win.ids["pins"][0])
    tool.on_mouse_press(QPointF(start.x, start.y), scene.wire_snap_grid_mm)
    pts = tool.on_mouse_press(QPointF(101.2, 99.1), scene.wire_snap_grid_mm)
    assert pts is not None and pts[-1] == Point(100, 100), "a click near the port ends the wire on it"
    scene.wire_drawn.emit(pts)
    assert _net_of(win) == "CAN_H"



# ── T-junctions ───────────────────────────────────────────────────────────────

def _nets_of_wires(win) -> list[str]:
    return [db.fetchone("SELECT n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
                        "WHERE wc.id = ?", (w.segment.connection_id,))["name"] for w in _wires(win)]


def test_wire_ending_on_another_wire_joins_its_net(win):
    from app.canvas.items.junction_item import JunctionItem
    from app.windows.panels.net_list_panel import NetListPanel
    win._open_sheet(win.ids["A"])
    scene = win._scene
    p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
    p2 = _pin(win, win.ids["X1"], win.ids["pins"][1])
    scene.wire_drawn.emit([p1, Point(120, p1.y)])                    # a straight run
    scene.wire_drawn.emit([p2, Point(80, p2.y), Point(80, p1.y)])    # ends on its middle
    a, b = _nets_of_wires(win)
    assert a == b, "joined by the T"
    dots = [it for it in scene.items() if isinstance(it, JunctionItem)]
    assert [(d.pos().x(), d.pos().y()) for d in dots] == [(80, p1.y)]
    rules = [v.rule for v in nq.run_basic_drc(win.ids["A"])]
    assert rules.count("TEE") == 1, "the harness needs a splice there"
    panel = NetListPanel()
    panel.reload()
    assert panel._tree.topLevelItemCount() == 1


def test_crossing_wires_do_not_join(win):
    from app.canvas.items.junction_item import JunctionItem
    win._open_sheet(win.ids["A"])
    scene = win._scene
    p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
    p2 = _pin(win, win.ids["X1"], win.ids["pins"][1])
    scene.wire_drawn.emit([p1, Point(120, p1.y)])
    scene.wire_drawn.emit([p2, Point(80, p2.y), Point(80, p1.y - 20)])   # crosses, ends beyond
    a, b = _nets_of_wires(win)
    assert a != b
    assert not [it for it in scene.items() if isinstance(it, JunctionItem)]


def test_wire_tool_snaps_onto_a_wire_body_and_ends_there(win):
    win._open_sheet(win.ids["A"])
    scene = win._scene
    p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
    scene.wire_drawn.emit([p1, Point(120, p1.y)])
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_press(QPointF(90, p1.y + 30), scene.wire_snap_grid_mm)
    pts = tool.on_mouse_press(QPointF(90.3, p1.y + 0.7), scene.wire_snap_grid_mm)
    assert pts is not None and pts[-1] == Point(90.3, p1.y), "onto the wire, ending the new one"
    scene.wire_drawn.emit(pts)
    a, b = _nets_of_wires(win)
    assert a == b



# ── Junctions are deliberate; alongside wires; Replace with Splice ────────────

def test_wire_alongside_does_not_join_without_junction(win):
    """With T-junction snapping off, a wire can end on/along another without joining."""
    from app.canvas.items.junction_item import JunctionItem
    win._wire_middle_snap_act.setChecked(False)          # View → Snap to Wire Middles
    try:
        win._open_sheet(win.ids["A"])
        scene = win._scene
        assert not scene.snap_wire_middles
        p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
        p2 = _pin(win, win.ids["X1"], win.ids["pins"][1])
        scene.wire_drawn.emit([p1, Point(120, p1.y)])
        scene.wire_drawn.emit([p2, Point(80, p2.y), Point(80, p1.y)])   # ends on its middle
        a, b = _nets_of_wires(win)
        assert a != b, "no junction, no join"
        assert not [it for it in scene.items() if isinstance(it, JunctionItem)]
        rules = [v.rule for v in nq.run_basic_drc(win.ids["A"])]
        assert "WIRE_ON_WIRE" in rules and "TEE" not in rules
        # The snap is off too: a click near the wire's middle stays on the grid.
        scene.set_mode(SceneMode.WIRE)
        tool = scene._wire_tool
        tool.on_mouse_press(QPointF(95, p1.y + 20), scene.wire_snap_grid_mm)
        assert tool.on_mouse_press(QPointF(95.3, p1.y + 0.7), scene.wire_snap_grid_mm) is None
    finally:
        win._wire_middle_snap_act.setChecked(True)       # restore the stored preference


def test_deleting_a_junction_unjoins(win):
    from app.canvas.items.junction_item import JunctionItem
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    win._open_sheet(win.ids["A"])
    scene = win._scene
    p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
    p2 = _pin(win, win.ids["X1"], win.ids["pins"][1])
    scene.wire_drawn.emit([p1, Point(120, p1.y)])
    scene.wire_drawn.emit([p2, Point(80, p2.y), Point(80, p1.y)])
    a, b = _nets_of_wires(win)
    assert a == b
    (dot,) = [it for it in scene.items() if isinstance(it, JunctionItem)]
    dot.setSelected(True)
    scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier))
    a, b = _nets_of_wires(win)
    assert a != b
    assert nq.get_junctions(win.ids["A"]) == []


def test_replace_junction_with_splice(win, monkeypatch):
    from test_splices import _component
    from app.canvas.items.junction_item import JunctionItem
    from app.canvas.items.placement_item import PlacementItem
    from app.database import splice_queries as spq
    from app.database import wire_type_queries as wtq
    _component("SPLICE-J", "splice", max_port_count=4)
    win._open_sheet(win.ids["A"])
    scene = win._scene
    p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
    p2 = _pin(win, win.ids["X1"], win.ids["pins"][1])
    scene.wire_drawn.emit([p1, Point(120, p1.y)])
    scene.wire_drawn.emit([p2, Point(80, p2.y), Point(80, p1.y)])
    wt = _component("WIRE-J", "wire", cross_section_mm2=0.75)
    for w in _wires(win):
        wtq.set_wire_type(w.segment.connection_id, wt)
    (dot,) = [it for it in scene.items() if isinstance(it, JunctionItem)]
    win._replace_junction_with_splice(dot.junction_id)

    sp = next(it for it in scene.items() if isinstance(it, PlacementItem) and it.is_splice)
    assert (sp.pos().x(), sp.pos().y()) == (80, p1.y), "the splice sits where the junction was"
    assert not [it for it in scene.items() if isinstance(it, JunctionItem)], "the junction is gone"
    ports = spq.get_ports(sp.instance_id)
    assert len(ports) == 3, "the through-wire was split: three wire ends, three ports"
    assert {(p.x_offset_mm, p.y_offset_mm) for p in ports} == {(-3.0, 0.0), (3.0, 0.0), (0.0, 3.0)}
    nets = set(_nets_of_wires(win))
    assert len(_wires(win)) == 3 and len(nets) == 1, "one net through the splice"
    for w in _wires(win):
        c = wtq.get_wire_connection(w.segment.connection_id)
        assert c.wire_type_id == wt, "every part keeps its wire type"
        assert sp.instance_id in (c.from_instance_id, c.to_instance_id)
    info = spq.splice_info(sp.instance_id)
    assert (info.total_mm2, info.classification) == (2.25, spq.CLASS_CONSUMABLE)
    assert "TEE" not in {v.rule for v in nq.run_basic_drc(win.ids["A"])}



def test_junction_goes_when_a_wire_through_it_is_deleted(win):
    from app.canvas.items.junction_item import JunctionItem
    win._open_sheet(win.ids["A"])
    scene = win._scene
    p1 = _pin(win, win.ids["X1"], win.ids["pins"][0])
    p2 = _pin(win, win.ids["X1"], win.ids["pins"][1])
    scene.wire_drawn.emit([p1, Point(120, p1.y)])
    scene.wire_drawn.emit([p2, Point(80, p2.y), Point(80, p1.y)])
    assert len(nq.get_junctions(win.ids["A"])) == 1
    branch = next(w for w in _wires(win) if len(w.segment.points) == 3)
    win._delete_annotations([branch.segment_id], [], [])
    assert nq.get_junctions(win.ids["A"]) == [], "only one wire left through it"
    assert not [it for it in scene.items() if isinstance(it, JunctionItem)]


# ── Ports: rotate, jump, edit; wire type through ports ────────────────────────

from app.database import wire_type_queries as wtq  # noqa: E402


def _port_items(win):
    return [it for it in win._scene.items() if isinstance(it, SheetPortItem)]


def _wire_conn(win) -> int:
    (wire,) = _wires(win)
    return wire.segment.connection_id


def test_rotate_port_with_r_keeps_it_on_its_wire(win, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "CAN_H", 80, 60)
    (port,) = _port_items(win)
    port.setSelected(True)
    win._scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_R, Qt.KeyboardModifier.NoModifier))
    assert port.rotation() == 90.0 and (port.pos().x(), port.pos().y()) == (80, 60)
    assert _net_of(win) == "CAN_H", "still on its wire, still naming it"
    win._open_sheet(win.ids["A"])                   # saved
    (port,) = _port_items(win)
    assert port.rotation() == 90.0


def test_jump_to_matching_port(win, monkeypatch):
    _two_sheets_with_ports(win, monkeypatch)        # ends on sheet B
    (here,) = _port_items(win)
    (other, sheet_name), = nq.matching_ports(here.port_data)
    assert sheet_name == "Sheet A"
    win._scene.port_goto_requested.emit(other.sheet_id, other.id)
    assert win._current_sheet_id == win.ids["A"]
    (there,) = _port_items(win)
    assert there.isSelected() and there.port_data.id == other.id


def test_edit_port_by_double_click(win, monkeypatch):
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "CAN_H", 80, 60)
    seen = []

    def answer(dlg):
        seen.append((dlg._port_name.text(), dlg._direction.currentText()))
        dlg._port_name.setText("CAN_L")
        return 1
    monkeypatch.setattr(SheetPortDialog, "exec", answer)
    monkeypatch.setattr(SheetPortDialog, "port_name", property(lambda self: self._port_name.text().strip()))
    monkeypatch.setattr(SheetPortDialog, "net_name", property(lambda self: self._port_name.text().strip()))
    (port,) = _port_items(win)
    port.edit_requested.emit(port.port_data.id)     # what a double-click emits
    assert seen == [("CAN_H", "bidir")], "the dialog opens with the port's values"
    assert port.port_data.port_name == "CAN_L" and _net_of(win) == "CAN_L"


def _typed_wire(name, xs):
    from test_splices import _component
    return _component(name, "wire", cross_section_mm2=xs)


def test_wire_type_set_on_one_side_follows_through_the_port(win, monkeypatch):
    _two_sheets_with_ports(win, monkeypatch)
    conn_b = _wire_conn(win)
    win._open_sheet(win.ids["A"])
    conn_a = _wire_conn(win)
    wt = _typed_wire("WIRE-P1", 1.0)
    # Wire Type tool on sheet A
    win._start_wire_type_tool(wt)
    seg_a = _wires(win)[0].segment
    win._on_wire_type_clicked(seg_a.id, seg_a.points[0].x, seg_a.points[0].y)
    assert wtq.get_wire_connection(conn_a).wire_type_id == wt
    assert wtq.get_wire_connection(conn_b).wire_type_id == wt, "the wire on sheet B is the same wire"
    assert "joined through sheet ports" in win.statusBar().currentMessage()


def test_untyped_wire_inherits_when_the_port_joins_it(win, monkeypatch):
    wt = _typed_wire("WIRE-P2", 1.5)
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    wtq.set_wire_type(_wire_conn(win), wt)
    _place_port(win, monkeypatch, "FEED", 80, 60)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    conn_b = _wire_conn(win)
    assert wtq.get_wire_connection(conn_b).wire_type_id is None
    _place_port(win, monkeypatch, "FEED", 90, 70)  # joins it to the typed wire
    assert wtq.get_wire_connection(conn_b).wire_type_id == wt


def test_different_types_across_a_port_are_reported_not_overwritten(win, monkeypatch):
    a_type, b_type = _typed_wire("WIRE-PA", 1.0), _typed_wire("WIRE-PB", 2.5)
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    wtq.set_wire_type(_wire_conn(win), a_type)
    _place_port(win, monkeypatch, "FEED", 80, 60)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    conn_b = _wire_conn(win)
    wtq.set_wire_type(conn_b, b_type)
    _place_port(win, monkeypatch, "FEED", 90, 70)
    assert wtq.get_wire_connection(conn_b).wire_type_id == b_type, "not overwritten"
    msgs = [v.message for v in nq.run_basic_drc(win.ids["B"]) if v.rule == "PORT_WIRE_TYPE"]
    assert msgs and "WIRE-PA" in msgs[0] and "WIRE-PB" in msgs[0]


def test_strict_mode_does_not_force_a_type_onto_the_other_side(win, monkeypatch):
    """Under Strict, a partner the type would put in violation keeps its own (none)."""
    from app.database import component_queries as cq
    from app.models.component import Component, TerminalGroup, TerminalGroupEntry
    # Sheet B's connector only takes 0.5–1.0 mm² contacts; sheet A's has none.
    term = cq.create_component(Component(name="T-SMALL", component_type="terminal",
                                         attributes={}, pins=[], symbols=[]))
    group = cq.create_terminal_group(TerminalGroup(name="SMALL", entries=[TerminalGroupEntry(
        terminal_component_id=term, min_cross_section_mm2=0.5, max_cross_section_mm2=1.0)]))
    small_comp, small_pins = _connector("DT-SMALL", 2)
    cq.set_pins_terminal_group(small_pins, group)
    x3 = _place(small_comp, "X3", win.ids["B"], 20.0, 120.0)
    big = _typed_wire("WIRE-BIG", 2.5)
    db.set_project_setting("wire_enforcement", "off")      # draw and join freely first
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    conn_a = _wire_conn(win)
    _place_port(win, monkeypatch, "FEED", 80, 60)
    win._open_sheet(win.ids["B"])
    start = _pin(win, x3, small_pins[0])
    win._scene.wire_drawn.emit([start, Point(90, start.y), Point(90, 140)])
    conn_b = next(w.segment.connection_id for w in _wires(win))
    _place_port(win, monkeypatch, "FEED", 90, 140)
    db.set_project_setting("wire_enforcement", "strict")
    wtq.set_wire_type(conn_a, big)
    changed, skipped = nq.propagate_wire_type(conn_a)
    assert changed == [] and skipped, "2.5 mm² does not fit sheet B's 0.5–1.0 mm² contacts"
    assert wtq.get_wire_connection(conn_b).wire_type_id is None
    db.set_project_setting("wire_enforcement", "warn")
    changed, _skipped = nq.propagate_wire_type(conn_a)
    assert changed == [conn_b], "outside Strict it is set (and reported as a warning)"



def test_flip_ports_with_y_and_x(win, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "CAN_H", 80, 60)
    (port,) = _port_items(win)
    port.setSelected(True)

    def key(k):
        win._scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))
    key(Qt.Key.Key_Y)                       # horizontal port: left/right flip turns it round
    assert port.rotation() == 180.0
    key(Qt.Key.Key_X)                       # top/bottom flip of a horizontal arrow: no change
    assert port.rotation() == 180.0
    key(Qt.Key.Key_R)                       # now vertical (270°)
    key(Qt.Key.Key_X)                       # vertical: top/bottom flip turns it round
    assert port.rotation() == 90.0
    key(Qt.Key.Key_Y)
    assert port.rotation() == 90.0
    assert (port.pos().x(), port.pos().y()) == (80, 60) and _net_of(win) == "CAN_H"
    win._open_sheet(win.ids["A"])
    assert _port_items(win)[0].rotation() == 90.0, "saved"


# ── Renaming a net that runs through sheet ports (section 103) ────────────────

def _sheet_nets(sheet_id) -> set[str]:
    return {r["name"] for r in db.fetchall(
        "SELECT n.name FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
        "JOIN nets n ON n.id = wc.net_id WHERE ws.sheet_id = ?", (sheet_id,))}


def _ports(sheet_id):
    return [(p.port_name, p.net_name) for p in nq.get_sheet_ports_for_sheet(sheet_id)]


def _rename_by_wire_properties(win, monkeypatch, name):
    from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
    monkeypatch.setattr(WirePropertiesDialog, "exec",
                        lambda self: (self._net.setText(name), self._save(), self.result())[-1])
    (wire,) = _wires(win)
    win._edit_wire_properties(wire.segment_id)


def test_renaming_a_net_renames_it_through_its_ports_on_every_sheet(win, monkeypatch):
    _two_sheets_with_ports(win, monkeypatch)                 # B is open
    win._open_sheet(win.ids["A"])
    _rename_by_wire_properties(win, monkeypatch, "CAN_HIGH")
    assert _sheet_nets(win.ids["A"]) == {"CAN_HIGH"} and _sheet_nets(win.ids["B"]) == {"CAN_HIGH"}
    assert _ports(win.ids["A"]) == [("CAN_H", "CAN_HIGH")] == _ports(win.ids["B"]), \
        "the ports carry the new net on both sheets; their name is not the net's (§118)"
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    assert port.port_data.net_name == "CAN_HIGH", "the open sheet shows it"
    assert nq.port_joined_groups(), "the sheets are still joined"
    rules = {v.rule for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s])}
    assert not rules & {"PORT_UNMATCHED", "PORT_NET"}
    win._open_sheet(win.ids["B"])                            # and it stays so on B
    assert _net_of(win) == "CAN_HIGH"


def test_a_port_with_its_own_name_keeps_it(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "P7", 80.0, 60.0, net="FEED")
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, "P7", 90.0, 70.0, net="FEED")
    _rename_by_wire_properties(win, monkeypatch, "FEED_15")
    assert _ports(win.ids["A"]) == [("P7", "FEED_15")] == _ports(win.ids["B"])
    assert _sheet_nets(win.ids["A"]) == {"FEED_15"} == _sheet_nets(win.ids["B"])


def test_editing_a_label_renames_the_net_through_its_ports(win, monkeypatch):
    from app.canvas.items.net_label_item import NetLabelItem
    from app.models.net import NetLabelData
    _two_sheets_with_ports(win, monkeypatch)
    win._open_sheet(win.ids["A"])
    (wire,) = _wires(win)
    p = wire.segment.points[1]
    nq.create_net_label(NetLabelData(sheet_id=win.ids["A"], net_name="", x=p.x - 10, y=p.y))
    win._open_sheet(win.ids["A"])
    (label,) = [it for it in win._scene.items() if isinstance(it, NetLabelItem)]
    win._on_label_renamed(label.label_data.id, "CAN_HI")
    assert _sheet_nets(win.ids["A"]) == {"CAN_HI"} == _sheet_nets(win.ids["B"])
    assert _ports(win.ids["B"]) == [("CAN_H", "CAN_HI")]


def test_a_name_taken_on_another_sheet_asks_to_connect(win, monkeypatch):
    from app.windows import net_naming
    asked, answer = [], [net_naming.QMessageBox.StandardButton.No]
    monkeypatch.setattr(net_naming.QMessageBox, "question",
                        lambda _p, _t, text, *a, **k: asked.append(text) or answer[0])
    _two_sheets_with_ports(win, monkeypatch)                 # on B now
    win._scene.wire_drawn.emit([Point(20, 150), Point(80, 150)])
    from app.models.net import NetLabelData
    nq.create_net_label(NetLabelData(sheet_id=win.ids["B"], net_name="", x=50, y=150))
    win._open_sheet(win.ids["B"])
    taken = next(w for w in _wires(win) if w.segment.points[0] == Point(20, 150))
    nq.rename_net(taken.segment.net_id, "TAKEN")
    win._open_sheet(win.ids["A"])
    _rename_by_wire_properties(win, monkeypatch, "TAKEN")
    number = db.fetchone("SELECT number FROM sheets WHERE id = ?", (win.ids["B"],))["number"]
    assert asked == [f"TAKEN already exists (sheet {number}) — connect this wire to TAKEN?"]
    assert _sheet_nets(win.ids["A"]) == {"CAN_H"} and "CAN_H" in _sheet_nets(win.ids["B"]), "No: nothing changed"
    assert _ports(win.ids["B"]) == [("CAN_H", "CAN_H")]
    answer[0] = net_naming.QMessageBox.StandardButton.Yes
    _rename_by_wire_properties(win, monkeypatch, "TAKEN")
    assert _sheet_nets(win.ids["A"]) == {"TAKEN"} == _sheet_nets(win.ids["B"]), "Yes: one net, on both sheets"
    assert _ports(win.ids["A"]) == [("CAN_H", "TAKEN")] == _ports(win.ids["B"])


def test_an_automatic_name_is_renamed_on_its_own_sheet_only(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    before_b = _sheet_nets(win.ids["B"])
    win._open_sheet(win.ids["A"])
    _rename_by_wire_properties(win, monkeypatch, "LOCAL")
    assert _sheet_nets(win.ids["A"]) == {"LOCAL"} and _sheet_nets(win.ids["B"]) == before_b


def test_renaming_a_label_that_only_shows_the_net(win, monkeypatch):
    """A Wire Type label (no name of its own) asked for a new name: the net is renamed (reported)."""
    from app.canvas.items.net_label_item import NetLabelItem
    from app.models.net import NetLabelData
    _two_sheets_with_ports(win, monkeypatch)
    win._open_sheet(win.ids["A"])
    (wire,) = _wires(win)
    p = wire.segment.points[1]
    nq.create_net_label(NetLabelData(sheet_id=win.ids["A"], net_name="", x=p.x - 10, y=p.y))
    win._open_sheet(win.ids["A"])
    (label,) = [it for it in win._scene.items() if isinstance(it, NetLabelItem)]
    win._on_label_renamed(label.label_data.id, "CAN_X")
    assert _sheet_nets(win.ids["A"]) == {"CAN_X"} == _sheet_nets(win.ids["B"])
    assert _ports(win.ids["B"]) == [("CAN_H", "CAN_X")]
    (label,) = [it for it in win._scene.items() if isinstance(it, NetLabelItem)]
    assert label.label_data.net_name == "", "it still only shows its wire's net"


def _edit_port(win, monkeypatch, port_name, net_name):
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    monkeypatch.setattr(SheetPortDialog, "exec", lambda self: 1)
    monkeypatch.setattr(SheetPortDialog, "port_name", property(lambda self: port_name))
    monkeypatch.setattr(SheetPortDialog, "net_name", property(lambda self: net_name or port_name))
    monkeypatch.setattr(SheetPortDialog, "direction", property(lambda self: "bidir"))
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._edit_port(port.port_data.id)


def test_editing_a_ports_net_name_renames_the_net_on_both_sheets(win, monkeypatch):
    _two_sheets_with_ports(win, monkeypatch)
    win._open_sheet(win.ids["A"])
    _edit_port(win, monkeypatch, "CAN_H", "CAN_HIGH")         # the net changes, the port name stays
    assert _sheet_nets(win.ids["A"]) == {"CAN_HIGH"} == _sheet_nets(win.ids["B"])
    assert _ports(win.ids["A"]) == [("CAN_H", "CAN_HIGH")] == _ports(win.ids["B"])
    assert nq.port_joined_groups(), "still joined"


def test_renaming_a_port_called_after_its_net_renames_the_matching_port(win, monkeypatch):
    _two_sheets_with_ports(win, monkeypatch)
    win._open_sheet(win.ids["A"])
    _edit_port(win, monkeypatch, "CAN_HIGH", "")              # port and net, as before
    assert _ports(win.ids["A"]) == [("CAN_HIGH", "CAN_HIGH")] == _ports(win.ids["B"])
    assert _sheet_nets(win.ids["B"]) == {"CAN_HIGH"}
    rules = {v.rule for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s])}
    assert not rules & {"PORT_UNMATCHED", "PORT_NET"}


def test_a_rename_makes_disagreeing_names_one_again(win, monkeypatch):
    """Reported on the 7b demo as a label and a port disagreeing on one wire; labels no longer
    name nets (§126), so here two ports on one wire carry different nets."""
    from app.models.net import SheetPortData
    _two_sheets_with_ports(win, monkeypatch)                 # ports CAN_H on A and B
    win._open_sheet(win.ids["A"])
    (wire,) = _wires(win)
    p = wire.segment.points[1]
    nq.create_sheet_port(SheetPortData(sheet_id=win.ids["A"], port_name="P9", net_name="AAA_OTHER",
                                       x=p.x - 10, y=p.y))
    win._open_sheet(win.ids["A"])                            # A: two names, the first wins
    assert _sheet_nets(win.ids["A"]) == {"AAA_OTHER"} and _sheet_nets(win.ids["B"]) == {"CAN_H"}
    _rename_by_wire_properties(win, monkeypatch, "CAN_MAIN")
    assert _sheet_nets(win.ids["A"]) == {"CAN_MAIN"} == _sheet_nets(win.ids["B"])
    assert sorted(_ports(win.ids["A"])) == [("CAN_H", "CAN_MAIN"), ("P9", "CAN_MAIN")]
    assert _ports(win.ids["B"]) == [("CAN_H", "CAN_MAIN")]
    assert "different" not in win.statusBar().currentMessage()


# ── Renaming a port keeps it connected; Rename and Disconnect (section 104) ───

def _two_sheets_with_named_ports(win, monkeypatch, name="P7", net="FEED"):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, name, 80.0, 60.0, net=net)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, name, 90.0, 70.0, net=net)
    win._open_sheet(win.ids["A"])


def test_renaming_a_port_renames_its_matching_port(win, monkeypatch):
    _two_sheets_with_named_ports(win, monkeypatch)
    _edit_port(win, monkeypatch, "P8", "FEED")
    assert _ports(win.ids["A"]) == [("P8", "FEED")] == _ports(win.ids["B"])
    assert nq.port_joined_groups(), "still connected"
    assert "still connected" in win.statusBar().currentMessage()
    rules = {v.rule for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s])}
    assert not rules & {"PORT_UNMATCHED", "PORT_NET"}


def test_renaming_port_and_net_together_keeps_both_sheets_together(win, monkeypatch):
    _two_sheets_with_named_ports(win, monkeypatch)
    _edit_port(win, monkeypatch, "P9", "FEED_2")
    assert _ports(win.ids["A"]) == [("P9", "FEED_2")] == _ports(win.ids["B"])
    assert _sheet_nets(win.ids["A"]) == {"FEED_2"} == _sheet_nets(win.ids["B"])


def test_rename_and_disconnect_changes_only_this_port(win, monkeypatch):
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    _two_sheets_with_ports(win, monkeypatch)                 # CAN_H, the net follows the port name
    win._open_sheet(win.ids["A"])
    titles = []
    monkeypatch.setattr(SheetPortDialog, "exec", lambda self: titles.append(self.windowTitle()) or 1)
    monkeypatch.setattr(SheetPortDialog, "port_name", property(lambda self: "CAN_Z"))
    monkeypatch.setattr(SheetPortDialog, "net_name", property(lambda self: "CAN_Z"))
    monkeypatch.setattr(SheetPortDialog, "direction", property(lambda self: "bidir"))
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._scene.port_disconnect_requested.emit(port.port_data.id)    # right-click → Rename and Disconnect…
    assert "Disconnect" in titles[0]
    assert _ports(win.ids["A"]) == [("CAN_Z", "CAN_Z")] and _ports(win.ids["B"]) == [("CAN_H", "CAN_H")]
    assert _sheet_nets(win.ids["A"]) == {"CAN_Z"} and _sheet_nets(win.ids["B"]) == {"CAN_H"}
    assert not nq.port_joined_groups(), "disconnected"


def test_renaming_a_port_to_another_connections_name_is_refused(win, monkeypatch):
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    _two_sheets_with_named_ports(win, monkeypatch)
    win._open_sheet(win.ids["B"])
    _place_port(win, monkeypatch, "OTHER", 150.0, 150.0)
    win._open_sheet(win.ids["A"])
    monkeypatch.setattr(SheetPortDialog, "port_name", property(lambda self: "OTHER"))
    monkeypatch.setattr(SheetPortDialog, "net_name", property(lambda self: "FEED"))
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._edit_port(port.port_data.id)
    assert warned and "Rename and Disconnect" in warned[0]
    assert ("P7", "FEED") in _ports(win.ids["A"]) and ("P7", "FEED") in _ports(win.ids["B"])


def test_a_port_without_partners_renames_its_net_and_can_connect_by_name(win, monkeypatch):
    """Reported on the 7b demo: a lone port's rename must still rename its net everywhere."""
    from app.models.net import NetLabelData
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "LONE", 80.0, 60.0)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, "TARGET", 90.0, 70.0)
    (wire,) = _wires(win)
    p = wire.segment.points[1]
    nq.create_net_label(NetLabelData(sheet_id=win.ids["B"], net_name="TARGET", x=p.x - 10, y=p.y))
    win._open_sheet(win.ids["A"])
    _edit_port(win, monkeypatch, "TARGET", "")                # renamed to match B's port: connects
    assert _ports(win.ids["A"]) == [("TARGET", "TARGET")]
    assert nq.port_joined_groups(), "connected by its new name"
    assert _sheet_nets(win.ids["A"]) == {"TARGET"} == _sheet_nets(win.ids["B"])


def test_disconnected_parts_of_a_wire_get_their_own_ids(win, monkeypatch):
    """Found exporting the 7b demo: after Rename and Disconnect both former parts were W001."""
    from app.database.wires import ensure_wire_numbers, wire_label
    _two_sheets_with_named_ports(win, monkeypatch)                # one wire through port P7
    conns = [r["id"] for r in db.fetchall("SELECT id FROM wire_connections ORDER BY id")]
    numbers = ensure_wire_numbers()
    assert len({numbers[c] for c in conns}) == 1, "one physical wire, one ID"
    from app.windows.dialogs.net_label_dialog import SheetPortDialog as dialog
    monkeypatch.setattr(dialog, "exec", lambda self: 1)
    monkeypatch.setattr(dialog, "port_name", property(lambda self: "P9"))
    monkeypatch.setattr(dialog, "net_name", property(lambda self: "OTHER"))
    monkeypatch.setattr(dialog, "direction", property(lambda self: "bidir"))
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._edit_port(port.port_data.id, disconnect=True)
    numbers = ensure_wire_numbers()
    labels = [wire_label(numbers[c]) for c in conns]
    assert len(set(labels)) == 2, labels
    assert labels[0] == "W001", "the first part keeps its ID"


# ── Connecting ports takes the connection's net; the port drop-down (§115) ────

from app.windows.dialogs.net_label_dialog import SheetPortDialog as _PortDialog  # noqa: E402

# The dialog's own properties (the _place_port helper above replaces them in a test).
_REAL_PORT_PROPS = {k: _PortDialog.__dict__[k] for k in ("port_name", "net_name", "direction")}


def _real_port_dialog(monkeypatch, name, net=""):
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    for key, prop in _REAL_PORT_PROPS.items():
        monkeypatch.setattr(SheetPortDialog, key, prop)
    seen = {}

    def run(self):
        self._port_name.setText(name)
        self._net_name.setText(net)
        seen["choices"] = [self._port_combo.itemText(i) for i in range(self._port_combo.count())]
        seen["joins"] = self._joins.text()
        return 1
    monkeypatch.setattr(SheetPortDialog, "exec", run)
    return seen


def test_port_drop_down_lists_the_other_sheets_ports(win, monkeypatch):
    _two_sheets_with_named_ports(win, monkeypatch, name="P7", net="FEED")   # on A now
    win._open_sheet(win.ids["B"])
    seen = _real_port_dialog(monkeypatch, "P7")
    win._on_port_placed(150.0, 150.0)
    assert seen["choices"] == ["P7"] and "Connects to Sheet A" in seen["joins"] and "net FEED" in seen["joins"]
    seen = _real_port_dialog(monkeypatch, "NEW_ONE")
    win._on_port_placed(160.0, 160.0)
    assert "A new port" in seen["joins"]
    ports = {p.port_name: p.net_name for p in nq.get_sheet_ports_for_sheet(win.ids["B"])}
    assert ports["NEW_ONE"] == "", "a new port on no wire carries no net yet — never its name (§118)"


def test_connecting_a_port_by_name_takes_the_connections_net(win, monkeypatch):
    """Reported on the 8a demo: TO_Indicators matched by name, but its net stayed different."""
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "TO_IND", 80.0, 60.0, net="KL30_IND")
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_port(win, monkeypatch, "OTHER", 90.0, 70.0)                     # a port of its own
    _real_port_dialog(monkeypatch, "TO_IND")                               # renamed to match, net empty
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._edit_port(port.port_data.id)
    assert _ports(win.ids["B"]) == [("TO_IND", "KL30_IND")]
    assert _sheet_nets(win.ids["A"]) == {"KL30_IND"} == _sheet_nets(win.ids["B"])
    rules = {v.rule for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s])}
    assert "PORT_NET" not in rules


def test_ports_out_of_step_are_mended_from_either_side(win, monkeypatch):
    _two_sheets_with_named_ports(win, monkeypatch, name="TO_IND", net="KL30_IND")
    win._open_sheet(win.ids["B"])                                          # B's port names TO_IND
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    port.port_data.net_name = "TO_IND"
    nq.update_sheet_port(port.port_data)
    win._open_sheet(win.ids["B"])
    assert any(v.rule == "PORT_NET" for v in nq.run_basic_drc(win.ids["B"])), "the reported state"
    win._open_sheet(win.ids["A"])                                          # OK on A's port (typed net)
    _real_port_dialog(monkeypatch, "TO_IND", "KL30_IND")
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._edit_port(port.port_data.id)
    assert _ports(win.ids["B"]) == [("TO_IND", "KL30_IND")] and _sheet_nets(win.ids["B"]) == {"KL30_IND"}
    assert not any(v.rule == "PORT_NET" for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s]))


def test_a_new_matching_port_with_its_own_net_brings_the_others_along(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "LINK", 80.0, 60.0, net="OLD_NET")
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _real_port_dialog(monkeypatch, "LINK", "NEW_NET")
    win._on_port_placed(90.0, 70.0)
    assert _ports(win.ids["A"]) == [("LINK", "NEW_NET")]
    assert _sheet_nets(win.ids["A"]) == {"NEW_NET"} == _sheet_nets(win.ids["B"])


def test_moving_a_port_keeps_its_wire_id(win, monkeypatch):
    """Reported: dragging a port counted its wire's ID up (W061 → W071 …) (§116)."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from app.database.wires import ensure_wire_numbers
    _two_sheets_with_ports(win, monkeypatch)                     # one wire through CAN_H, B open
    win.resize(1200, 900)
    win.show()
    (wire,) = _wires(win)
    number = ensure_wire_numbers()[wire.segment.connection_id]
    counter = db.get_project_setting("next_wire_number")
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    view = win._canvas
    view.centerOn(port)
    vp = view.viewport()
    assert (port.port_data.x, port.port_data.y) == (90.0, 70.0)
    for _k in range(2):                  # off the wire's last leg: the old spot is off the wire

        start = view.mapFromScene(port.mapToScene(port.boundingRect().center()))
        QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        for j in range(1, 4):
            QTest.mouseMove(vp, start + QPoint(8 * j, -6 * j))
        QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(24, -18))
    assert (port.port_data.x, port.port_data.y) != (90.0, 70.0), "it moved"
    assert ensure_wire_numbers()[wire.segment.connection_id] == number
    assert db.get_project_setting("next_wire_number") == counter, "no IDs used up on the way"
    assert nq.port_joined_groups(), "still one wire through the ports"


def _drag(win, item, steps):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    view, vp = win._canvas, win._canvas.viewport()
    start = view.mapFromScene(item.pos())
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for step in steps:
        QTest.mouseMove(vp, start + step)
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + steps[-1])


def _on_grid(v, g):
    return abs(v / g - round(v / g)) < 1e-6


def test_a_dragged_port_snaps_to_the_connectors_grid(win, monkeypatch):
    """Requested: ports on the same grid as connectors (snap grid, design log §117)."""
    from PySide6.QtCore import QPoint
    _two_sheets_with_ports(win, monkeypatch)
    win.resize(1200, 900)
    win.show()
    win._scene.set_snap_grid(2.0)
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    win._canvas.centerOn(port)
    _drag(win, port, [QPoint(7, -5), QPoint(17, -13), QPoint(23, -19)])   # odd pixel steps
    x, y = port.port_data.x, port.port_data.y
    assert (x, y) != (90.0, 70.0) and _on_grid(x, 2.0) and _on_grid(y, 2.0), (x, y)
    (wire,) = _wires(win)
    end = wire.segment.points[-1]
    assert (end.x, end.y) == (x, y), "its wire end followed it onto the grid"
    stored = nq.get_sheet_ports_for_sheet(win.ids["B"])[0]
    assert (stored.x, stored.y) == (x, y)


def test_a_port_dropped_on_a_wire_goes_to_a_grid_point_along_it(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    (wire,) = _wires(win)
    a, b = wire.segment.points[-2], wire.segment.points[-1]
    assert a.y == b.y or a.x == b.x
    win._scene.set_snap_grid(2.0)
    # Near the middle of the wire's last leg, not near its end: lands on the leg, on the grid.
    mx, my = (a.x + b.x) / 2 + 0.3, (a.y + b.y) / 2 + 0.3
    _place_port(win, monkeypatch, "MID", mx, my)
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    x, y = port.port_data.x, port.port_data.y
    along = x if a.y == b.y else y
    assert _on_grid(along, 2.0), (x, y)
    assert abs((y if a.y == b.y else x) - (a.y if a.y == b.y else a.x)) < 1e-9, "still on the wire"
    assert _net_of(win) == "MID"


# ── A port carries its wire's net; its name never becomes a net (§118) ────────

def _place_bare_port(win, monkeypatch, name, x, y):
    """A port placed with the net field left empty (the real dialog's net value)."""
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    monkeypatch.setattr(SheetPortDialog, "exec", lambda self: (self._port_name.setText(name), 1)[-1])
    monkeypatch.setattr(SheetPortDialog, "net_name", _REAL_PORT_PROPS["net_name"])
    monkeypatch.setattr(SheetPortDialog, "port_name", _REAL_PORT_PROPS["port_name"])
    monkeypatch.setattr(SheetPortDialog, "direction", _REAL_PORT_PROPS["direction"])
    win._on_port_placed(x, y)


def _radar_on_a(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _rename_by_wire_properties(win, monkeypatch, "Left_Radar")


def test_a_port_takes_over_its_wires_net(win, monkeypatch):
    """Reported on Lighting: W080's net Left_Radar became PortRadar when the port was put on it."""
    _radar_on_a(win, monkeypatch)
    _place_bare_port(win, monkeypatch, "PortRadar", 80.8, 59.4)
    assert _ports(win.ids["A"]) == [("PortRadar", "Left_Radar")]
    assert _sheet_nets(win.ids["A"]) == {"Left_Radar"}
    # The matching port on another sheet, on a wire with an automatic net: that wire joins Left_Radar.
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _place_bare_port(win, monkeypatch, "PortRadar", 89.5, 70.6)
    assert _ports(win.ids["B"]) == [("PortRadar", "Left_Radar")]
    assert _sheet_nets(win.ids["B"]) == {"Left_Radar"} and _net_of(win) == "Left_Radar"
    assert nq.port_joined_groups(), "one wire through the ports"
    rules = {v.rule for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s])}
    assert not rules & {"PORT_NET", "PORT_UNMATCHED", "PORT_OPEN"}


def test_a_named_net_wins_over_an_automatic_one_from_either_side(win, monkeypatch):
    win._open_sheet(win.ids["B"])                                # B first: an automatic net only
    _wire_to(win, "X2", Point(90, 70))
    _place_bare_port(win, monkeypatch, "PortRadar", 89.5, 70.6)
    (_name, carried), = _ports(win.ids["B"])
    assert nq.is_automatic_net_name(carried), "it carries the wire's automatic net"
    _radar_on_a(win, monkeypatch)                                # then A, named Left_Radar
    _place_bare_port(win, monkeypatch, "PortRadar", 80.8, 59.4)
    assert _ports(win.ids["A"]) == [("PortRadar", "Left_Radar")] == _ports(win.ids["B"])
    assert _sheet_nets(win.ids["A"]) == {"Left_Radar"} == _sheet_nets(win.ids["B"])
    assert not any(v.rule == "PORT_NET" for s in ("A", "B") for v in nq.run_basic_drc(win.ids[s]))


def test_a_port_placed_first_takes_the_wire_drawn_to_it(win, monkeypatch):
    win._open_sheet(win.ids["A"])
    _place_bare_port(win, monkeypatch, "PortRadar", 80.0, 60.0)  # in empty space: no net yet
    assert _ports(win.ids["A"]) == [("PortRadar", "")]
    _wire_to(win, "X1", Point(80, 60))
    ((_name, carried),) = _ports(win.ids["A"])
    assert carried == _net_of(win) and carried != "PortRadar", "the wire's net, not the port name"


def test_two_real_net_names_meeting_at_ports_are_reported(win, monkeypatch):
    _radar_on_a(win, monkeypatch)
    _place_bare_port(win, monkeypatch, "PortRadar", 80.8, 59.4)
    win._open_sheet(win.ids["B"])
    _wire_to(win, "X2", Point(90, 70))
    _rename_by_wire_properties(win, monkeypatch, "Right_Radar")
    _place_bare_port(win, monkeypatch, "PortRadar", 89.5, 70.6)
    assert _sheet_nets(win.ids["B"]) == {"Right_Radar"}, "the wire keeps its net"
    assert _sheet_nets(win.ids["A"]) == {"Left_Radar"}, "and so does the other side"
    assert "carries net Right_Radar here but Left_Radar" in win.statusBar().currentMessage()
    assert any(v.rule == "PORT_NET" for v in nq.run_basic_drc(win.ids["B"]))


def test_migration_18_keeps_old_ports_nets(tmp_path):
    from app.database import migrations
    conn = sqlite3.connect(tmp_path / "old.db")
    conn.execute("CREATE TABLE net_labels (id INTEGER PRIMARY KEY, net_name TEXT)")
    conn.executemany("INSERT INTO net_labels (net_name) VALUES (?)",
                     [("PORT:bidir:CAN_H:",), ("PORT:in:LINK:KL30",), ("KL15",)])
    migrations._migrate_to_18(conn)
    assert [r[0] for r in conn.execute("SELECT net_name FROM net_labels ORDER BY id")] == \
        ["PORT:bidir:CAN_H:CAN_H", "PORT:in:LINK:KL30", "KL15"], "the net the port name gave before"


def _loose_wire_with_port(win, monkeypatch, name):
    """Sheet B: a wire on no pin (no net of its own) with a port on its end."""
    win._open_sheet(win.ids["B"])
    win._scene.wire_drawn.emit([Point(150, 150), Point(170, 150)])
    _place_bare_port(win, monkeypatch, name, 170.0, 150.0)


def _b_wire_net(win):
    (port,) = nq.get_sheet_ports_for_sheet(win.ids["B"])
    seg = next(s for s in nq.get_wire_segments_for_sheet(win.ids["B"]) if nq._on_polyline(s.points, port.x, port.y))
    return port.net_name, seg.net_name


def test_a_loose_wire_takes_the_net_through_its_port(win, monkeypatch):
    """Reported on the 8a demo: PortRadar's open-ended wire on Power & Signals got no Radar_KL30."""
    _radar_on_a(win, monkeypatch)
    _place_bare_port(win, monkeypatch, "PortRadar", 80.8, 59.4)
    _loose_wire_with_port(win, monkeypatch, "PortRadar")                 # placed second
    assert _b_wire_net(win) == ("Left_Radar", "Left_Radar")
    assert nq.port_joined_groups(), "one wire through the ports"


def test_a_loose_wire_placed_first_and_a_later_rename_reach_it(win, monkeypatch):
    _loose_wire_with_port(win, monkeypatch, "PortRadar")                 # no net anywhere yet
    assert _b_wire_net(win) == ("", "")
    _radar_on_a(win, monkeypatch)
    _place_bare_port(win, monkeypatch, "PortRadar", 80.8, 59.4)
    assert _b_wire_net(win) == ("Left_Radar", "Left_Radar"), "B need not be open"
    _rename_by_wire_properties(win, monkeypatch, "Radar_KL30")
    assert _b_wire_net(win) == ("Radar_KL30", "Radar_KL30")
    win._open_sheet(win.ids["B"])
    assert not any(v.rule.startswith("PORT") for v in nq.run_basic_drc(win.ids["B"]))


def test_a_port_with_a_net_of_its_own_passes_it_on(win, monkeypatch):
    """The demo's state: Lighting's port carried its net already (typed / an older file)."""
    _loose_wire_with_port(win, monkeypatch, "PortRadar")
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "PortRadar", 80.8, 59.4, net="Radar_KL30")   # typed
    assert _b_wire_net(win) == ("Radar_KL30", "Radar_KL30")


# ── The port's look: net above the wire, zones of the matching ports (§121) ───

def test_a_port_shows_the_zones_of_its_matching_ports(win, monkeypatch):
    from app.models.net import PORT_SHOWS_ZONE
    _two_sheets_with_ports(win, monkeypatch)                 # CAN_H at (80, 60) on A, (90, 70) on B
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]   # B's
    assert port.port_data.shows == PORT_SHOWS_ZONE, "a new port shows the zones"
    assert nq.get_sheet_ports_for_sheet(win.ids["B"])[0].shows == PORT_SHOWS_ZONE, "stored"
    assert port.references == [("1.B2", "Sheet A / B2")], "sheet number . zone (A4: 4 × 6 zones)"
    assert port.far_text() == ("1.B2", False)
    assert "→ Sheet A / B2" in port.toolTip()
    assert port.net_text() == "CAN_H"
    from app.models.net import PORT_SHOWS_NAME
    win._scene.set_port_shows(port, PORT_SHOWS_NAME)         # chosen per port
    assert port.far_text() == ("CAN_H", True), "its name, though it has a matching port"


def test_references_follow_moves_and_sheet_numbers(win, monkeypatch):
    from app.database import sheet_numbers as sn
    _two_sheets_with_ports(win, monkeypatch)
    win._open_sheet(win.ids["A"])
    (a_port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    a_port.setPos(QPointF(150.0, 250.0))                     # moved on A …
    win._on_port_moved(a_port.port_data.id, 150.0, 250.0)
    win._open_sheet(win.ids["B"])                            # … B's port says where it went
    (b_port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    assert b_port.far_text()[0] == "1.F3", "x 150: column 3 of 4 (zones 47.5 mm)"
    sn.set_sheet_number(win.ids["A"], "01_A1")
    win._on_sheet_numbers_changed()
    assert b_port.far_text()[0] == "01_A1.F3", "renumbering a sheet updates the open sheets"


def test_a_port_without_partner_or_set_to_its_name_shows_the_name(win, monkeypatch):
    from app.models.net import PORT_SHOWS_NAME
    win._open_sheet(win.ids["A"])
    _wire_to(win, "X1", Point(80, 60))
    _place_port(win, monkeypatch, "LONELY", 80.0, 60.0)
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    assert port.far_text() == ("LONELY", True), "no matching port: its name (drawn grey)"
    assert "No matching port" in port.toolTip()
    win._scene.set_port_shows(port, PORT_SHOWS_NAME)         # right-click → Show Port Name
    assert nq.get_sheet_ports_for_sheet(win.ids["A"])[0].shows == PORT_SHOWS_NAME


def test_the_net_name_sits_above_the_wire_and_stays_upright(qapp):
    from app.models.net import SheetPortData
    port = SheetPortItem(SheetPortData(id=1, port_name="P", net_name="KL30_Radar"))
    rect = port._net_rect()
    assert rect.right() < 0 and rect.bottom() < 0, "on the wire's side, above it"
    assert port._far_rect().left() > port._symbol_w(), "the far side text past the symbol"
    port.port_data.rotation = 180.0                          # wire from the right
    port.setRotation(180.0)
    rect = port._net_rect()
    assert rect.right() < 0 and rect.top() > 0, "below the axis: above the wire once turned"
    top = port.mapToScene(rect.topLeft()).y()
    assert port.mapToScene(rect.bottomRight()).y() < 0.01 and top < 0, "in the scene: above the wire"


def test_port_dialog_shows_choice(qapp):
    from app.models.net import PORT_SHOWS_NAME, PORT_SHOWS_ZONE
    from app.windows.dialogs.net_label_dialog import SheetPortDialog
    dlg = SheetPortDialog()
    assert dlg.shows == PORT_SHOWS_ZONE
    dlg.set_values("P", "N", "in", PORT_SHOWS_NAME)
    assert dlg.shows == PORT_SHOWS_NAME


def test_migration_20_keeps_old_ports_showing_their_names(tmp_path):
    from app.database import migrations
    conn = sqlite3.connect(tmp_path / "old.db")
    conn.execute("CREATE TABLE net_labels (id INTEGER PRIMARY KEY, net_name TEXT)")
    conn.execute("INSERT INTO net_labels (net_name) VALUES ('PORT:bidir:CAN_H:CAN_H')")
    migrations._migrate_to_20(conn)
    assert conn.execute("SELECT port_shows FROM net_labels").fetchone()[0] == "name"


def test_selected_ports_switched_together(win, monkeypatch):
    """Requested: switch zones / names on the selected ports at once (§122)."""
    from app.models.net import PORT_SHOWS_NAME, PORT_SHOWS_ZONE
    win._open_sheet(win.ids["A"])
    for k, name in enumerate(("P1", "P2", "P3")):
        _place_port(win, monkeypatch, name, 120.0, 100.0 + 10 * k)
    ports = sorted((it for it in win._scene.items() if isinstance(it, SheetPortItem)),
                   key=lambda it: it.port_data.port_name)
    win._scene.set_port_shows(ports[0], PORT_SHOWS_NAME)       # P1 on its own first
    said = []
    win._scene.status_message.connect(said.append)
    assert win._scene.set_ports_shows(ports[:2], PORT_SHOWS_NAME) == 1, "one already showed its name"
    assert said and said[-1] == "1 of 2 ports now show their port names."
    stored = {p.port_name: p.shows for p in nq.get_sheet_ports_for_sheet(win.ids["A"])}
    assert stored == {"P1": PORT_SHOWS_NAME, "P2": PORT_SHOWS_NAME, "P3": PORT_SHOWS_ZONE}


def test_a_port_on_no_wire_marks_its_connection_point(win, monkeypatch):
    """Requested: lone in / out ports looked the same; the wire's end is marked (§122)."""
    win._open_sheet(win.ids["A"])
    _place_port(win, monkeypatch, "LONE", 80.0, 60.0)          # in empty space
    (port,) = [it for it in win._scene.items() if isinstance(it, SheetPortItem)]
    assert not port.on_wire and port.boundingRect().left() < -0.5, "the circle, at the wire's side"
    _wire_to(win, "X1", Point(80, 60))                          # a wire drawn to it
    assert port.on_wire


def test_separate_from_net_stops_at_a_sheet_port(win, monkeypatch):
    """§126: a piece continuing through a sheet port is not split off; another piece is."""
    from app.models.net import NetLabelData
    _two_sheets_with_ports(win, monkeypatch)
    win._open_sheet(win.ids["A"])
    win._scene.wire_drawn.emit([Point(20, 150), Point(80, 150)])
    nq.create_net_label(NetLabelData(sheet_id=win.ids["A"], net_name="", x=50, y=150))
    win._open_sheet(win.ids["A"])                            # the label gives it a net to show
    loose = next(w for w in _wires(win) if w.segment.points[0] == Point(20, 150))
    nq.rename_net(loose.segment.net_id, "CAN_H", join=True)
    win._open_sheet(win.ids["A"])
    ported = next(w for w in _wires(win) if w.segment.points[0] != Point(20, 150))
    assert len(nq.net_pieces(ported.segment.net_id)) == 2
    win._separate_from_net(ported.segment_id)
    assert "continues through a sheet port" in win.statusBar().currentMessage()
    assert _sheet_nets(win.ids["A"]) == {"CAN_H"}
    win._separate_from_net(loose.segment_id)
    assert _sheet_nets(win.ids["A"]) - {"CAN_H"} and _sheet_nets(win.ids["B"]) == {"CAN_H"}
    assert _ports(win.ids["A"]) == [("CAN_H", "CAN_H")], "the port keeps its net"
