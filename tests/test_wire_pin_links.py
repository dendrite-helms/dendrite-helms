# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Wire ends attached to component pins on the canvas: snapping while drawing,
the resulting wire_connection, wires following moved / rotated components,
and coming loose when a placement is deleted. Driven through the real
MainWindow and SheetScene, headless.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from app.canvas.items.placement_item import PlacementItem
from app.canvas.items.wire_item import WireItem
from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db
from app.models.component import (
    Component, ComponentPin, TerminalGroup, TerminalGroupEntry,
)
from app.models.instance import InstanceData, PlacementData
from app.models.net import Point
from app.models.project import project
from app.utils.wire_geometry import move_end, simplify


# ── Pure geometry ─────────────────────────────────────────────────────────────

def _orthogonal(points):
    return all(
        abs(a.x - b.x) < 1e-6 or abs(a.y - b.y) < 1e-6
        for a, b in zip(points, points[1:])
    )


def test_move_end_slides_last_corner():
    pts = [Point(0, 0), Point(10, 0), Point(10, 20), Point(30, 20)]
    out = move_end(pts, at_start=False, new_end=Point(40, 25))
    assert out == [Point(0, 0), Point(10, 0), Point(10, 25), Point(40, 25)]


def test_move_end_straight_wire_becomes_z():
    out = move_end([Point(0, 0), Point(20, 0)], at_start=False, new_end=Point(30, 10))
    assert out[0] == Point(0, 0) and out[-1] == Point(30, 10)
    assert _orthogonal(out)
    assert out[1].y == 0 and out[-2].y == 10   # leaves and arrives horizontally


def test_move_end_at_start_keeps_far_end():
    pts = [Point(0, 0), Point(0, 10), Point(20, 10)]
    out = move_end(pts, at_start=True, new_end=Point(5, -5))
    assert out[0] == Point(5, -5) and out[-1] == Point(20, 10)
    assert _orthogonal(out)


def test_move_end_aligned_straight_wire_stays_straight():
    out = move_end([Point(0, 0), Point(20, 0)], at_start=False, new_end=Point(35, 0))
    assert out == [Point(0, 0), Point(35, 0)]


def test_simplify_removes_collinear_and_duplicate_points():
    pts = [Point(0, 0), Point(5, 0), Point(5, 0), Point(10, 0), Point(10, 5)]
    assert simplify(pts) == [Point(0, 0), Point(10, 0), Point(10, 5)]


# ── Canvas integration ────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication(sys.argv)


def _connector(name: str, n_pins: int) -> tuple[int, list[int]]:
    cid = cq.create_component(Component(
        id=None, name=name, component_type="connector", sub_type=None,
        manufacturer="", part_number=name, description="",
        attributes={}, pins=[], symbols=[],
    ))
    pin_ids = [
        cq.create_pin(ComponentPin(id=None, component_id=cid, pin_number=str(i + 1),
                                   pin_name="", gender="female"))
        for i in range(n_pins)
    ]
    return cid, pin_ids


def _place(component_id: int, designation: str, sheet_id: int, x: float, y: float) -> int:
    inst_id = iq.create_instance(InstanceData(component_id=component_id, designation=designation))
    iq.create_placement(PlacementData(instance_id=inst_id, sheet_id=sheet_id,
                                      x_mm=x, y_mm=y, is_main=True))
    return inst_id


@pytest.fixture
def win(qapp, tmp_path):
    from app.windows.main_window import MainWindow
    project.new_project(tmp_path / "links.dhelms", "Links")
    sheet_id = project.create_sheet("Sheet 1", "logical", "A4", 210, 297)
    x_comp, x_pins = _connector("DT04-2P", 2)
    y_comp, y_pins = _connector("DT06-2S", 2)
    x1 = _place(x_comp, "X1", sheet_id, 20.0, 40.0)
    x2 = _place(y_comp, "X2", sheet_id, 100.0, 40.0)
    w = MainWindow()
    w._on_project_opened()
    w._open_sheet(sheet_id)
    w.ids = {"sheet": sheet_id, "X1": x1, "X2": x2,
             "X1_pins": x_pins, "X2_pins": y_pins, "X1_comp": x_comp}
    yield w
    if project.is_open:
        project.close_project()   # before close(), so closeEvent has no dialog to show
    w.close()


def _pin(win, inst_id, pin_id) -> Point:
    for h in win._scene.pin_hits():
        if (h.instance_id, h.pin_id) == (inst_id, pin_id):
            return Point(h.x, h.y)
    raise AssertionError("pin not on scene")


def _placement_item(win, inst_id) -> PlacementItem:
    return next(it for it in win._scene.items()
                if isinstance(it, PlacementItem) and it.instance_id == inst_id)


def _wires(win) -> list[WireItem]:
    return [it for it in win._scene.items() if isinstance(it, WireItem)]


def _draw(win, a: Point, b: Point) -> None:
    """Draw an L-shaped wire from a to b through the real scene signal."""
    win._scene.wire_drawn.emit([a, Point(b.x, a.y), b] if a.y != b.y else [a, b])


def _connect_x1_x2(win):
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    b = _pin(win, win.ids["X2"], win.ids["X2_pins"][1])
    _draw(win, a, b)
    (wire,) = _wires(win)
    return wire, wtq.get_wire_connection(wire.segment.connection_id)


def test_wire_tool_snaps_to_pin_and_finishes_there(win):
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    target = _pin(win, win.ids["X2"], win.ids["X2_pins"][0])

    assert tool.on_mouse_press(QPointF(60.0, 20.0), scene.snap_grid_mm) is None
    pts = tool.on_mouse_press(QPointF(target.x + 1.2, target.y - 0.9), scene.snap_grid_mm)
    assert pts is not None, "a click near a pin should end the wire there"
    assert pts[-1] == target
    assert tool.is_active, "the tool stays ready for the next wire"
    assert _orthogonal(pts)


def test_wire_between_pins_creates_connection(win):
    wire, conn = _connect_x1_x2(win)
    assert conn is not None
    assert (conn.from_instance_id, conn.from_pin_id) == (win.ids["X1"], win.ids["X1_pins"][0])
    assert (conn.to_instance_id, conn.to_pin_id) == (win.ids["X2"], win.ids["X2_pins"][1])
    net = db.fetchone("SELECT name, sheet_id FROM nets WHERE id = ?", (conn.net_id,))
    assert net["name"] == "Net1" and net["sheet_id"] == win.ids["sheet"]


def test_wire_with_free_end_links_only_pinned_end(win):
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][1])
    _draw(win, a, Point(60.0, 80.0))
    (wire,) = _wires(win)
    conn = wtq.get_wire_connection(wire.segment.connection_id)
    assert conn.from_pin_id == win.ids["X1_pins"][1]
    assert conn.to_pin_id is None and conn.to_instance_id is None


def test_wire_touching_no_pin_creates_no_connection(win):
    _draw(win, Point(10.0, 150.0), Point(50.0, 170.0))
    (wire,) = _wires(win)
    assert wire.segment.connection_id == 0
    assert db.fetchone("SELECT COUNT(*) AS c FROM wire_connections")["c"] == 0


def test_second_wire_on_same_pin_is_separate(win):
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    _draw(win, a, Point(60.0, 120.0))
    _draw(win, a, Point(60.0, 140.0))
    wires = _wires(win)
    assert len(wires) == 2
    conns = {w.segment.connection_id for w in wires}
    assert len(conns) == 2 and 0 not in conns


def test_wire_follows_moved_component(win):
    wire, _ = _connect_x1_x2(win)
    item = _placement_item(win, win.ids["X2"])
    item.setPos(QPointF(130.0, 70.0))
    item.move_finished.emit(item.placement_id, 130.0, 70.0)

    new_pin = _pin(win, win.ids["X2"], win.ids["X2_pins"][1])
    pts = wire.segment.points
    assert pts[-1] == new_pin
    assert pts[0] == _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    assert _orthogonal(pts)
    # persisted, and still attached
    (stored,) = nq.get_wire_segments_for_sheet(win.ids["sheet"])
    assert stored.points == pts
    conn = wtq.get_wire_connection(stored.connection_id)
    assert conn.to_pin_id == win.ids["X2_pins"][1]


def test_wire_follows_rotated_and_mirrored_component(win):
    from PySide6.QtCore import Qt
    wire, _ = _connect_x1_x2(win)
    item = _placement_item(win, win.ids["X1"])
    win._scene.clearSelection()
    item.setSelected(True)
    for key in (Qt.Key.Key_R, Qt.Key.Key_Y):
        assert win._scene._handle_transform_key(key)
        pts = wire.segment.points
        assert pts[0] == _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
        assert _orthogonal(pts)
    conn = wtq.get_wire_connection(wire.segment.connection_id)
    assert conn.from_pin_id == win.ids["X1_pins"][0]


def test_multi_selection_move_saves_every_placement(win):
    x1, x2 = _placement_item(win, win.ids["X1"]), _placement_item(win, win.ids["X2"])
    x1.setSelected(True)
    x2.setSelected(True)
    x1.setPos(QPointF(30.0, 50.0))
    x2.setPos(QPointF(110.0, 50.0))
    x2.move_finished.emit(x2.placement_id, 110.0, 50.0)   # only the grabbed one reports
    stored = {p.instance_id: (p.x_mm, p.y_mm)
              for p in iq.get_placements_for_sheet(win.ids["sheet"])}
    assert stored[win.ids["X1"]] == (30.0, 50.0)
    assert stored[win.ids["X2"]] == (110.0, 50.0)


def test_deleting_placement_frees_wire_end(win):
    wire, _ = _connect_x1_x2(win)
    item = _placement_item(win, win.ids["X2"])
    win._delete_placements([item.placement_id])
    assert len(_wires(win)) == 1, "the wire itself stays"
    conn = wtq.get_wire_connection(wire.segment.connection_id)
    assert conn.to_pin_id is None and conn.to_instance_id is None
    assert conn.from_pin_id == win.ids["X1_pins"][0]


def test_moved_end_clears_manual_override_and_reassigns(win):
    # Terminal group on every X1 pin, so both X1 pins resolve automatically.
    term = cq.create_component(Component(
        id=None, name="TERM-A", component_type="terminal", sub_type=None,
        manufacturer="", part_number="", description="", attributes={}, pins=[], symbols=[],
    ))
    special = cq.create_component(Component(
        id=None, name="TERM-SPECIAL", component_type="terminal", sub_type=None,
        manufacturer="", part_number="", description="", attributes={}, pins=[], symbols=[],
    ))
    group = cq.create_terminal_group(TerminalGroup(
        id=None, name="G", description=None, connector_family_ref=None,
        cavity_plug_part_num=None, seals=[],
        entries=[TerminalGroupEntry(id=None, group_id=None, terminal_component_id=term,
                                    terminal_name="", min_cross_section_mm2=0.5,
                                    max_cross_section_mm2=2.5)],
    ))
    cq.set_pins_terminal_group(win.ids["X1_pins"], group)
    wire_type = cq.create_component(Component(
        id=None, name="WIRE-1.5", component_type="wire", sub_type=None,
        manufacturer="", part_number="", description="",
        attributes={"cross_section_mm2": 1.5}, pins=[], symbols=[],
    ))

    wire, conn = _connect_x1_x2(win)
    wtq.set_wire_type(conn.id, wire_type)
    wtq.set_terminal_override(conn.id, "from", special)

    # Re-route the X1 end onto X1 pin 2.
    seg = wire.segment
    seg.points = move_end(seg.points, True, _pin(win, win.ids["X1"], win.ids["X1_pins"][1]))
    nq.update_wire_segment_points(seg.id, seg.points)
    from app.canvas.wire_links import sync_wire_links
    sync_wire_links(win._scene)

    conn = wtq.get_wire_connection(conn.id)
    assert conn.from_pin_id == win.ids["X1_pins"][1]
    assert (conn.from_terminal_id, conn.from_terminal_source) == (term, "auto")
    log = wtq.get_terminal_assignment_log(conn.id)
    assert log[-1]["old_terminal_id"] == special and log[-1]["new_terminal_id"] == term


def test_reversed_ends_keep_their_terminal_data(win):
    wire, conn = _connect_x1_x2(win)
    special = cq.create_component(Component(
        id=None, name="TERM-X", component_type="terminal", sub_type=None,
        manufacturer="", part_number="", description="", attributes={}, pins=[], symbols=[],
    ))
    wtq.set_terminal_override(conn.id, "from", special)
    out = wtq.link_segment_to_pins(
        wire.segment_id,
        (conn.to_instance_id, conn.to_pin_id),
        (conn.from_instance_id, conn.from_pin_id),
    )
    assert (out.to_terminal_id, out.to_terminal_source) == (special, "manual")
    assert out.to_pin_id == win.ids["X1_pins"][0]
    assert out.from_terminal_source == "none"


def test_bridging_merge_keeps_second_wires_connection(win):
    sheet = win.ids["sheet"]
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    # Wire 1: free on both ends. Wire 2: from a pin to free space.
    _draw(win, Point(40.0, 150.0), Point(60.0, 150.0))
    _draw(win, a, Point(a.x, 120.0))
    conn_b = next(w.segment.connection_id for w in _wires(win) if w.segment.connection_id)
    # Bridge wire 1's end to wire 2's free end.
    _draw(win, Point(60.0, 150.0), Point(a.x, 120.0))
    segs = nq.get_wire_segments_for_sheet(sheet)
    assert len(segs) == 1
    assert segs[0].connection_id == conn_b
    assert db.fetchone("SELECT COUNT(*) AS c FROM wire_connections")["c"] == 1



def test_clicked_legs_stay_drawn_while_drawing(win):
    """Each click keeps the dotted path up to it; the wire continues from there."""
    from PySide6.QtWidgets import QGraphicsLineItem
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool

    def dotted():
        return {(round(it.line().x1(), 3), round(it.line().y1(), 3),
                 round(it.line().x2(), 3), round(it.line().y2(), 3))
                for it in scene.items() if isinstance(it, QGraphicsLineItem)}

    tool.on_mouse_press(QPointF(60.0, 120.0), scene.snap_grid_mm)
    tool.on_mouse_press(QPointF(80.0, 140.0), scene.snap_grid_mm)    # corner at (80, 120)
    tool.on_mouse_move(QPointF(100.0, 150.0), scene.snap_grid_mm)
    lines = dotted()
    assert (60.0, 120.0, 80.0, 120.0) in lines and (80.0, 120.0, 80.0, 140.0) in lines, \
        "the clicked legs are still shown"
    assert any(l[:2] == (80.0, 140.0) for l in lines), "and the leg to the cursor"
    tool.on_mouse_press(QPointF(100.0, 160.0), scene.snap_grid_mm)
    tool.on_mouse_move(QPointF(120.0, 160.0), scene.snap_grid_mm)
    assert {(60.0, 120.0, 80.0, 120.0), (80.0, 140.0, 100.0, 140.0)} <= dotted()
    pts = tool.on_mouse_double_click(QPointF(120.0, 160.0), scene.snap_grid_mm)
    assert pts[0] == Point(60.0, 120.0) and pts[-1] == Point(120.0, 160.0), "one wire, start to end"
    assert dotted() == set(), "preview gone once finished"



# ── Angled legs with Shift (5° steps) ─────────────────────────────────────────

import math  # noqa: E402

from app.utils.wire_geometry import angle_snap  # noqa: E402


def test_angle_snap_diagonal_ends_on_a_grid_corner():
    """A 45° diagonal through a 4×4 mm square ends exactly on its corner."""
    end, deg, length = angle_snap(Point(10, 20), Point(14.3, 15.8), 2.0)
    assert (deg, end) == (45.0, Point(14.0, 16.0))
    assert length == pytest.approx(4 * math.sqrt(2))
    end, _deg, _len = angle_snap(Point(10, 20), Point(12.3, 17.8), 2.0)   # 44°, nearer 2×2
    assert end == Point(12.0, 18.0)


def test_angle_snap_other_angles_end_on_a_grid_line():
    end, deg, _length = angle_snap(Point(0, 0), Point(9.0, -5.0), 2.0)    # 30°
    assert deg == 30.0
    on_x = abs(end.x / 2 - round(end.x / 2)) < 1e-9
    on_y = abs(end.y / 2 - round(end.y / 2)) < 1e-9
    assert on_x or on_y, "on the edge of a grid square"


def test_angle_snap_to_5_degrees():
    end, deg, length = angle_snap(Point(0, 0), Point(10, -3.5), 0.5)   # ~19.3° up-right
    assert deg == 20.0
    # Ends where the 20° line crosses a grid line nearest the cursor: x = 10.
    assert end.x == 10.0 and end.y == pytest.approx(-10.0 * math.tan(math.radians(20)), abs=1e-5)
    assert length == pytest.approx(10.0 / math.cos(math.radians(20)), abs=1e-5)
    assert end.y < 0, "screen y points down"
    assert angle_snap(Point(0, 0), Point(-10, 0.2))[1] == 180.0
    assert angle_snap(Point(0, 0), Point(0, 10))[1] == 270.0


def test_simplify_merges_angled_straight_runs():
    pts = [Point(0, 0), Point(3, 4), Point(6, 8), Point(6, 20)]
    assert simplify(pts) == [Point(0, 0), Point(6, 8), Point(6, 20)]
    zigzag = [Point(0, 0), Point(3, 4), Point(0, 8)]
    assert simplify(zigzag) == zigzag


def test_move_end_stretches_an_angled_leg():
    pts = [Point(0, 0), Point(10, 0), Point(20, 10)]          # last leg at 45°
    assert move_end(pts, at_start=False, new_end=Point(25, 12)) == \
        [Point(0, 0), Point(10, 0), Point(25, 12)], "no corner added"


def test_shift_option_draws_a_5_degree_leg(win):
    from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsSimpleTextItem
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_press(QPointF(60.0, 120.0), scene.snap_grid_mm)
    tool.on_mouse_move(QPointF(80.0, 113.0), scene.snap_grid_mm, angle="step")   # ~19° up
    lines = [it for it in scene.items() if isinstance(it, QGraphicsLineItem)]
    assert len(lines) == 1, "one straight leg, no corner"
    readout = [it.text() for it in scene.items() if isinstance(it, QGraphicsSimpleTextItem)]
    assert readout == ["20°  ·  21.3 mm"]
    tool.on_mouse_press(QPointF(80.0, 113.0), scene.snap_grid_mm, angle="step")
    tool.on_mouse_move(QPointF(100.0, 140.0), scene.snap_grid_mm)              # keys released
    assert not [it for it in scene.items() if isinstance(it, QGraphicsSimpleTextItem)]
    pts = tool.on_mouse_double_click(QPointF(100.0, 140.0), scene.snap_grid_mm)
    a, b = pts[0], pts[1]
    assert a == Point(60.0, 120.0)
    import math
    assert math.degrees(math.atan2(-(b.y - a.y), b.x - a.x)) == pytest.approx(20.0)
    assert pts[-1] == Point(100.0, 140.0) and len(pts) == 4, "then orthogonal again, with a corner"


def test_shift_click_through_the_view_and_pin_still_wins(win):
    from PySide6.QtGui import QTransform
    from PySide6.QtTest import QTest
    from app.canvas.sheet_scene import SceneMode
    from PySide6.QtCore import Qt
    view = win._canvas
    view.resize(900, 700)
    view.show()
    view.setTransform(QTransform.fromScale(6, 6))
    view.centerOn(QPointF(60, 60))
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    start = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    target = _pin(win, win.ids["X2"], win.ids["X2_pins"][0])
    vp = view.viewport()
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     view.mapFromScene(QPointF(start.x, start.y)))
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.AltModifier,
                     view.mapFromScene(QPointF(start.x + 20, start.y + 9)))
    pts = scene._wire_tool._points
    assert len(pts) == 2, "Shift+Option-click adds one angled leg, no corner"
    import math
    deg = math.degrees(math.atan2(-(pts[1].y - pts[0].y), pts[1].x - pts[0].x)) % 360
    assert deg % 5 == pytest.approx(0, abs=1e-6) or deg % 5 == pytest.approx(5, abs=1e-6)
    # A Shift-click near a pin ends exactly on the pin.
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                     view.mapFromScene(QPointF(target.x + 1.0, target.y - 0.8)))
    wires = _wires(win)
    assert wires and wires[-1].segment.points[-1] == target


def test_tab_toggles_corner_but_shift_does_not(win):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    mode = tool._mode
    scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Shift, Qt.KeyboardModifier.ShiftModifier))
    assert tool._mode == mode and tool._angle_mode
    scene.keyReleaseEvent(QKeyEvent(QKeyEvent.Type.KeyRelease, Qt.Key.Key_Shift, Qt.KeyboardModifier.NoModifier))
    assert not tool._angle_mode
    assert tool.on_key_press(Qt.Key.Key_Shift) is False and tool._mode == mode, \
        "the tool itself does not treat Shift as the corner toggle"
    scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier))
    assert tool._mode != mode



# ── Snapping to loose wire ends ───────────────────────────────────────────────

def _loose_wire(win) -> Point:
    """A wire from X1 pin 1 to a free point; returns its loose end."""
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    end = Point(60.0, 80.0)
    _draw(win, a, end)
    return end


def test_wire_tool_snaps_to_a_loose_wire_end(win):
    from PySide6.QtWidgets import QGraphicsRectItem
    from app.canvas.sheet_scene import SceneMode
    end = _loose_wire(win)
    scene = win._scene
    assert scene.snap_wire_ends
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_move(QPointF(61.2, 79.1), scene.snap_grid_mm)
    marks = [it for it in scene.items() if isinstance(it, QGraphicsRectItem)]
    assert len(marks) == 1 and marks[0].rect().center() == QPointF(end.x, end.y), "orange square on the end"
    tool.on_mouse_press(QPointF(61.2, 79.1), scene.snap_grid_mm)      # start ON the loose end
    assert tool._points[0] == end
    target = _pin(win, win.ids["X2"], win.ids["X2_pins"][0])
    pts = tool.on_mouse_press(QPointF(target.x, target.y), scene.snap_grid_mm)
    scene.wire_drawn.emit(pts)
    wires = _wires(win)
    assert len(wires) == 1, "continued the same wire"
    conn = wtq.get_wire_connection(wires[0].segment.connection_id)
    assert {conn.from_instance_id, conn.to_instance_id} == {win.ids["X1"], win.ids["X2"]}


def test_clicking_a_wire_end_finishes_and_joins(win):
    from app.canvas.sheet_scene import SceneMode
    end = _loose_wire(win)
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    start = _pin(win, win.ids["X2"], win.ids["X2_pins"][1])
    tool.on_mouse_press(QPointF(start.x, start.y), scene.snap_grid_mm)
    pts = tool.on_mouse_press(QPointF(end.x + 0.8, end.y - 1.1), scene.snap_grid_mm)
    assert pts is not None and pts[-1] == end, "a click on a wire end finishes the wire there"
    scene.wire_drawn.emit(pts)
    assert len(_wires(win)) == 1


def test_wire_end_snapping_can_be_switched_off(win):
    from app.canvas.sheet_scene import SceneMode
    _loose_wire(win)
    win._toggle_wire_end_snap(False)
    try:
        scene = win._scene
        assert not scene.snap_wire_ends
        scene.set_mode(SceneMode.WIRE)
        tool = scene._wire_tool
        tool.on_mouse_press(QPointF(61.2, 79.1), scene.snap_grid_mm)
        assert tool._points[0] == Point(61.0, 79.0), "grid, not the wire end"
        pts = tool.on_mouse_double_click(QPointF(90.0, 79.0), scene.snap_grid_mm)
        scene.wire_drawn.emit(pts)
        assert len(_wires(win)) == 2, "a near miss is not joined when snapping is off"
    finally:
        win._toggle_wire_end_snap(True)   # the preference is stored in QSettings


# ── Deleting single legs of a wire ────────────────────────────────────────────

def _five_leg_wire(win):
    """X1 pin 1 → five orthogonal legs → X2 pin 2, typed 1.0 mm²."""
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    b = _pin(win, win.ids["X2"], win.ids["X2_pins"][1])
    pts = [a, Point(50, a.y), Point(50, a.y + 20), Point(70, a.y + 20), Point(70, b.y), b]
    win._scene.wire_drawn.emit(pts)
    (wire,) = _wires(win)
    wt = next((c.id for c in cq.get_all_components("wire") if c.name == "WIRE-LEG"), None) or \
        cq.create_component(Component(id=None, name="WIRE-LEG", component_type="wire", sub_type=None,
                                      manufacturer="", part_number="", description="",
                                      attributes={"cross_section_mm2": 1.0}, pins=[], symbols=[]))
    wtq.set_wire_type(wire.segment.connection_id, wt)
    return wire, wt, pts


def _click_scene(win, pt: QPointF, button=None):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTransform
    from PySide6.QtTest import QTest
    view = win._canvas
    view.resize(900, 700)
    view.show()
    view.setTransform(QTransform.fromScale(6, 6))
    view.centerOn(pt)
    QTest.mouseClick(view.viewport(), button or Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, view.mapFromScene(pt))


def _delete_key(win):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    win._scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Delete,
                                       Qt.KeyboardModifier.NoModifier))


def test_clicking_a_wire_selects_one_leg_and_delete_splits_it(win):
    wire, wt, pts = _five_leg_wire(win)
    _click_scene(win, QPointF(60, pts[2].y))          # the middle leg (index 2)
    assert wire.isSelected() and wire.selected_leg == 2
    _delete_key(win)
    wires = sorted(_wires(win), key=lambda w: w.segment.points[0].x)
    assert len(wires) == 2, "split in two"
    first, second = wires
    assert first.segment.points == pts[:3] and second.segment.points == pts[3:]
    c1 = wtq.get_wire_connection(first.segment.connection_id)
    c2 = wtq.get_wire_connection(second.segment.connection_id)
    assert (c1.from_instance_id, c1.to_instance_id) == (win.ids["X1"], None)
    assert (c2.from_instance_id, c2.to_instance_id) == (None, win.ids["X2"])
    assert c1.wire_type_id == c2.wire_type_id == wt, "both halves keep the wire type"
    assert c1.net_id != c2.net_id, "cut apart: two nets until rejoined"

    # Redraw the gap from loose end to loose end: one wire again.
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_press(QPointF(pts[2].x + 0.6, pts[2].y + 0.4), scene.snap_grid_mm)   # snaps to the end
    done = tool.on_mouse_press(QPointF(pts[3].x - 0.5, pts[3].y), scene.snap_grid_mm)
    scene.wire_drawn.emit(done)
    (joined,) = _wires(win)
    c = wtq.get_wire_connection(joined.segment.connection_id)
    assert (c.from_instance_id, c.to_instance_id) == (win.ids["X1"], win.ids["X2"])
    assert c.wire_type_id == wt
    assert joined.segment.points == pts


def test_deleting_an_end_leg_shortens_the_wire(win):
    wire, _wt, pts = _five_leg_wire(win)
    _click_scene(win, QPointF((pts[-2].x + pts[-1].x) / 2, pts[-1].y))   # last leg
    assert wire.selected_leg == 4
    _delete_key(win)
    (w,) = _wires(win)
    assert w.segment.points == pts[:-1]
    conn = wtq.get_wire_connection(w.segment.connection_id)
    assert conn.from_instance_id == win.ids["X1"] and conn.to_instance_id is None, "that end is loose"


def test_whole_wire_still_deletable(win):
    wire, _wt, _pts = _five_leg_wire(win)
    win._scene.annotations_delete_requested.emit([wire.segment_id], [], [])   # right-click → Delete Wire
    assert _wires(win) == []
    wire2, _wt2, _ = _five_leg_wire(win)
    wire2.setSelected(True)            # selected as a whole (e.g. from the Net List)
    _delete_key(win)
    assert _wires(win) == []



def test_shift_draws_straight_to_the_nearest_grid_point(win):
    """Shift: any angle, ending on a grid point — e.g. the diagonal of a 2×4 mm rectangle."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    g = 2.0
    tool.on_mouse_press(QPointF(60.0, 120.0), g)
    tool.on_mouse_move(QPointF(64.3, 117.8), g, angle="grid")
    readout = [it.text() for it in scene.items() if isinstance(it, QGraphicsSimpleTextItem)]
    assert readout == ["26.6°  ·  4.5 mm"]
    tool.on_mouse_press(QPointF(64.3, 117.8), g, angle="grid")
    assert tool._points == [Point(60.0, 120.0), Point(64.0, 118.0)], "corner of the 2×4 rectangle"


def test_shift_and_option_keys_switch_mode(win):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from app.canvas.sheet_scene import SceneMode
    scene = win._scene
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    K, M = Qt.Key, Qt.KeyboardModifier
    scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, K.Key_Shift, M.ShiftModifier))
    assert tool._angle_mode == "grid"
    scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, K.Key_Alt, M.ShiftModifier | M.AltModifier))
    assert tool._angle_mode == "step"
    # Release reported with the key still held (some platforms): it is dropped.
    scene.keyReleaseEvent(QKeyEvent(QKeyEvent.Type.KeyRelease, K.Key_Alt, M.ShiftModifier | M.AltModifier))
    assert tool._angle_mode == "grid"
    scene.keyReleaseEvent(QKeyEvent(QKeyEvent.Type.KeyRelease, K.Key_Shift, M.ShiftModifier))
    assert tool._angle_mode is None



def test_selected_wire_is_drawn_above_overlapping_wires(win):
    """Two wires on top of each other: the selected one is not painted over."""
    a = _pin(win, win.ids["X1"], win.ids["X1_pins"][0])
    b = _pin(win, win.ids["X1"], win.ids["X1_pins"][1])
    win._scene.wire_drawn.emit([a, Point(90, a.y), Point(90, 120)])
    win._scene.wire_drawn.emit([b, Point(90, b.y), Point(90, 120 - 0.0)][:2] + [Point(90, 110)])
    first, second = sorted(_wires(win), key=lambda w: w.segment_id)
    overlap = QPointF(90, 100)                      # both run down x = 90 here
    assert {first, second} <= set(win._scene.items(overlap))
    first.setSelected(True)
    assert win._scene.items(overlap)[0] is first, "the selected wire is on top"
    first.setSelected(False)
    second.setSelected(True)
    assert win._scene.items(overlap)[0] is second
    assert first.zValue() < second.zValue()
    second.setSelected(False)
    assert first.zValue() == second.zValue()
