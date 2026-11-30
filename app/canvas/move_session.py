# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — moving a selection on a logical sheet, live (design log §96).

MoveSession  started when a selected component / label / port is dragged
             (or the selection is nudged with the arrow keys). While the
             items move, wires follow in memory only:
               both ends moving   the whole wire moves, keeping its shape
                                  (also a wire that is selected itself);
               one end moving     that end stretches (rerouted at right
                                  angles, wire_geometry.move_end);
               neither            unchanged.
             A wire end is "moving" when it is on a pin of a moved
             component, on a selected sheet port, or on a junction that
             moves (a junction moves with the wire it sits in the middle of,
             when that wire moves whole). Labels on a wire that moves whole
             move with it; on a stretched wire they keep their place along
             their leg, so they stay on the wire.
LegDrag      a selected wire leg dragged sideways: the legs before and after
             it stretch; a leg ending on a pin keeps the pin and gets a short
             jog; labels and junctions on it move with it.

EndDrag      a selected wire's loose end dragged to another place — onto a
             pin, a flying lead's end then goes into that connector (§145).

LegDrag and MoveSession return a MoveResult on release: what to store (wire points, label and
junction positions). Nets are re-derived once, then.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF

from app.models.net import Point
from app.utils.wire_geometry import move_end, simplify

if TYPE_CHECKING:
    from app.canvas.sheet_scene import SheetScene

_TOL = 0.05      # mm: an end "on" a pin / port / junction


@dataclass
class MoveResult:
    wires: dict[int, list[Point]] = field(default_factory=dict)    # wire_segments id → points
    labels: list = field(default_factory=list)                      # NetLabelItems moved along
    junctions: dict[int, tuple[float, float]] = field(default_factory=dict)
    placements: list = field(default_factory=list)                  # parts moved with their device (§141)

    @property
    def empty(self) -> bool:
        return not (self.wires or self.labels or self.junctions or self.placements)


def _dist(a: Point, b: QPointF | Point) -> float:
    bx, by = (b.x(), b.y()) if isinstance(b, QPointF) else (b.x, b.y)
    return math.hypot(a.x - bx, a.y - by)


def apply_points(wire, points: list[Point]) -> None:
    """Redraw a wire with new points, keeping its selection (and selected leg)."""
    from dataclasses import replace
    selected, leg = wire.isSelected(), wire.selected_leg
    wire.update_points(replace(wire.segment, points=points))
    if selected:
        wire.selected_leg = leg


def _items(scene, cls) -> list:
    return [it for it in scene.items() if isinstance(it, cls)]


def nearest_on_polyline(points: list[Point], p: QPointF) -> tuple[int, float, QPointF]:
    """(leg index, fraction along it, point) of the point on the polyline nearest p."""
    best = (0, 0.0, QPointF(points[0].x, points[0].y))
    best_d = float("inf")
    for i, (a, b) in enumerate(zip(points, points[1:])):
        dx, dy = b.x - a.x, b.y - a.y
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p.x() - a.x) * dx + (p.y() - a.y) * dy) / l2))
        q = QPointF(a.x + t * dx, a.y + t * dy)
        d = math.hypot(q.x() - p.x(), q.y() - p.y())
        if d < best_d:
            best, best_d = (i, t, q), d
    return best


def _on_leg_middle(points: list[Point], p: QPointF) -> int | None:
    """The leg whose interior passes through p (not at the polyline's ends)."""
    if len(points) < 2:
        return None
    i, t, q = nearest_on_polyline(points, p)
    if math.hypot(q.x() - p.x(), q.y() - p.y()) > _TOL:
        return None
    if (i == 0 and t < 1e-6) or (i == len(points) - 2 and t > 1 - 1e-6):
        return None
    return i


class MoveSession:
    def __init__(self, scene: SheetScene, grabbed=None) -> None:
        from app.canvas.items.junction_item import JunctionItem
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.wire_item import WireItem
        self.scene = scene
        self.grabbed = grabbed
        selected = scene.selectedItems()
        self.moved = [it for it in selected if isinstance(it, (PlacementItem, NetLabelItem, SheetPortItem))]
        # A device's parts (§141) move with it, unselected: tied to it.
        moving = {it.instance_id for it in self.moved if isinstance(it, PlacementItem)}
        if grabbed is not None and isinstance(grabbed, PlacementItem):
            moving.add(grabbed.instance_id)
        self.tied = [it for it in _items(scene, PlacementItem)
                     if not it.isSelected() and it is not grabbed
                     and it.placement_data.parent_instance_id in moving
                     and it.placement_data.part_role != "assembly_end"]
        self.moved += self.tied
        moving |= {it.instance_id for it in self.tied}
        self.start = {id(it): QPointF(it.pos()) for it in self.moved}
        if grabbed is not None and id(grabbed) not in self.start:
            self.start[id(grabbed)] = QPointF(grabbed.pos())
        placements = [it for it in self.moved if isinstance(it, PlacementItem)]
        ports = [it for it in self.moved if isinstance(it, SheetPortItem)]
        selected_wires = {id(w) for w in selected if isinstance(w, WireItem)}

        # Pins of moved components, as (item, local point), with their scene position now.
        pins = [(pl, QPointF(pp.x, pp.y)) for pl in placements for pp in pl.pin_points()]
        self.wires: list[tuple[WireItem, list[Point]]] = []   # (item, original points)
        self.follow: dict[tuple[int, int], tuple] = {}   # (wire idx, end) → ("pin", item, local) | ("port", item)
        self.rigid: set[int] = set()
        for w in _items(scene, WireItem):
            pts = [Point(p.x, p.y) for p in w.segment.points]
            if len(pts) < 2:
                continue
            self.wires.append((w, pts))
            idx = len(self.wires) - 1
            for end, p in ((0, pts[0]), (1, pts[-1])):
                hit = next((("pin", pl, lp) for pl, lp in pins
                            if _dist(p, pl.mapToScene(lp)) <= _TOL), None)
                if hit is None:
                    hit = next((("port", pt) for pt in ports if _dist(p, pt.pos()) <= _TOL), None)
                if hit is not None:
                    self.follow[(idx, end)] = hit
            if (id(w) in selected_wires or ((idx, 0) in self.follow and (idx, 1) in self.follow)
                    or (w.segment.locked and w.segment.owner_instance_id in moving)):
                self.rigid.add(idx)          # a pre-wired lead's loose end goes with its device too

        # Junctions in the middle of a wire that moves whole move with it; wires
        # ending on such a junction then have a moving end too.
        self.junctions: dict[int, tuple] = {}   # id(junction item) → (item, carrier wire idx, start pos)
        changed = True
        while changed:
            changed = False
            for j in _items(scene, JunctionItem):
                if id(j) in self.junctions:
                    continue
                carrier = next((i for i in self.rigid if _on_leg_middle(self.wires[i][1], j.pos()) is not None),
                               None)
                if carrier is None:
                    continue
                self.junctions[id(j)] = (j, carrier, QPointF(j.pos()))
                for idx, (_w, pts) in enumerate(self.wires):
                    for end, p in ((0, pts[0]), (1, pts[-1])):
                        if (idx, end) not in self.follow and _dist(p, j.pos()) <= _TOL:
                            self.follow[(idx, end)] = ("junction", j)
                            if (idx, 1 - end) in self.follow and idx not in self.rigid:
                                self.rigid.add(idx)
                                changed = True

        # Labels on affected wires (not selected ones: those move themselves).
        from app.canvas.wire_links import wire_under_label
        affected = {i for i in range(len(self.wires))
                    if i in self.rigid or (i, 0) in self.follow or (i, 1) in self.follow}
        index_of = {id(w): i for i, (w, _p) in enumerate(self.wires)}
        self.labels: list = []        # (label, wire idx, leg, t, start pos)
        for lab in _items(scene, NetLabelItem):
            if lab.isSelected():
                continue
            w = wire_under_label(scene, lab.pos().x(), lab.pos().y(), horizontal=not lab.is_vertical)
            idx = index_of.get(id(w)) if w is not None else None
            if idx is None or idx not in affected:
                continue
            leg, t, _q = nearest_on_polyline(self.wires[idx][1], lab.pos())
            self.labels.append((lab, idx, leg, t, QPointF(lab.pos())))
        self._last: dict[int, list[Point]] = {}

    # ── Live ──────────────────────────────────────────────────────────────────

    def _target(self, how: tuple) -> QPointF:
        if how[0] == "pin":
            return how[1].mapToScene(how[2])
        return QPointF(how[1].pos())

    def delta(self) -> QPointF:
        """How far the selection has moved (the grabbed item, else the first moved one)."""
        ref = self.grabbed or (self.moved[0] if self.moved else None)
        if ref is None:
            return QPointF(0, 0)
        return ref.pos() - self.start[id(ref)]

    def update(self, delta: QPointF | None = None) -> None:
        d = self.delta() if delta is None else delta
        for it in self.tied:                         # parts follow their device (§141)
            target = self.start[id(it)] + d
            if it.pos() != target:
                it._dragging = False
                it.setPos(target)
        junction_moves: dict[int, QPointF] = {}
        new_points: dict[int, list[Point]] = {}
        for idx, (_w, pts) in enumerate(self.wires):
            if idx not in self.rigid:
                continue
            # The whole wire moves with its first followed end (or the selection).
            off = d
            for end in (0, 1):
                how = self.follow.get((idx, end))
                if how is not None and how[0] != "junction":
                    p = pts[0] if end == 0 else pts[-1]
                    t = self._target(how)
                    off = QPointF(t.x() - p.x, t.y() - p.y)
                    break
            moved = [Point(round(p.x + off.x(), 6), round(p.y + off.y(), 6)) for p in pts]
            new_points[idx] = moved
            for j, carrier, start in self.junctions.values():
                if carrier == idx:
                    junction_moves[id(j)] = start + off
        for key, (j, _carrier, _start) in self.junctions.items():
            if key in junction_moves:
                j.setPos(junction_moves[key])
        for idx, (w, pts) in enumerate(self.wires):
            current = new_points.get(idx, pts)
            for end in (0, 1):
                how = self.follow.get((idx, end))
                if how is None:
                    continue
                t = self._target(how)
                target = Point(round(t.x(), 6), round(t.y(), 6))
                here = current[0] if end == 0 else current[-1]
                if _dist(here, target) > 1e-6:
                    current = move_end(current, end == 0, target)
            if current != pts or idx in self._last:
                apply_points(w, current)
                self._last[idx] = current
        for lab, idx, leg, frac, start in self.labels:
            now = self._last.get(idx)
            if now is None:
                continue
            if idx in self.rigid:
                off = QPointF(now[0].x - self.wires[idx][1][0].x, now[0].y - self.wires[idx][1][0].y)
                lab.setPos(start + off)
            elif leg < len(now) - 1:
                a, b = now[leg], now[leg + 1]
                lab.setPos(QPointF(a.x + (b.x - a.x) * frac, a.y + (b.y - a.y) * frac))
            else:
                lab.setPos(nearest_on_polyline(now, lab.pos())[2])

    # ── Done ──────────────────────────────────────────────────────────────────

    def cancel(self) -> None:
        """Put everything back where the move started (a mating refused at "connect?", §137)."""
        from app.canvas.items.placement_item import PlacementItem
        for it in [*self.moved, *([self.grabbed] if self.grabbed is not None else [])]:
            start = self.start.get(id(it))
            if start is None:
                continue
            if isinstance(it, PlacementItem):
                it._dragging = False                  # no grid or mating snap on the way back
            it.setPos(start)
        for idx in list(self._last):
            w, original = self.wires[idx]
            apply_points(w, original)
        self._last.clear()
        for lab, _idx, _leg, _t, start in self.labels:
            lab.setPos(start)
        for j, _carrier, start in self.junctions.values():
            j.setPos(start)

    def finish(self) -> MoveResult:
        result = MoveResult()
        result.placements = [it for it in self.tied if it.pos() != self.start[id(it)]]
        for idx, pts in self._last.items():
            w, original = self.wires[idx]
            if pts != original:
                result.wires[w.segment_id] = pts
        for lab, _idx, _leg, _t, start in self.labels:
            if lab.pos() != start:
                result.labels.append(lab)
        for j, _carrier, start in self.junctions.values():
            if j.pos() != start:
                result.junctions[j.junction_id] = (j.pos().x(), j.pos().y())
        return result


class LegDrag:
    """Drag one selected leg of a wire sideways (select first, then drag)."""

    def __init__(self, scene: SheetScene, wire, leg: int, press: QPointF) -> None:
        from app.canvas.items.junction_item import JunctionItem
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.wire_links import end_key_at, wire_under_label
        self.scene, self.wire, self.leg, self.press = scene, wire, leg, QPointF(press)
        self.points = [Point(p.x, p.y) for p in wire.segment.points]
        a, b = self.points[leg], self.points[leg + 1]
        self.axis = "y" if abs(a.y - b.y) < 1e-6 else "x" if abs(a.x - b.x) < 1e-6 else None
        self.moved = False
        # Ends that must stay put: on a pin, a port or a junction (else free: it moves).
        self.fixed = [end_key_at(scene, self.points[0])[0] != "pt" or self._at_junction(self.points[0]),
                      end_key_at(scene, self.points[-1])[0] != "pt" or self._at_junction(self.points[-1])]
        self.labels = [(lab, QPointF(lab.pos())) for lab in scene.items()
                       if isinstance(lab, NetLabelItem)
                       and wire_under_label(scene, lab.pos().x(), lab.pos().y(), not lab.is_vertical) is wire]
        self.junctions = [(j, QPointF(j.pos())) for j in scene.items()
                          if isinstance(j, JunctionItem) and self._on_this_leg(j.pos())]
        from app.canvas.items.wire_item import WireItem
        self.others = []   # (wire, points, end) ending on a junction of this leg
        for w in scene.items():
            if not isinstance(w, WireItem) or w is wire or len(w.segment.points) < 2:
                continue
            pts = [Point(p.x, p.y) for p in w.segment.points]
            for j, start in self.junctions:
                for end, p in ((0, pts[0]), (1, pts[-1])):
                    if _dist(p, start) <= _TOL:
                        self.others.append((w, pts, end, j))
        self.result_points: list[Point] | None = None
        self._other_points: dict[int, list[Point]] = {}

    def _at_junction(self, p: Point) -> bool:
        from app.canvas.items.junction_item import JunctionItem
        return any(isinstance(j, JunctionItem) and _dist(p, j.pos()) <= _TOL for j in self.scene.items())

    def _on_this_leg(self, p: QPointF) -> bool:
        a, b = self.points[self.leg], self.points[self.leg + 1]
        if self.axis == "y":
            return abs(p.y() - a.y) <= _TOL and min(a.x, b.x) < p.x() < max(a.x, b.x)
        if self.axis == "x":
            return abs(p.x() - a.x) <= _TOL and min(a.y, b.y) < p.y() < max(a.y, b.y)
        _i, t, q = nearest_on_polyline([a, b], p)     # an angled leg: on its interior
        return math.hypot(q.x() - p.x(), q.y() - p.y()) <= _TOL and 1e-6 < t < 1 - 1e-6

    @property
    def draggable(self) -> bool:
        a, b = self.points[self.leg], self.points[self.leg + 1]
        return math.hypot(b.x - a.x, b.y - a.y) > 1e-9

    # ── Angled legs: moved parallel to themselves ─────────────────────────────

    def _unit(self) -> tuple[float, float, float, float]:
        """The angled leg's direction (ux, uy) and the normal (nx, ny) it moves along."""
        a, b = self.points[self.leg], self.points[self.leg + 1]
        length = math.hypot(b.x - a.x, b.y - a.y)
        ux, uy = (b.x - a.x) / length, (b.y - a.y) / length
        return ux, uy, -uy, ux

    def moved_angled(self, dx: float, dy: float) -> list[Point]:
        """
        The wire with its angled leg moved by (dx, dy), keeping its angle and
        length. At each corner the drag is split along the neighbouring leg:
        the part along it slides the corner, the part across it becomes a new
        leg (dragging between two horizontal legs: left / right slides,
        up / down grows vertical legs from their ends).
        """
        pts, i = self.points, self.leg
        n = len(pts)
        a, b = pts[i], pts[i + 1]
        ux, uy, _nx, _ny = self._unit()
        span = math.hypot(b.x - a.x, b.y - a.y)
        s = min(2.0, span / 3)

        def moved(p: Point) -> Point:
            return Point(round(p.x + dx, 6), round(p.y + dy, 6))

        def corner(neighbour_far: Point, near: Point) -> list[Point]:
            """The corner `near` of the neighbour leg from `neighbour_far`: slide, then jog."""
            vx, vy = near.x - neighbour_far.x, near.y - neighbour_far.y
            length = math.hypot(vx, vy)
            if length < 1e-9:
                return [moved(near)]
            vx, vy = vx / length, vy / length
            along = dx * vx + dy * vy
            slid = Point(round(near.x + vx * along, 6), round(near.y + vy * along, 6))
            target = moved(near)
            return [slid, target] if math.hypot(target.x - slid.x, target.y - slid.y) > 1e-6 else [target]

        if i == 0 and self.fixed[0]:
            stub = Point(round(a.x + ux * s, 6), round(a.y + uy * s, 6))
            head = [a, stub, moved(stub)]
        elif i == 0:
            head = [moved(a)]
        else:
            head = list(pts[:i]) + corner(pts[i - 1], a)
        if i + 1 == n - 1 and self.fixed[1]:
            stub = Point(round(b.x - ux * s, 6), round(b.y - uy * s, 6))
            tail = [moved(stub), stub, b]
        elif i + 1 == n - 1:
            tail = [moved(b)]
        else:
            tail = list(reversed(corner(pts[i + 2], b))) + list(pts[i + 2:])
        return simplify(head + tail)

    def _snap(self, v: float) -> float:
        g = getattr(self.scene, "wire_snap_grid_mm", 0) or 0
        return round(v / g) * g if g > 0 else v

    def moved_points(self, value: float) -> list[Point]:
        """The wire with the leg at x (vertical leg) / y (horizontal leg) = value."""
        pts, i = self.points, self.leg
        n = len(pts)
        a, b = pts[i], pts[i + 1]

        def at(p: Point) -> Point:
            return Point(p.x, value) if self.axis == "y" else Point(value, p.y)

        def stub(end: Point, toward: Point) -> Point:
            span = abs(toward.x - end.x) if self.axis == "y" else abs(toward.y - end.y)
            length = min(2.0, span / 3) if span > 0 else 0.0
            if self.axis == "y":
                return Point(end.x + math.copysign(length, toward.x - end.x), end.y)
            return Point(end.x, end.y + math.copysign(length, toward.y - end.y))

        head = list(pts[:i])
        if i == 0 and self.fixed[0]:
            s = stub(a, b)
            head = [a, s]
            first = at(s)
        else:
            first = at(a)
        tail = list(pts[i + 2:])
        if i + 1 == n - 1 and self.fixed[1]:
            s = stub(b, a)
            last = at(s)
            tail = [s, b]
        else:
            last = at(b)
        return simplify(head + [first, last] + tail)

    def update(self, pos: QPointF) -> None:
        if not self.draggable:
            return
        if self.axis is None:               # an angled leg follows the mouse, in grid steps
            dx = self._snap(pos.x() - self.press.x())
            dy = self._snap(pos.y() - self.press.y())
            self.moved = self.moved or abs(dx) > 1e-6 or abs(dy) > 1e-6
            new = self.moved_angled(dx, dy)
            self._show(new, QPointF(dx, dy))
            return
        a = self.points[self.leg]
        value = self._snap(pos.y() if self.axis == "y" else pos.x())
        start = a.y if self.axis == "y" else a.x
        self.moved = self.moved or abs(value - start) > 1e-6
        new = self.moved_points(value)
        off = QPointF(0, value - start) if self.axis == "y" else QPointF(value - start, 0)
        self._show(new, off)

    def _show(self, new: list[Point], off: QPointF) -> None:
        """Draw the wire with the moved leg; its labels and junctions move along."""
        self.result_points = new
        apply_points(self.wire, new)
        for j, s in self.junctions:
            j.setPos(s + off)
        for w, pts, end, j in self.others:
            target = Point(round(j.pos().x(), 6), round(j.pos().y(), 6))
            moved = move_end(pts, end == 0, target)
            self._other_points[w.segment_id] = moved
            apply_points(w, moved)
        for lab, s in self.labels:
            if self._on_this_leg(s):
                lab.setPos(s + off)
            else:
                lab.setPos(nearest_on_polyline(new, s)[2])

    def finish(self) -> MoveResult:
        result = MoveResult()
        if not self.moved or self.result_points is None:
            return result
        result.wires[self.wire.segment_id] = self.result_points
        result.wires.update(self._other_points)
        result.labels = [lab for lab, s in self.labels if lab.pos() != s]
        result.junctions = {j.junction_id: (j.pos().x(), j.pos().y())
                            for j, s in self.junctions if j.pos() != s}
        return result


END_GRAB_MM = 1.5     # a press this close to a selected wire's loose end drags the end


class EndDrag:
    """
    Drag a loose end of a selected wire (§145): it follows the pointer,
    snapping to pins, the rest of the wire re-routed at right angles. The
    scene hands the new points to the window on release (wire_end_moved) —
    it decides whether the end may be there.
    """

    def __init__(self, scene: SheetScene, wire, at_start: bool, press: QPointF) -> None:
        self.scene, self.wire, self.at_start, self.press = scene, wire, at_start, QPointF(press)
        self.points = [Point(p.x, p.y) for p in wire.segment.points]
        self.result_points: list[Point] | None = None

    @staticmethod
    def end_at(scene: SheetScene, wire, pos: QPointF) -> bool | None:
        """Pressed on a loose end of this wire: True its start, False its end, None neither."""
        from app.canvas.items.junction_item import JunctionItem
        from app.canvas.wire_links import end_key_at
        pts = wire.segment.points
        if len(pts) < 2:
            return None
        junctions = [j.pos() for j in scene.items() if isinstance(j, JunctionItem)]
        for at_start, p in ((False, pts[-1]), (True, pts[0])):
            if _dist(p, pos) > END_GRAB_MM or end_key_at(scene, p)[0] != "pt":
                continue
            if any(_dist(p, j) <= _TOL for j in junctions):
                continue                   # joined to another wire there: that end stays
            return at_start
        return None

    @staticmethod
    def grab(scene: SheetScene, pos: QPointF):
        """(the selected wire, its start?) whose loose end is under pos, or None."""
        from app.canvas.items.wire_item import WireItem
        for w in scene.selectedItems():
            if isinstance(w, WireItem):
                at_start = EndDrag.end_at(scene, w, pos)
                if at_start is not None:
                    return w, at_start
        return None

    def update(self, pos: QPointF) -> None:
        hit = self.scene.find_pin(pos.x(), pos.y())
        if hit is not None:
            target = Point(hit.x, hit.y)
        else:
            grid = getattr(self.scene, "wire_snap_grid_mm", None) or getattr(self.scene, "snap_grid_mm", 0.5) or 0.5
            target = Point(round(pos.x() / grid) * grid, round(pos.y() / grid) * grid)
        old = self.points[0] if self.at_start else self.points[-1]
        if _dist(old, target) < 1e-6:
            self.result_points = None
            apply_points(self.wire, self.points)
            return
        self.result_points = simplify(move_end(self.points, self.at_start, target))
        apply_points(self.wire, self.result_points)

    def cancel(self) -> None:
        apply_points(self.wire, self.points)
