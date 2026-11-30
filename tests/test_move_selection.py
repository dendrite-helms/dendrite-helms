# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Selecting and moving on logical sheets (design log section 96): Shift+click
and the Shift+drag box, moving a selection with wires that follow live
(moving whole / stretching), labels and junctions along, arrow-key nudging,
dragging a selected wire leg, click-again cycling where wires lie on top of
each other, and the rule for wires on top of each other (refused while
drawing, red + DRC after moving, duplicates reported).

Fixture (test_wire_pin_links): X1 pins 1, 2 at (20, 44), (20, 48);
X2 pins 1, 2 at (100, 44), (100, 48).
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QTransform
from PySide6.QtTest import QTest

from app.canvas.items.net_label_item import NetLabelItem
from app.canvas.items.wire_item import WireItem
from app.canvas.move_session import MoveSession
from app.database import net_queries as nq
from app.database.connection import db
from app.models.net import NetLabelData, Point
from app.utils import wire_rules as wr

from test_wire_pin_links import _pin, _placement_item, _wires, qapp, win  # noqa: F401

_L = Qt.MouseButton.LeftButton
_NO = Qt.KeyboardModifier.NoModifier
_SHIFT = Qt.KeyboardModifier.ShiftModifier


def _p(win, inst, k):
    return _pin(win, win.ids[inst], win.ids[f"{inst}_pins"][k])


def _draw(win, points):
    """Draw through the scene signal (no drawing check), return the new wire item."""
    before = {w.segment_id for w in _wires(win)}
    win._scene.wire_drawn.emit(points)
    return next(w for w in _wires(win) if w.segment_id not in before)


def _view(win):
    view = win._canvas
    view.resize(900, 600)
    view.show()
    view.setTransform(QTransform.fromScale(6, 6))
    view.centerOn(QPointF(60, 50))
    return view


def _drag(view, start: QPoint, delta: QPoint, mods=_NO, steps=6):
    vp = view.viewport()
    QTest.mousePress(vp, _L, mods, start)
    for k in range(1, steps + 1):
        QTest.mouseMove(vp, start + QPoint(delta.x() * k // steps, delta.y() * k // steps))
    QTest.mouseRelease(vp, _L, mods, start + delta)


def _db_points(seg_id):
    return next(s.points for s in nq.get_wire_segments_for_sheet(db.fetchone(
        "SELECT sheet_id FROM wire_segments WHERE id = ?", (seg_id,))["sheet_id"]) if s.id == seg_id)


# ── The rule (pure) ───────────────────────────────────────────────────────────

def test_rule_cases_from_the_user():
    x1_1, x2_1, x2_2, x5, x6 = ("pin", 1, 1), ("pin", 2, 1), ("pin", 2, 2), ("pin", 5, 3), ("pin", 6, 2)
    assert wr.may_overlap((x1_1, x2_1), (x1_1, x2_2)), "shared start, splits to X2:1 / X2:2"
    assert not wr.may_overlap((x1_1, x2_1), (x1_1, x2_1)), "one unsplit line would be two wires"
    assert not wr.may_overlap((x1_1, x2_1), (x5, x6)), "nothing shared"
    a = [Point(0, 0), Point(10, 0)]
    assert wr.overlap_length(a, [Point(5, 0), Point(20, 0)]) == pytest.approx(5)
    assert wr.overlap_length(a, [Point(5, -5), Point(5, 5)]) == 0, "crossing is not on top"
    assert wr.overlap_length(a, [Point(10, 0), Point(10, 5)]) == 0, "touching at a point"
    wires = [wr.WireEnds(1, a, (x1_1, x2_1)), wr.WireEnds(2, [Point(3, 0), Point(8, 0)], (x5, x6)),
             wr.WireEnds(3, [Point(0, 9), Point(10, 9)], (x1_1, x2_1))]
    assert wr.overlaps(wires) == [(1, 2)]
    assert wr.duplicates(wires) == [(1, 3)], "same two pins on separate routes"
    assert wr.refusal(a, (x1_1, None), wires[:1]) is None, "may run along a wire from the same pin"
    assert wr.refusal(a, (x5, None), wires[:1]) == 1
    assert wr.refusal(a, (x1_1, x2_1), wires[:1]) == 1, "finished on the same pin: a duplicate"
    assert wr.refusal(a, (x1_1, x2_2), wires[:1]) is None


# ── Drawing ───────────────────────────────────────────────────────────────────

def test_drawing_on_top_of_another_wire_is_refused(win):
    from app.canvas.sheet_scene import SceneMode
    _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])          # W1: X1:1 → X2:1 along y 44
    scene = win._scene
    msgs = []
    scene.status_message.connect(msgs.append)
    # From X1:2 along y 44: shares no pin with W1.
    assert scene.wire_refusal([Point(20, 48), Point(20, 44), Point(60, 44)], False)
    # From X1:1 along W1 to X2:1: one line, two wires.
    assert "without splitting" in scene.wire_refusal([_p(win, "X1", 0), _p(win, "X2", 0)], True)
    # From X1:1 along W1, then off to X2:2: allowed.
    assert scene.wire_refusal([Point(20, 44), Point(90, 44), Point(90, 48), Point(100, 48)], True) == ""
    # Through the real tool: the refused click adds nothing.
    scene.set_mode(SceneMode.WIRE)
    tool = scene._wire_tool
    tool.on_mouse_press(QPointF(20, 48), scene.snap_grid_mm)
    tool._mode = tool._mode.__class__.V_THEN_H
    assert tool.on_mouse_press(QPointF(60, 44), scene.snap_grid_mm) is None
    assert len(tool._points) == 1 and msgs and "Not drawn there" in msgs[-1]


def test_overlap_and_duplicate_are_marked_and_reported(win):
    w1 = _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])
    # The same two pins on a separate route: out to the left, over the top, in from the right.
    w2 = _draw(win, [_p(win, "X1", 0), Point(12, 44), Point(12, 30), Point(108, 30), Point(108, 44),
                     _p(win, "X2", 0)])
    rules = [v.rule for v in nq.run_basic_drc(win.ids["sheet"])]
    assert "WIRE_DUPLICATE" in rules and "WIRE_OVERLAP" not in rules, "same pins, separate routes"
    # A third wire straight on top of W1 (drawn without the check): red, WIRE_OVERLAP.
    w3 = _draw(win, [Point(30, 44), Point(70, 44)])
    win._sync_wires()
    from app.canvas.wire_links import refresh_wire_conflicts
    pairs = refresh_wire_conflicts(win._scene)
    assert {frozenset(p) for p in pairs} == {frozenset((w1.segment_id, w3.segment_id))}
    assert w1.overlap and w3.overlap and not w2.overlap
    assert "WIRE_OVERLAP" in [v.rule for v in nq.run_basic_drc(win.ids["sheet"])]


# ── Moving a selection ────────────────────────────────────────────────────────

def test_wire_between_two_moved_connectors_moves_whole(win):
    w = _draw(win, [_p(win, "X1", 0), Point(60, 44), Point(60, 30), Point(100, 30), Point(100, 44)])
    x1, x2 = _placement_item(win, win.ids["X1"]), _placement_item(win, win.ids["X2"])
    x1.setSelected(True)
    x2.setSelected(True)
    before = list(w.segment.points)
    session = MoveSession(win._scene, x2)
    for it in (x1, x2):
        it.setPos(it.pos() + QPointF(10, 6))
    session.update()
    assert w.segment.points == [Point(p.x + 10, p.y + 6) for p in before], "same shape, moved"
    result = session.finish()
    win._scene.selection_moved.emit(result)
    assert _db_points(w.segment_id) == w.segment.points


def test_one_moved_end_stretches_and_its_label_stays_on_the_wire(win):
    from app.canvas.wire_links import wire_under_label
    w = _draw(win, [_p(win, "X1", 0), Point(60, 44), Point(60, 30), Point(100, 30), Point(100, 44)])
    nq.create_net_label(NetLabelData(sheet_id=win.ids["sheet"], net_name="SIG", x=80, y=30))
    win._open_sheet(win.ids["sheet"])
    w = _wires(win)[0]
    label = next(it for it in win._scene.items() if isinstance(it, NetLabelItem))
    x2 = _placement_item(win, win.ids["X2"])
    x2.setSelected(True)
    session = MoveSession(win._scene, x2)
    x2.setPos(x2.pos() + QPointF(0, 10))
    session.update()                                  # live
    assert w.segment.points[0] == _p(win, "X1", 0), "the X1 end stays"
    assert w.segment.points[-1] == _p(win, "X2", 0), "the X2 end is at the moved pin"
    assert wire_under_label(win._scene, label.pos().x(), label.pos().y()) is w
    win._scene.selection_moved.emit(session.finish())
    assert _db_points(w.segment_id)[-1] == _p(win, "X2", 0)


def test_real_drag_with_two_selected_and_shift_click(win):
    view = _view(win)
    w = _draw(win, [_p(win, "X1", 0), Point(60, 44), Point(60, 30), Point(100, 30), Point(100, 44)])
    x1, x2 = _placement_item(win, win.ids["X1"]), _placement_item(win, win.ids["X2"])
    for item in (x1, x2):                              # Shift+click each
        at = view.mapFromScene(item.mapToScene(item.shape().boundingRect().center()))
        QTest.mouseClick(view.viewport(), _L, _SHIFT, at)
    assert x1.isSelected() and x2.isSelected()
    at = view.mapFromScene(x2.mapToScene(x2.shape().boundingRect().center()))
    QTest.mouseClick(view.viewport(), _L, _SHIFT, at)
    assert not x2.isSelected(), "Shift+click again takes it out"
    QTest.mouseClick(view.viewport(), _L, _SHIFT, at)
    before = list(w.segment.points)
    _drag(view, at, QPoint(60, 0))                      # both move, the wire with them
    moved = [p.x - b.x for p, b in zip(w.segment.points, before)]
    assert all(abs(m - moved[0]) < 1e-6 for m in moved) and moved[0] > 5, "moved whole"
    assert _db_points(w.segment_id) == w.segment.points


def test_shift_drag_box_selects_what_is_inside(win):
    view = _view(win)
    x1 = _placement_item(win, win.ids["X1"])
    r = x1.sceneBoundingRect().adjusted(-3, -3, 3, 3)
    _drag(view, view.mapFromScene(r.topLeft()), view.mapFromScene(r.bottomRight()) - view.mapFromScene(r.topLeft()),
          mods=_SHIFT)
    assert x1.isSelected() and not _placement_item(win, win.ids["X2"]).isSelected()


def test_arrow_keys_nudge_and_wires_follow(win):
    view = _view(win)
    w = _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])
    x2 = _placement_item(win, win.ids["X2"])
    win._scene.clearSelection()
    x2.setSelected(True)
    start = x2.pos()
    view.setFocus()
    QTest.keyClick(view, Qt.Key.Key_Down)
    step = win._scene.snap_grid_mm
    assert x2.pos() == start + QPointF(0, step)
    assert w.segment.points[-1] == _p(win, "X2", 0) and w.segment.points[0] == _p(win, "X1", 0)
    assert _db_points(w.segment_id)[-1] == _p(win, "X2", 0)


def test_junction_moves_with_its_wire_and_wires_ending_there_follow(win):
    a = _draw(win, [Point(30, 70), Point(90, 70)])
    b = _draw(win, [Point(60, 90), Point(60, 70)])
    jid = nq.create_junction(win.ids["sheet"], 60, 70)
    win._open_sheet(win.ids["sheet"])
    a, b = sorted(_wires(win), key=lambda w: w.segment_id)
    win._scene.clearSelection()
    a.setSelected(True)
    a.selected_leg = None
    assert win._scene.nudge_selection(0, 4)
    assert a.segment.points == [Point(30, 74), Point(90, 74)]
    assert b.segment.points[-1] == Point(60, 74), "B ends on the moved junction"
    row = db.fetchone("SELECT x_mm, y_mm FROM junctions WHERE id = ?", (jid,))
    assert (row["x_mm"], row["y_mm"]) == (60, 74)


# ── Dragging a leg; cycling ───────────────────────────────────────────────────

def test_drag_a_selected_leg(win):
    view = _view(win)
    w = _draw(win, [_p(win, "X1", 0), Point(60, 44), Point(60, 30), Point(100, 30), Point(100, 44)])
    on_leg = QPointF(80, 30)                            # the top leg (index 2)
    at = view.mapFromScene(on_leg)
    QTest.mouseClick(view.viewport(), _L, _NO, at)       # select first…
    assert w.isSelected() and w.selected_leg == 2
    _drag(view, at, QPoint(0, -30))                      # …then drag it up 5 mm
    pts = w.segment.points
    assert pts[0] == _p(win, "X1", 0) and pts[-1] == _p(win, "X2", 0), "ends stay on their pins"
    assert pts[2].y == pytest.approx(25) and pts[3].y == pytest.approx(25)
    assert _db_points(w.segment_id) == pts


def test_dragging_a_leg_at_a_pin_adds_a_jog(win):
    view = _view(win)
    w = _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])     # one straight leg, pin to pin
    at = view.mapFromScene(QPointF(60, 44))
    QTest.mouseClick(view.viewport(), _L, _NO, at)
    _drag(view, at, QPoint(0, 36))                        # 6 mm down
    pts = w.segment.points
    assert pts[0] == _p(win, "X1", 0) and pts[-1] == _p(win, "X2", 0)
    assert any(abs(p.y - 50) < 1e-6 for p in pts), "the leg is now at y 50"
    assert len(pts) == 6, "a short stub and a jog at each pin"


def test_click_again_picks_the_wire_underneath(win):
    w1 = _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])
    w2 = _draw(win, [Point(30, 44), Point(70, 44)])
    scene = win._scene
    msgs = []
    scene.status_message.connect(msgs.append)
    here = QPointF(50, 44)
    assert [w.segment_id for w in scene.wires_at(here)] == sorted([w1.segment_id, w2.segment_id])
    w1.setSelected(True)
    w1.selected_leg = 0
    scene._last_wire_click = (here.x(), here.y())
    assert scene._cycle_wires(here)
    assert w2.isSelected() and not w1.isSelected()
    assert "(2 of 2 here)" in msgs[-1]
    assert scene._cycle_wires(here) and w1.isSelected()


def test_wires_follow_while_dragging_not_only_on_release(win):
    view = _view(win)
    w = _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])
    x2 = _placement_item(win, win.ids["X2"])
    win._scene.clearSelection()
    x2.setSelected(True)
    start = view.mapFromScene(x2.mapToScene(x2.shape().boundingRect().center()))
    vp = view.viewport()
    QTest.mousePress(vp, _L, _NO, start)
    for k in range(1, 5):
        QTest.mouseMove(vp, start + QPoint(0, 12 * k))
    assert w.segment.points[-1] == _p(win, "X2", 0), "the wire end is at the pin mid-drag"
    assert w.segment.points[-1].y > 44
    assert _db_points(w.segment_id)[-1] == Point(100, 44), "nothing stored before release"
    QTest.mouseRelease(vp, _L, _NO, start + QPoint(0, 48))
    assert _db_points(w.segment_id)[-1] == _p(win, "X2", 0)


# ── Labels on legs shared by several wires (section 97) ──────────────────────

def test_label_on_a_shared_leg_shows_every_wire_there(win):
    from app.utils import theme
    w1 = _draw(win, [_p(win, "X1", 0), _p(win, "X2", 0)])                        # X1:1 → X2:1
    w2 = _draw(win, [_p(win, "X1", 0), Point(90, 44), Point(90, 48), _p(win, "X2", 1)])   # X1:1 → X2:2
    _draw(win, [Point(50, 30), Point(50, 60)])                                    # only crosses at x 50
    from app.database import component_queries as cq
    from app.database import wire_type_queries as wtq
    from app.models.component import Component
    def wire_type(name, xs):
        return cq.create_component(Component(id=None, name=name, component_type="wire", sub_type=None,
                                             manufacturer="", part_number="", description="", pins=[],
                                             symbols=[], attributes={"cross_section_mm2": xs}))
    for w, wt in ((w1, wire_type("WIRE-1.0mm²-RD", 1.0)), (w2, wire_type("WIRE-0.5mm²-BK", 0.5))):
        wtq.set_wire_type(w.segment.connection_id, wt)
    nq.create_net_label(NetLabelData(sheet_id=win.ids["sheet"], net_name="FEED", x=50, y=44))
    win._open_sheet(win.ids["sheet"])
    win._sync_wires()
    label = next(it for it in win._scene.items() if isinstance(it, NetLabelItem))
    text = label.wire_info_text()
    assert text.count("W00") == 2, "both wires that run together there, not the crossing one"
    assert "1.0mm²-RD" in text and "0.5mm²-BK" in text and ", " in text
    # Classic: both types under the name.
    theme.set_style(theme.CLASSIC)
    try:
        assert label._types_text() == "WIRE-1.0mm²-RD, WIRE-0.5mm²-BK"
    finally:
        theme.set_style(theme.REFINED)
    # Moved onto the part where only W1 runs: just W1.
    label.setPos(QPointF(95, 44))
    label.label_data.x = 95
    win._sync_wires()
    assert label.wire_info_text().count("W00") == 1


def test_dragging_an_angled_leg_keeps_its_angle_and_its_neighbours(win):
    from app.canvas.move_session import LegDrag
    route = [_p(win, "X1", 0), Point(40, 44), Point(60, 30), Point(100, 30), _p(win, "X2", 0)]
    w = _draw(win, route)
    press = QPointF(50, 37)
    # Left / right: the corners slide along the horizontal legs.
    drag = LegDrag(win._scene, w, 1, press)
    drag.update(press + QPointF(5.1, 0))                      # snaps to 5 mm (wire grid 0.5)
    assert w.segment.points == [_p(win, "X1", 0), Point(45, 44), Point(65, 30), Point(100, 30),
                                _p(win, "X2", 0)], "same angle, neighbours still horizontal"
    # Up / down: the horizontal legs stay, vertical legs grow from their ends.
    drag.update(press + QPointF(0, -4))
    assert w.segment.points == [_p(win, "X1", 0), Point(40, 44), Point(40, 40), Point(60, 26),
                                Point(60, 30), Point(100, 30), _p(win, "X2", 0)]
    # Both at once.
    drag.update(press + QPointF(5, 4))
    assert w.segment.points == [_p(win, "X1", 0), Point(45, 44), Point(45, 48), Point(65, 34),
                                Point(65, 30), Point(100, 30), _p(win, "X2", 0)]
    win._scene.selection_moved.emit(drag.finish())
    assert _db_points(w.segment_id) == w.segment.points


def test_angled_leg_from_a_pin_keeps_the_pin(win):
    from app.canvas.move_session import LegDrag
    w = _draw(win, [_p(win, "X1", 0), Point(60, 30), Point(100, 30), _p(win, "X2", 0)])
    drag = LegDrag(win._scene, w, 0, QPointF(40, 37))
    drag.update(QPointF(40, 37) + QPointF(3, 4))
    pts = w.segment.points
    assert pts[0] == _p(win, "X1", 0), "the end stays on its pin"
    assert len(pts) > 4 and drag.moved, "a stub and a jog from the pin"
