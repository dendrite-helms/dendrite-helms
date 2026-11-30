# SPDX-License-Identifier: AGPL-3.0-or-later
"""
A device's box on the sheet (design log §142): pins laid out by side (the
library's default, this drawing's own when dragged), eight resize grips,
built-in connectors on the border, Reset Pin Layout, the Pin Table's Side
column, and the attached cables with their conductors in the Device Tree.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF, QRectF, Qt

from app.canvas.items.placement_item import PlacementItem, default_sides, nearest_side
from app.database import instance_queries as iq
from app.database.connection import db
from app.models.component import ComponentPin
from app.models.instance import PlacementData
from test_device_parts import _items, _place, _parts, lib, qapp  # noqa: F401  (fixtures)


def _box(pin_sides=None, layout=None, n=4, w=20.0, h=20.0) -> PlacementItem:
    pins = [ComponentPin(id=i, pin_number=str(i)) for i in range(1, n + 1)]
    pl = PlacementData(component_type="device", designation="A1", component_name="D", symbol_width_mm=w,
                       symbol_height_mm=h, pin_sides=pin_sides or {}, pin_layout=layout or {})
    return PlacementItem(pl, pins=pins)


def _xy(item) -> dict[str, tuple[float, float]]:
    return {pp.pin_number: (round(pp.x, 3), round(pp.y, 3)) for pp in item.pin_points()}


def test_pin_layout_by_side():
    assert default_sides(["1", "2", "3", "4"]) == {"1": "left", "2": "left", "3": "right", "4": "right"}
    t1, t2 = round(20 / 3, 3), round(40 / 3, 3)
    assert _xy(_box()) == {"1": (0, t1), "2": (0, t2), "3": (20, t1), "4": (20, t2)}
    lib_sides = _box({"1": "top", "2": "top", "3": "bottom", "4": "left"})
    assert _xy(lib_sides) == {"1": (t1, 0), "2": (t2, 0), "3": (10, 20), "4": (0, 10)}
    drawn = _box({"1": "top"}, {"pins": {"1": ["right", 4.0]}})
    assert _xy(drawn)["1"] == (20, 4)
    assert nearest_side(19.0, 7.3, 20, 20) == ("right", 7.5)
    assert nearest_side(5.2, -3.0, 20, 20) == ("top", 5.0)


def test_eight_grips_resize_from_any_side():
    item = _box()
    item.setPos(100, 100)
    assert set(item._grip_rects()) == {"tl", "t", "tr", "r", "br", "b", "bl", "l"}
    right_before = item.mapToScene(item._body_rect.topRight())
    item._grip = "l"
    item._grip_start = (QRectF(item._body_rect), item.sceneTransform())
    item._resize_start_mouse = item.mapToScene(QPointF(0, 10))
    item._resizing = True
    item._resize_to(item._resize_start_mouse + QPointF(-10, 0))
    assert item._body_rect.width() == 30.0
    assert item.mapToScene(item._body_rect.topRight()) == right_before, "the opposite edge stays put"
    assert item.pos().x() == 90.0
    assert _xy(item)["3"] == (30.0, round(20 / 3, 3)), "right-edge pins follow the edge"


def _drag(win, start: QPointF, end: QPointF, steps: int = 6) -> None:
    from PySide6.QtTest import QTest
    view = win._canvas
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     view.mapFromScene(start))
    for k in range(1, steps + 1):
        QTest.mouseMove(view.viewport(), view.mapFromScene(start + (end - start) * (k / steps)))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       view.mapFromScene(end))


def _layout(placement_id: int) -> dict:
    import json
    r = db.fetchone("SELECT pin_layout_json FROM placements WHERE id = ?", (placement_id,))
    return json.loads(r["pin_layout_json"] or "{}")


def test_built_in_connector_on_the_border(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    items = _items(lib)
    dev, x1 = items["A1"], items["A1-X1"]
    body = dev._body_rect
    assert body.height() >= x1._body_rect.height() + 4.0, "the box grew to take its built-in connector"
    spine = x1.mapToScene(QPointF(0, 0))
    assert spine.x() == pytest.approx(dev.mapToScene(body.topRight()).x()), "spine on the right edge"
    assert (x1.placement_data.rotation, x1.placement_data.mirror_x) == (0.0, False)
    assert x1._standard_texts()[-1][2] & Qt.AlignmentFlag.AlignLeft, "its name runs outward"

    # dragged along the border, round the corner onto the bottom edge
    lib["win"]._scene.clearSelection()
    grab = x1.mapToScene(QPointF(3, x1._body_rect.height() / 2))
    bottom = dev.mapToScene(QPointF(body.width() / 2, body.height() + 6))
    _drag(lib["win"], grab, bottom)
    x1 = _items(lib)["A1-X1"]
    assert x1.placement_data.rotation == 90.0
    spot = _layout(dev.placement_id)["parts"]["X1"]
    assert spot[0] == "bottom"
    stored = next(p for p in iq.get_placements_for_instance(_parts(a1)["A1-X1"]["id"]))
    assert stored.rotation == 90.0

    # the box resized: it stays on the (moved) bottom edge
    lib["win"]._open_sheet(lib["sheet"])
    dev = _items(lib)["A1"]
    dev.placement_data.height_override_mm = dev._body_rect.height() + 10
    dev._compute_geometry()
    lib["win"]._on_placement_resized(dev.placement_id, dev._body_rect.width(), dev._body_rect.height())
    x1 = _items(lib)["A1-X1"]
    mid = x1.mapToScene(QPointF(0, x1._body_rect.height() / 2))
    assert mid.y() == pytest.approx(dev.mapToScene(QPointF(0, dev._body_rect.height())).y())


def test_drawings_before_the_rule_are_seated_on_open(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    x1_id = _parts(a1)["A1-X1"]["id"]
    (pl,) = iq.get_placements_for_instance(x1_id)
    iq.update_placement_position(pl.id, pl.x_mm + 40, pl.y_mm + 30)       # off the border
    lib["win"]._open_sheet(lib["sheet"])
    items = _items(lib)
    dev, x1 = items["A1"], items["A1-X1"]
    assert x1.mapToScene(QPointF(0, 0)).x() == pytest.approx(dev.mapToScene(dev._body_rect.topRight()).x())


def test_dragging_a_pin_square(lib):
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    dev = _items(lib)["A1"]
    lib["win"]._scene.clearSelection()
    dev.setSelected(True)
    pin1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    start = dev.mapToScene(QPointF(pin1.x, pin1.y))
    target = dev.mapToScene(QPointF(6.0, -0.3))                           # onto the top edge
    _drag(lib["win"], start, target)
    layout = _layout(dev.placement_id)["pins"]
    assert layout["1"][0] == "top" and abs(layout["1"][1] - 6.0) <= 0.5    # on the 0.5 mm step, by the mouse
    assert set(layout) == {"1", "2", "3", "4"}, "the whole layout kept"
    lead = next(s for s in __import__("app.database.net_queries", fromlist=["x"]).get_wire_segments_for_sheet(
        lib["sheet"]) if db.fetchone("SELECT from_pin_id FROM wire_connections WHERE id = ?",
                                     (s.connection_id,))["from_pin_id"] ==
        db.fetchone("SELECT id FROM pins WHERE component_id = ? AND pin_number = '1'", (lib["dev"],))["id"])
    dev = _items(lib)["A1"]
    assert lead.points[0].x == pytest.approx(dev.mapToScene(QPointF(layout["1"][1], 0)).x()), "its conductor followed"

    # not onto another pin: it goes back
    dev = _items(lib)["A1"]
    dev.setSelected(True)
    p2 = next(pp for pp in dev.pin_points() if pp.pin_number == "2")
    p1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    _drag(lib["win"], dev.mapToScene(QPointF(p2.x, p2.y)), dev.mapToScene(QPointF(p1.x, p1.y)))
    assert _layout(dev.placement_id)["pins"]["2"][0] != "top"

    # Reset Pin Layout: the library's again
    lib["win"]._reset_pin_layout(dev.placement_id)
    assert "pins" not in _layout(dev.placement_id)


def test_pin_table_side_column(lib):
    import json

    from PySide6.QtWidgets import QComboBox

    from app.windows.dialogs import pin_table_dialog as ptd
    dlg = ptd.PinTableDialog(lib["dev"], "PUMP-CTRL")
    assert dlg._table.horizontalHeaderItem(ptd._COL_SIDE).text() == "Side"
    combo = dlg._table.cellWidget(0, ptd._COL_SIDE)
    assert isinstance(combo, QComboBox) and combo.currentText() == "left"
    combo.setCurrentText("top")
    dlg._save()
    attrs = json.loads(db.fetchone("SELECT attributes_json FROM components WHERE id = ?",
                                   (lib["dev"],))["attributes_json"])
    assert attrs["pin_sides"]["1"] == "top" and attrs["builtin_connectors"], "the rest of it kept"
    other = ptd.PinTableDialog(lib["hdr"], "ECU-HDR-4")
    assert other._table.columnCount() == 5, "connectors have no Side column"


def test_attached_cables_with_their_conductors_in_the_tree(lib):
    a1 = _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    tree = lib["win"]._device_tree_panel
    tree.reload()
    row = tree._find_instance_item(a1)
    assert row is not None
    cables = [row.child(i) for i in range(row.childCount()) if row.child(i).data(0, Qt.ItemDataRole.UserRole) == "cable"]
    assert [c.text(0).split("  ")[0][-5:] for c in cables] == ["A1-W1", "A1-W2"]
    assert "500 mm" in cables[0].text(0) and cables[0].childCount() == 2
    assert cables[0].child(0).text(0).startswith("1")

    # Cmd+click a conductor on the sheet: its row
    seg = next(s for s in __import__("app.database.net_queries", fromlist=["x"]).get_wire_segments_for_sheet(
        lib["sheet"]) if s.locked)
    lib["win"]._on_canvas_ctrl_click_wire(seg.id)
    assert tree._tree.currentItem() is not None and tree._tree.currentItem().parent().data(
        0, Qt.ItemDataRole.UserRole) == "cable"


def test_pin_picked_up_without_selecting_lands_on_the_grid(lib):
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    scene = lib["win"]._scene
    scene.wire_snap_grid_mm = 2.0
    scene.clearSelection()
    dev = _items(lib)["A1"]
    pin1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    grab = dev.mapToScene(QPointF(pin1.x + 1.5, pin1.y + 1.2))            # near it, not on it
    assert dev._pin_at(dev.mapFromScene(grab)) == "1", "picked up from a generous area"
    _drag(lib["win"], grab, dev.mapToScene(QPointF(7.3, -0.8)))
    side, off = _layout(dev.placement_id)["pins"]["1"]
    dev = _items(lib)["A1"]
    at = dev.mapToScene(QPointF(off, 0))
    assert side == "top" and abs(at.x() / 2.0 - round(at.x() / 2.0)) < 1e-6, "on the 2 mm wire grid"


# ── Hand test 2026-11-08 (Device Box Layout P1 / G2) ──────────────────────────

def test_route_to_box_pin_goes_round_the_box():
    from app.models.net import Point
    from app.utils.wire_geometry import route_to_box_pin, runs_through_box
    box = (60.0, 80.0, 76.0, 104.0)
    old = [Point(60, 88), Point(26, 88)]                           # from a left pin to a loose end
    pin, out = Point(76, 84), (1, 0)                               # the pin now on the right edge
    assert runs_through_box([pin, Point(26, 88)], True, box, out)
    new = route_to_box_pin(old, True, pin, box, out, grid=2.5, clearance=2.5)
    assert new is not None and new[0] == pin and new[-1] == Point(26, 88)
    assert new[1].y == 84 and new[1].x > 76, "leaves the pin straight out of its side"
    assert not runs_through_box(new, True, box, out)
    assert all(abs(v / 2.5 - round(v / 2.5)) < 1e-6 for p in new[1:-1] for v in (p.x, p.y) if v not in (84, 26, 88)), \
        "the corners round the box on the grid"
    # the other end on the box too (no way round from inside): None, the caller keeps its route
    assert route_to_box_pin([Point(60, 88), Point(70, 90)], True, pin, box, out) is None


def test_wire_leaves_the_box_when_its_pin_changes_side(lib):
    from app.database import net_queries as nq
    from app.utils.wire_geometry import runs_through_box
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    dev = _items(lib)["A1"]
    lib["win"]._scene.clearSelection()
    dev.setSelected(True)
    pin1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    pin1_id = pin1.pin_id
    w, h = dev._body_rect.width(), dev._body_rect.height()                 # (the right edge has A1-X1)
    _drag(lib["win"], dev.mapToScene(QPointF(pin1.x, pin1.y)), dev.mapToScene(QPointF(w / 2, h + 0.3)))
    assert _layout(dev.placement_id)["pins"]["1"][0] == "bottom"
    dev = _items(lib)["A1"]
    (box, out), = [v for k, v in dev.box_exits().items() if k == pin1_id]
    assert out == (0, 1)
    lead = next(s for s in nq.get_wire_segments_for_sheet(lib["sheet"]) if db.fetchone(
        "SELECT from_pin_id FROM wire_connections WHERE id = ?", (s.connection_id,))["from_pin_id"] == pin1_id)
    assert lead.points[0].y == pytest.approx(box[3]), "on the pin on the bottom edge"
    assert not runs_through_box(lead.points, True, box, out), "it goes round the box, not under it"


def test_resizing_from_the_top_keeps_pins_and_built_in_connector(lib):
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    win = lib["win"]
    dev = _items(lib)["A1"]
    win._scene.clearSelection()
    dev.setSelected(True)

    def where():
        items = _items(lib)
        d, x1 = items["A1"], items["A1-X1"]
        pins = {pp.pin_number: d.mapToScene(QPointF(pp.x, pp.y)) for pp in d.pin_points()}
        return d, pins, x1.mapToScene(QPointF(0, x1._body_rect.height() / 2))

    _d, pins_before, x1_before = where()
    top_mid = dev.mapToScene(QPointF(dev._body_rect.width() / 2, 0))
    _drag(win, top_mid, top_mid + QPointF(0, -10))
    d, pins_after, x1_after = where()
    assert d.mapToScene(QPointF(0, 0)).y() == pytest.approx(top_mid.y() - 10, abs=0.5), "the top edge moved"
    for no, p in pins_before.items():
        assert (pins_after[no].x(), pins_after[no].y()) == pytest.approx((p.x(), p.y())), f"pin {no} stayed"
    assert (x1_after.x(), x1_after.y()) == pytest.approx((x1_before.x(), x1_before.y())), "X1 stayed"

    # dragged down past them: the box stops at its highest pin / connector
    d.setSelected(True)
    top_mid = d.mapToScene(QPointF(d._body_rect.width() / 2, 0))
    _drag(win, top_mid, top_mid + QPointF(0, 60))
    d, pins_after, x1_after = where()
    top = d.mapToScene(QPointF(0, 0)).y()
    x1 = _items(lib)["A1-X1"]
    assert top <= min(p.y() for p in pins_after.values()) + 1e-6
    assert top <= x1_after.y() - x1._body_rect.height() / 2 + 1e-6
    assert (x1_after.x(), x1_after.y()) == pytest.approx((x1_before.x(), x1_before.y()))


# ── Hand test 2026-11-08: Phase8c3bDemo, A10 → A10-X3 moved across and back ───

def test_pin_drag_is_not_a_move_of_the_selection(lib):
    """A pin square dragged on a selected device: no move session (it relinked the wires before they followed)."""
    from PySide6.QtTest import QTest
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    win = lib["win"]
    dev = _items(lib)["A1"]
    win._scene.clearSelection()
    dev.setSelected(True)
    pin1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    view = win._canvas
    at = view.mapFromScene(dev.mapToScene(QPointF(pin1.x, pin1.y)))
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    QTest.mouseMove(view.viewport(), view.mapFromScene(dev.mapToScene(QPointF(5.0, -0.3))))
    assert dev._pin_drag is not None and win._scene._move_session is None
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       view.mapFromScene(dev.mapToScene(QPointF(5.0, -0.3))))


def test_moving_a_pin_back_and_forth_does_not_pile_up_detours():
    from app.models.net import Point
    from app.utils.wire_geometry import route_to_box_pin, runs_through_box
    box = (60.0, 60.0, 76.0, 84.0)
    first = [Point(60, 66), Point(50, 66), Point(50, 128), Point(140, 128)]   # left pin → far end
    sides = [(Point(70, 84), (0, 1)), (Point(60, 68), (-1, 0)), (Point(70, 60), (0, -1)), (Point(60, 68), (-1, 0))]
    route = first
    for pin, out in sides:
        route = route_to_box_pin(route, True, pin, box, out, grid=2.0, clearance=2.5) or route
        assert route[0] == pin and not runs_through_box(route, True, box, out)
        assert route[-1] == Point(140, 128)
        assert len(route) <= 6, f"no detours piled up: {route}"
    assert route == [Point(60, 68), Point(50, 68), Point(50, 128), Point(140, 128)], "back where it started"


def test_pin_square_not_dropped_onto_a_built_in_connector(lib):
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    dev = _items(lib)["A1"]
    lib["win"]._scene.clearSelection()
    dev.setSelected(True)
    (side, mid, _half), = dev._builtin_spans().values()
    assert side == "right"
    pin1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    _drag(lib["win"], dev.mapToScene(QPointF(pin1.x, pin1.y)), dev.mapToScene(QPointF(dev._body_rect.width(), mid)))
    assert _layout(dev.placement_id).get("pins", {}).get("1", ["left"])[0] == "left", "it went back"


def test_a_parts_texts_do_not_hide_the_devices_pin_square(lib):
    """A built-in connector's texts over a pin square: the click goes to the device's pin (§144)."""
    _place(lib, lib["dev"], "A1", 60, 80, section=lib["sec"])
    items = _items(lib)
    dev, x1 = items["A1"], items["A1-X1"]
    pin1 = next(pp for pp in dev.pin_points() if pp.pin_number == "1")
    x1.setPos(dev.mapToScene(QPointF(pin1.x, pin1.y)) - x1.transform().map(x1._body_rect.center()))  # over the pin
    x1.setZValue(dev.zValue() + 1)
    lib["win"]._scene.clearSelection()
    start = dev.mapToScene(QPointF(pin1.x, pin1.y))
    assert lib["win"]._scene.items(start)[0] is x1
    from PySide6.QtWidgets import QGraphicsSceneHoverEvent
    hover = QGraphicsSceneHoverEvent()
    hover.setScenePos(start)
    x1.hoverMoveEvent(hover)
    assert dev._hover_pin == "1", "the device's pin lights up through the part's texts"
    x1.hoverLeaveEvent(hover)
    assert dev._hover_pin is None
    _drag(lib["win"], start, dev.mapToScene(QPointF(6.0, -0.3)))
    assert _layout(dev.placement_id)["pins"]["1"][0] == "top"
