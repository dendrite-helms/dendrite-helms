# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Moving items between logical sheets (design log §157): what goes along, wires
to items that stay bridged by sheet port pairs (one physical wire still), the
drop that cancels on a collision, one undo step, Claude Code's move_to_sheet.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QPointF

from app.database import net_queries as nq
from app.database import sheet_moves as sm
from app.database.connection import db
from app.database.op_base import OperationRefused
from app.database.undo import undo
from app.database.wires import ensure_wire_numbers, physical_wire_groups
from app.models.project import project
from app.windows import sheet_carry
from test_ai_access import _wire, drawn  # noqa: F401  (fixture)
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)


@pytest.fixture
def two(drawn):
    """`drawn` (A1 with its parts, X5 —W— X6 on sheet S) and an empty logical sheet T."""
    lib = drawn
    lib["t"] = project.create_sheet("T", "logical", "A3", 420, 297)
    lib["win"]._sheet_panel.load_sheets(project.get_sheets())
    return lib


def _select(lib, *designations):
    scene = lib["win"]._scene
    scene.clearSelection()
    for d in designations:
        _items(lib)[d].setSelected(True)
    return scene


def _sheet_of(designation: str) -> int:
    return db.fetchone("SELECT p.sheet_id FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
                       "WHERE ci.designation = ?", (designation,))["sheet_id"]


def _ports(sheet_id: int) -> list:
    return nq.get_sheet_ports_for_sheet(sheet_id)


def _wire_between(a: str, b: str):
    """The physical wire whose far ends are on items a and b."""
    names = {r["id"]: r["designation"] for r in db.fetchall("SELECT id, designation FROM component_instances")}
    for group in physical_wire_groups():
        ends = {names.get(c.from_instance_id) for c in group} | {names.get(c.to_instance_id) for c in group}
        if {a, b} <= ends:
            return group
    return None


def test_both_ends_move_and_the_wire_moves_whole(two):
    lib = two
    before = _wire_between("X5", "X6")
    number = ensure_wire_numbers()[before[0].id]
    scene = _select(lib, "X5", "X6")
    plan = sheet_carry.selection_plan(scene)
    assert plan.designations == ["X5", "X6"] and len(plan.wires) == 1 and not plan.bridges
    text = sheet_carry.move_now(lib["win"], plan, lib["t"], 10.0, 20.0)
    assert text == "Moved X5, X6 from S to T."
    assert _sheet_of("X5") == _sheet_of("X6") == lib["t"] and _sheet_of("A1") == lib["sheet"]
    after = _wire_between("X5", "X6")
    assert after is not None and len(after) == 1 and after[0].sheet_id == lib["t"]
    assert ensure_wire_numbers()[after[0].id] == number, "the wire ID stays"
    assert not _ports(lib["sheet"]) and not _ports(lib["t"])
    assert lib["win"]._current_sheet_id == lib["t"] and set(_items(lib)) == {"X5", "X6"}
    assert all(it.isSelected() for it in _items(lib).values())
    lib["win"].undo_steps(1)
    assert _sheet_of("X5") == _sheet_of("X6") == lib["sheet"], "one undo step"
    assert undo.redo_name == "Move to Sheet"


def test_a_wire_to_an_item_that_stays_is_bridged_by_a_port_pair(two):
    lib = two
    before = _wire_between("X5", "X6")
    number = ensure_wire_numbers()[before[0].id]
    net = db.fetchone("SELECT n.name FROM nets n WHERE n.id = ?", (before[0].net_id,))["name"]
    old_points = nq.get_wire_segments_for_sheet(lib["sheet"])
    drawn_wire = next(s for s in old_points if s.connection_id == before[0].id)
    scene = _select(lib, "X6")
    plan = sheet_carry.selection_plan(scene)
    assert plan.designations == ["X6"] and not plan.wires and len(plan.bridges) == 1
    assert plan.bridges[0].port_name == "X6.1" and plan.bridges[0].what == "X6:1"
    text = sheet_carry.move_now(lib["win"], plan, lib["t"], 0.0, 0.0)
    assert text == "Moved X6 from S to T — 1 sheet port pair added."
    assert _sheet_of("X6") == lib["t"] and _sheet_of("X5") == lib["sheet"]
    here, there = _ports(lib["sheet"]), _ports(lib["t"])
    assert [p.port_name for p in here] == ["X6.1"] == [p.port_name for p in there]
    # The old sheet: the wire as it was drawn, ending in the port where X6's pin was.
    kept = next(s for s in nq.get_wire_segments_for_sheet(lib["sheet"]) if s.id == drawn_wire.id)
    assert [(p.x, p.y) for p in kept.points] == [(p.x, p.y) for p in drawn_wire.points]
    end = kept.points[-1]
    assert (here[0].x, here[0].y) == (end.x, end.y)
    # One physical wire still: X5 at one end, X6 at the other, the same ID and net on both sheets.
    group = _wire_between("X5", "X6")
    assert group is not None and len(group) == 2 and {c.sheet_id for c in group} == {lib["sheet"], lib["t"]}
    assert {ensure_wire_numbers()[c.id] for c in group} == {number}
    nets = {db.fetchone("SELECT name FROM nets WHERE id = ?", (c.net_id,))["name"] for c in group}
    assert nets == {net} and {p.net_name for p in here + there} == {net}
    lib["win"].undo_steps(1)
    assert _sheet_of("X6") == lib["sheet"] and not _ports(lib["sheet"]) and not _ports(lib["t"])
    assert len(_wire_between("X5", "X6")) == 1


def test_a_device_goes_with_its_parts_and_leads(two):
    lib = two
    scene = _select(lib, "A1-X1")                       # a built-in connector: the whole device comes
    plan = sheet_carry.selection_plan(scene)
    assert {"A1", "A1-X1", "A1-X2", "A1-X3"} <= set(plan.designations)
    assert not plan.bridges and plan.wires, "its pre-wired leads move with it"
    assert any("along with A1-X1" in n or "along with A1" in n for n in plan.notes)
    owned = {r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE owner_instance_id = ?", (lib["a1"],))}
    sheet_carry.move_now(lib["win"], plan, lib["t"], 0.0, 0.0)
    assert {_sheet_of(d) for d in ("A1", "A1-X1", "A1-X2", "A1-X3")} == {lib["t"]}
    assert {r["sheet_id"] for r in db.fetchall(
        f"SELECT sheet_id FROM wire_connections WHERE id IN ({','.join('?' * len(owned))})", tuple(owned))} == {lib["t"]}
    assert _sheet_of("X5") == lib["sheet"]


def test_where_it_cannot_go(two):
    lib = two
    scene = _select(lib, "X6")
    plan = sheet_carry.selection_plan(scene)
    assert "already" in sm.target_refusal(plan, lib["sheet"])
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    assert "harness sheet" in sm.target_refusal(plan, hs)
    with pytest.raises(OperationRefused, match="harness sheet"):
        sm.plan_move(hs)
    scene.clearSelection()
    assert sm.target_refusal(sheet_carry.selection_plan(scene), lib["t"]).startswith("Nothing selected")


def test_a_collision_on_the_drop_cancels_the_move(two):
    lib = two
    win = lib["win"]
    _select(lib, "X5", "X6")
    sheet_carry.move_now(win, sheet_carry.selection_plan(win._scene), lib["t"], 0.0, 0.0)
    win._open_sheet(lib["sheet"])
    _select(lib, "A1")
    assert win.move_selection_to_sheet(lib["t"]) is True
    carry = win._carry
    assert carry is not None and win._current_sheet_id == lib["t"] and carry.outline.scene() is win._scene
    x5 = sheet_carry._body(_items(lib)["X5"]).center()
    carry.move_to(x5)                                   # A1's outline onto X5
    assert "would lie on X5" in carry.why and carry.outline.bad
    assert carry.drop() is False and win._carry is None
    assert _sheet_of("A1") == lib["sheet"], "everything stays on its sheet"
    assert "Not moved" in win.statusBar().currentMessage()
    # Outside the frame is a collision too; free space is not.
    win._open_sheet(lib["sheet"])
    _select(lib, "A1")
    assert win.move_selection_to_sheet(lib["t"])
    carry = win._carry
    carry.move_to(QPointF(-50, -50))
    assert "outside the sheet's frame" in carry.why
    area = sheet_carry.drawing_area(win._scene)
    spot = next(QPointF(x, y) for y in range(int(area.top()) + 60, int(area.bottom()) - 60, 10)
                for x in range(int(area.left()) + 60, int(area.right()) - 60, 10)
                if not (carry.move_to(QPointF(x, y)) or carry.why))
    carry.move_to(spot)
    assert carry.why == "" and not carry.outline.bad
    assert carry.drop() is True
    assert _sheet_of("A1") == lib["t"] and win._carry is None


def test_esc_cancels_and_a_drag_is_put_back(two):
    lib = two
    win = lib["win"]
    from app.canvas.move_session import MoveSession
    scene = _select(lib, "X6")
    item = _items(lib)["X6"]
    start = QPointF(item.pos())
    scene._move_session = MoveSession(scene, item)
    item.setPos(start + QPointF(30, 0))                 # dragged away, then held over T's tab
    scene._move_session.update()
    view = win._views[lib["sheet"]]
    assert win._start_drag_carry(view, lib["t"]) is True
    assert scene._move_session is None
    carry = win._carry
    assert carry is not None and carry.drag and win._current_sheet_id == lib["t"]
    carry.cancel()
    assert win._carry is None and _sheet_of("X6") == lib["sheet"]
    win._open_sheet(lib["sheet"])
    assert _items(lib)["X6"].pos() == start, "back where the drag started"


def test_claude_code_moves_items(two):
    lib = two
    out = lib["win"].ai_edit("Split the sheet", [{"op": "move_to_sheet", "items": ["X6"], "sheet": "T"}])
    assert out["changes"] == ["Moved X6 from S to T — 1 sheet port pair added."]
    assert _sheet_of("X6") == lib["t"]
    from app.ai_access.tools import ToolRefusal
    with pytest.raises(ToolRefusal, match="X6 is on T already|already"):
        lib["win"].ai_edit("Again", [{"op": "move_to_sheet", "items": ["X6"], "sheet": "T"}])
    lib["win"].undo_steps(1)
    assert _sheet_of("X6") == lib["sheet"] and not _ports(lib["t"])


# ── Junctions, labels, loose wires, mated pairs ─────────────────────────────

def _net_names(sheet_id: int) -> dict[int, str]:
    return {s.id: s.net_name for s in nq.get_wire_segments_for_sheet(sheet_id)}


def _tee(lib):
    """X5:2 — X6:2, and X7:1 ended on the middle of that wire (a junction). Returns (carrier, branch) segment ids."""
    from app.models.net import Point
    from test_lead_fitting import _pin
    win = lib["win"]
    _place(lib, lib["plug"], "X7", 250, 140, harness=lib["har"])
    before = set(_net_names(lib["sheet"]))
    _wire(lib, ("X5", "2"), ("X6", "2"))
    (carrier,) = set(_net_names(lib["sheet"])) - before
    a, p = _pin(lib, "X5", "2"), _pin(lib, "X7", "1")
    win._scene.snap_wire_middles = True
    win._scene.wire_drawn.emit([Point(p.x, p.y), Point(p.x - 20, p.y), Point(p.x - 20, a.y)])
    undo.mark()
    (branch,) = set(_net_names(lib["sheet"])) - before - {carrier}
    assert len(nq.get_junctions(lib["sheet"])) == 1
    return carrier, branch


def test_a_branch_on_a_moving_wire_is_bridged_at_its_junction(two):
    lib = two
    carrier, branch = _tee(lib)
    net = _net_names(lib["sheet"])[carrier]
    assert _net_names(lib["sheet"])[branch] == net
    scene = _select(lib, "X5", "X6")
    plan = sheet_carry.selection_plan(scene)
    assert carrier in plan.wires and branch not in plan.wires and len(plan.junctions) == 1
    assert [b.segment_id for b in plan.bridges] == [branch] and not plan.bridges[0].at_start
    sheet_carry.move_now(lib["win"], plan, lib["t"], 0.0, 0.0)
    assert not nq.get_junctions(lib["sheet"]) and len(nq.get_junctions(lib["t"])) == 1
    assert _sheet_of("X7") == lib["sheet"]
    assert _net_names(lib["sheet"])[branch] == net and net in _net_names(lib["t"]).values()
    stub = [s for s in nq.get_wire_segments_for_sheet(lib["t"]) if s.id not in plan.wires]
    assert len(stub) == 1 and stub[0].net_name == net, "the stub on the junction is the same net"
    group = _wire_between("X7", "X7")
    assert group is not None and len(group) == 2, "the branch and its stub are one physical wire"


def test_the_branch_alone_keeps_its_junction(two):
    lib = two
    carrier, branch = _tee(lib)
    scene = _select(lib, "X7")
    plan = sheet_carry.selection_plan(scene)
    assert not plan.wires and not plan.junctions
    assert [(b.segment_id, b.at_start, b.what) for b in plan.bridges] == [(branch, True, "X7:1")]
    sheet_carry.move_now(lib["win"], plan, lib["t"], 0.0, 0.0)
    assert len(nq.get_junctions(lib["sheet"])) == 1
    assert _net_names(lib["sheet"])[branch] == _net_names(lib["sheet"])[carrier]


def test_a_selected_wire_held_by_items_that_stay_stays(two):
    lib = two
    from app.canvas.items.wire_item import WireItem
    scene = lib["win"]._scene
    scene.clearSelection()
    wire = next(it for it in scene.items() if isinstance(it, WireItem) and not it.segment.locked)
    wire.setSelected(True)
    plan = sheet_carry.selection_plan(scene)
    assert plan.empty and len(plan.stays) == 1 and "stays: it is connected to X5 and X6" in plan.stays[0]
    assert sm.target_refusal(plan, lib["t"]) == plan.stays[0]
    assert lib["win"].move_selection_to_sheet(lib["t"]) is False and lib["win"]._carry is None
    assert "Not moved" in lib["win"].statusBar().currentMessage()


def test_labels_and_loose_wires_go_with_what_moves(two):
    lib = two
    from app.canvas.items.wire_item import WireItem
    from app.models.net import NetLabelData, Point
    win = lib["win"]
    seg = next(s for s in nq.get_wire_segments_for_sheet(lib["sheet"]) if not s.locked)
    a, b = seg.points[0], seg.points[1]
    label = NetLabelData(sheet_id=lib["sheet"], net_name="", x=(a.x + b.x) / 2, y=a.y)
    nq.create_net_label(label)
    win._scene.wire_drawn.emit([Point(120, 200), Point(160, 200)])       # a loose wire, on no pin
    undo.mark()
    win._open_sheet(lib["sheet"])
    loose = next(it for it in win._scene.items() if isinstance(it, WireItem)
                 and (it.segment.points[0].x, it.segment.points[0].y) == (120, 200))
    scene = _select(lib, "X5", "X6")
    loose.setSelected(True)
    plan = sheet_carry.selection_plan(scene)
    assert plan.labels == [label.id] and {seg.id, loose.segment_id} == set(plan.wires)
    sheet_carry.move_now(win, plan, lib["t"], 5.0, 5.0)
    assert [lab.id for lab in nq.get_net_labels_for_sheet(lib["t"])] == [label.id]
    moved = next(s for s in nq.get_wire_segments_for_sheet(lib["t"]) if s.id == loose.segment_id)
    assert (moved.points[0].x, moved.points[0].y) == (125, 205)


def test_a_mated_pair_moves_as_one(two):
    lib = two
    ids = {r["designation"]: r["id"] for r in db.fetchall(
        "SELECT ci.designation, p.id FROM placements p JOIN component_instances ci ON ci.id = p.instance_id")}
    db.execute("INSERT INTO connector_matings (sheet_id, placement_a, placement_b) VALUES (?, ?, ?)",
               (lib["sheet"], min(ids["X5"], ids["X6"]), max(ids["X5"], ids["X6"])))
    db.commit()
    plan = sm.plan_move(lib["sheet"], placement_ids=[ids["X6"]])
    assert plan.designations == ["X5", "X6"] and not plan.bridges
    assert plan.notes == ["X5 goes along with its mated connector X6."]


def test_a_moved_wire_on_top_of_one_already_there_is_a_collision(two):
    lib = two
    win = lib["win"]
    seg = next(s for s in nq.get_wire_segments_for_sheet(lib["sheet"]) if not s.locked)
    shapes = sheet_carry.CarryShapes(lines=[list(seg.points)])
    assert "would lie on top of W" in sheet_carry.collision(win._scene, shapes, 0.0, 0.0)
    assert sheet_carry.collision(win._scene, shapes, 0.0, 30.0) == ""


# ── The ways in ─────────────────────────────────────────────────────────────

def test_the_menus_list_the_other_logical_sheets(two):
    lib = two
    from PySide6.QtWidgets import QMenu
    win = lib["win"]
    project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    scene = _select(lib, "X6")
    menu = QMenu()
    moves = scene.move_to_sheet_menu(menu)
    assert list(moves.values()) == [lib["t"]], "logical sheets only, not this one"
    asked = []
    scene.move_to_sheet_requested.connect(asked.append)
    assert scene.choose_move_to_sheet(moves, next(iter(moves))) and asked[-1] == lib["t"]
    assert win._carry is not None, "Move to Sheet starts carrying"
    win._carry.cancel()
    win._open_sheet(lib["sheet"])
    _select(lib, "X6")
    win._fill_move_to_sheet_menu()
    assert [a.text().strip() for a in win._move_to_sheet_menu.actions()][-1].endswith("T")


def test_a_drag_held_over_another_sheet_is_carried_there(two, monkeypatch):
    lib = two
    win = lib["win"]
    from PySide6.QtCore import QPoint

    from app.canvas.move_session import MoveSession
    scene = _select(lib, "X6")
    item = _items(lib)["X6"]
    scene._move_session = MoveSession(scene, item)
    view = win._views[lib["sheet"]]
    viewport = view.canvas.viewport()
    outside = viewport.mapToGlobal(QPoint(-40, -40))
    monkeypatch.setattr(sheet_carry, "sheet_under", lambda _win, _pos: (lib["t"], False))
    win._watch_drag(view, viewport, outside)
    assert win._drag_hover == (view, lib["t"]) and win._hover_timer.isActive()
    assert "Hold to move the selection to T" in win.statusBar().currentMessage()
    win._watch_drag(view, viewport, viewport.mapToGlobal(QPoint(50, 50)))      # back inside: no longer held
    assert win._drag_hover is None and not win._hover_timer.isActive()
    win._watch_drag(view, viewport, outside)
    win._hover_timer.stop()
    win._on_drag_hover_timeout()                                              # the pause is over
    assert win._carry is not None and win._carry.drag and win._current_sheet_id == lib["t"]
    win._carry.cancel()


def _mouse(widget, kind, local, button, buttons):
    from PySide6.QtCore import QPointF as P
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    event = QMouseEvent(kind, P(local), P(widget.mapToGlobal(local)), button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, event)


def test_the_mouse_drops_and_esc_cancels(two):
    """The carry sees the events wherever they go: a click drops (Move to Sheet), a release drops (a drag)."""
    lib = two
    win = lib["win"]
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    win.resize(1400, 900)
    win.show()
    QApplication.processEvents()
    _select(lib, "X6")
    assert win.move_selection_to_sheet(lib["t"])
    carry = win._carry
    viewport = win._views[lib["t"]].canvas.viewport()
    centre = viewport.rect().center()
    _mouse(viewport, QEvent.Type.MouseMove, centre, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton)
    assert carry.over and carry.why == ""
    QApplication.sendEvent(viewport, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert win._carry is None and _sheet_of("X6") == lib["sheet"], "Esc: nothing moved"

    win._open_sheet(lib["sheet"])
    _select(lib, "X6")
    assert win.move_selection_to_sheet(lib["t"])
    viewport = win._views[lib["t"]].canvas.viewport()
    _mouse(viewport, QEvent.Type.MouseMove, centre, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton)
    _mouse(viewport, QEvent.Type.MouseButtonPress, centre, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    assert win._carry is None and _sheet_of("X6") == lib["t"], "a click drops it"
    here = sheet_carry._body(_items(lib)["X6"]).center()
    there = win._views[lib["t"]].canvas.mapToScene(centre)
    assert abs(here.x() - there.x()) <= 1.0 and abs(here.y() - there.y()) <= 1.0, "where the cursor was"
    win.undo_steps(1)

    # A drag: the release, sent to the sheet the drag started on, drops it on the target.
    from app.canvas.move_session import MoveSession
    win._open_sheet(lib["sheet"])
    scene = _select(lib, "X6")
    scene._move_session = MoveSession(scene, _items(lib)["X6"])
    source = win._views[lib["sheet"]]
    assert win._start_drag_carry(source, lib["t"])
    viewport = win._views[lib["t"]].canvas.viewport()
    _mouse(viewport, QEvent.Type.MouseMove, centre, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    target = source.canvas.viewport().mapFromGlobal(viewport.mapToGlobal(centre))
    _mouse(source.canvas.viewport(), QEvent.Type.MouseButtonRelease, target, Qt.MouseButton.LeftButton,
           Qt.MouseButton.NoButton)
    assert win._carry is None and _sheet_of("X6") == lib["t"]
    win.hide()


def test_a_real_drag_onto_a_tab_and_into_the_sheet(two):
    """Through the window, as the mouse does it: press on X6, hold over T's tab, release in T's drawing."""
    lib = two
    win = lib["win"]
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    win.resize(1400, 900)
    win.show()
    win._open_sheet(lib["t"])
    win._open_sheet(lib["sheet"])                       # both open as tabs, S in front
    QApplication.processEvents()
    handle = win.windowHandle()
    source = win._views[lib["sheet"]]
    scene = _select(lib, "X6")
    item = _items(lib)["X6"]
    start = QPoint(item.pos().toPoint())

    def in_window(widget, local: QPoint) -> QPoint:
        return win.mapFromGlobal(widget.mapToGlobal(local))

    press = source.canvas.mapFromScene(sheet_carry._body(item).center())
    at = in_window(source.canvas.viewport(), press)
    QTest.mousePress(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    QTest.mouseMove(handle, at + QPoint(12, 0))
    QTest.mouseMove(handle, at + QPoint(24, 0))
    assert scene._move_session is not None, "the selection is being dragged"
    bar = source.pane.tabs.tabBar()
    index = source.pane.tabs.indexOf(win._views[lib["t"]].canvas)
    tab = in_window(bar, bar.tabRect(index).center())
    QTest.mouseMove(handle, tab)
    QTest.mouseMove(handle, tab + QPoint(1, 0))
    assert win._drag_hover is not None and win._drag_hover[1] == lib["t"]
    for _ in range(80):                                 # held there: T comes to the front
        if win._carry is not None:
            break
        QTest.qWait(100)
    carry = win._carry
    assert carry is not None and carry.drag and win._current_sheet_id == lib["t"]
    target = win._views[lib["t"]].canvas.viewport()
    drop = in_window(target, target.rect().center())
    QTest.mouseMove(handle, drop - QPoint(5, 0))
    QTest.mouseMove(handle, drop)
    assert carry.over and carry.why == ""
    QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, drop)
    QApplication.processEvents()
    assert win._carry is None and _sheet_of("X6") == lib["t"]
    assert [p.port_name for p in _ports(lib["t"])] == ["X6.1"]
    # The next drag on the new sheet works as usual (nothing is left half pressed).
    moved = _items(lib)["X6"]
    at = in_window(target, win._views[lib["t"]].canvas.mapFromScene(sheet_carry._body(moved).center()))
    before = moved.pos()
    QTest.mousePress(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    QTest.mouseMove(handle, at + QPoint(15, 0))
    QTest.mouseMove(handle, at + QPoint(30, 0))
    QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at + QPoint(30, 0))
    QApplication.processEvents()
    assert _items(lib)["X6"].pos().x() > before.x(), "an ordinary move on the new sheet"
    win.undo_steps(2)
    assert _sheet_of("X6") == lib["sheet"]
    win._open_sheet(lib["sheet"])
    assert _items(lib)["X6"].pos().toPoint() == start, "and X6 is back where the drag began"
    win.hide()


def _drawn_on(win, sheet_id: int) -> set[str]:
    """The items the sheet's open view shows (not the database)."""
    from app.canvas.items.placement_item import PlacementItem
    return {it.placement_data.designation for it in win._views[sheet_id].scene.items()
            if isinstance(it, PlacementItem)}


def test_side_by_side_both_drawings_show_the_move(two):
    """Reported 2026-11-12: in split view the moved items only appeared after the sheet was closed and reopened."""
    lib = two
    win = lib["win"]
    win.show()
    win._open_sheet(lib["t"])
    win.set_sheet_layout("columns")
    win._move_view(win._views[lib["t"]], win._area.panes[1])       # S left, T right
    win._open_sheet(lib["sheet"])
    _select(lib, "X6")
    assert win.move_selection_to_sheet(lib["t"])
    carry = win._carry
    carry.move_to(sheet_carry.drawing_area(win._views[lib["t"]].scene).center())
    assert carry.drop() is True
    assert "X6" in _drawn_on(win, lib["t"]) and "X6" not in _drawn_on(win, lib["sheet"])
    from app.canvas.items.port_item import SheetPortItem
    for sheet_id in (lib["sheet"], lib["t"]):
        assert [it.port_data.port_name for it in win._views[sheet_id].scene.items()
                if isinstance(it, SheetPortItem)] == ["X6.1"]
    win.undo_steps(1)
    assert "X6" in _drawn_on(win, lib["sheet"]) and "X6" not in _drawn_on(win, lib["t"])
    win.set_sheet_layout("single")
    win.hide()
