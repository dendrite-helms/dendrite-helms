# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — wire polyline geometry.

Pure functions (no Qt, no database). Wires are drawn orthogonally; holding
Shift in the wire tool draws a leg at an angle in ANGLE_STEP_DEG steps
(angle_snap). move_end keeps a polyline attached when the component pin at
one end moves: orthogonal legs rubber-band, an angled leg just stretches.
"""

from __future__ import annotations

import heapq
import itertools
import math

from app.models.net import Point

_TOL = 0.001  # mm
ANGLE_STEP_DEG = 5.0


def _same(a: float, b: float) -> bool:
    return math.isclose(a, b, abs_tol=_TOL)


def _is_horizontal(a: Point, b: Point) -> bool:
    return _same(a.y, b.y) and not _same(a.x, b.x)


def _is_vertical(a: Point, b: Point) -> bool:
    return _same(a.x, b.x) and not _same(a.y, b.y)


def simplify(points: list[Point]) -> list[Point]:
    """Drop consecutive duplicates and middle points of straight runs."""
    out: list[Point] = []
    for p in points:
        if out and _same(p.x, out[-1].x) and _same(p.y, out[-1].y):
            continue
        out.append(p)
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if _straight_through(a, b, c):
            del out[i]
        else:
            i += 1
    return out


def _straight_through(a: Point, b: Point, c: Point) -> bool:
    """b lies on the straight line a → c, between them (any angle)."""
    abx, aby, bcx, bcy = b.x - a.x, b.y - a.y, c.x - b.x, c.y - b.y
    cross = abx * bcy - aby * bcx
    scale = max(math.hypot(abx, aby) * math.hypot(bcx, bcy), 1e-12)
    return abs(cross) / scale < 1e-6 and abx * bcx + aby * bcy > 0


def angle_snap(start: Point, cursor: Point, grid: float = 0.0,
               step_deg: float = ANGLE_STEP_DEG) -> tuple[Point, float, float]:
    """
    The end of a straight leg from start towards cursor whose angle is a
    multiple of step_deg. With a grid, the end is where that line crosses a
    grid line (x or y a multiple of grid) nearest the cursor, so it lies on
    the edge of a grid square — on a corner when it crosses both, e.g. a 45°
    diagonal from a grid point. Without, the end follows the cursor's
    distance along the line. Returns (end, angle in degrees counter-clockwise
    from +x as seen on screen, length).
    """
    dx, dy = cursor.x - start.x, cursor.y - start.y
    if math.hypot(dx, dy) < _TOL:
        return Point(start.x, start.y), 0.0, 0.0
    screen_angle = math.degrees(math.atan2(-dy, dx))      # y points down on the sheet
    angle = (round(screen_angle / step_deg) * step_deg) % 360.0
    ux, uy = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
    if abs(ux) < 1e-12:
        ux = 0.0
    if abs(uy) < 1e-12:
        uy = 0.0
    wanted = max(dx * ux + dy * uy, 0.0)     # the cursor's distance along the line
    if grid <= 0:
        t = wanted
    else:
        crossings: list[float] = []
        for origin, u in ((start.x, ux), (start.y, uy)):
            if u == 0.0:
                continue
            k0 = round((origin + u * wanted) / grid)
            for k in range(k0 - 2, k0 + 3):
                t_k = (k * grid - origin) / u
                if t_k > _TOL:
                    crossings.append(t_k)
        t = min(crossings, key=lambda c: abs(c - wanted)) if crossings else wanted
    x, y = start.x + ux * t, start.y + uy * t
    if grid > 0:   # land exactly on the grid line(s) crossed, without float noise
        x = round(x / grid) * grid if abs(x / grid - round(x / grid)) < 1e-6 else x
        y = round(y / grid) * grid if abs(y / grid - round(y / grid)) < 1e-6 else y
    end = Point(round(x, 6), round(y, 6))
    return end, angle, math.hypot(end.x - start.x, end.y - start.y)


def move_end(points: list[Point], at_start: bool, new_end: Point) -> list[Point]:
    """
    Return a copy of an orthogonal polyline with one end moved to new_end,
    rerouted so every leg stays horizontal or vertical. The other end does
    not move.

    - If the leg into the moving end has a leg before it, the corner between
      them slides along that earlier leg (the usual schematic rubber-band).
    - A single straight leg becomes a Z with its middle leg halfway along,
      so the wire still leaves both ends in its original direction.
    - An angled leg (drawn with Shift) just stretches: its end moves, no
      corner is added.
    - Anything else (a zero-length leg) gets an L.
    """
    pts = [Point(p.x, p.y) for p in points]
    if at_start:
        pts.reverse()
    if len(pts) < 2:
        result = [new_end]
    else:
        last, prev = pts[-1], pts[-2]
        if len(pts) >= 3 and _is_horizontal(prev, last) and _is_vertical(pts[-3], prev):
            pts[-2] = Point(prev.x, new_end.y)
            pts[-1] = new_end
        elif len(pts) >= 3 and _is_vertical(prev, last) and _is_horizontal(pts[-3], prev):
            pts[-2] = Point(new_end.x, prev.y)
            pts[-1] = new_end
        elif len(pts) == 2 and _is_horizontal(prev, last):
            mx = (prev.x + new_end.x) / 2
            pts[-1:] = [Point(mx, prev.y), Point(mx, new_end.y), new_end]
        elif len(pts) == 2 and _is_vertical(prev, last):
            my = (prev.y + new_end.y) / 2
            pts[-1:] = [Point(prev.x, my), Point(new_end.x, my), new_end]
        elif not _same(prev.x, last.x) and not _same(prev.y, last.y):
            pts[-1] = new_end      # angled leg: stretch it
        else:
            pts[-1:] = [Point(new_end.x, prev.y), new_end]
        result = simplify(pts)
    if at_start:
        result.reverse()
    return result


# ── A wire end on a device box's pin: leave the box outward (§142, hand test 2026-11-08) ──
#
# A box is (left, top, right, bottom) in sheet mm; `out` is the unit direction
# (±1, 0) / (0, ±1) pointing out of the box from the pin's side.

Box = tuple[float, float, float, float]


def _leg_hits_box(a: Point, b: Point, box: Box) -> bool:
    """The leg a → b touches the box (its border counts: a wire lying on the edge looks hidden)."""
    left, top, right, bottom = box
    if _same(a.y, b.y):
        return (top - _TOL <= a.y <= bottom + _TOL
                and max(a.x, b.x) >= left - _TOL and min(a.x, b.x) <= right + _TOL)
    if _same(a.x, b.x):
        return (left - _TOL <= a.x <= right + _TOL
                and max(a.y, b.y) >= top - _TOL and min(a.y, b.y) <= bottom + _TOL)
    for k in range(1, 50):                                   # an angled leg: sampled
        x, y = a.x + (b.x - a.x) * k / 50, a.y + (b.y - a.y) * k / 50
        if left < x < right and top < y < bottom:
            return True
    return False


def _drop_spikes(points: list[Point]) -> list[Point]:
    """Remove corners where a wire runs back along the leg it came on (a U-turn on one line)."""
    out = list(points)
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        abx, aby, bcx, bcy = b.x - a.x, b.y - a.y, c.x - b.x, c.y - b.y
        if abs(abx * bcy - aby * bcx) < 1e-9 and abx * bcx + aby * bcy < 0:
            del out[i]
            out = simplify(out)
            i = max(i - 1, 1)
        else:
            i += 1
    return out


def _inside(p: Point, box: Box) -> bool:
    left, top, right, bottom = box
    return left + _TOL < p.x < right - _TOL and top + _TOL < p.y < bottom - _TOL


def runs_through_box(points: list[Point], at_start: bool, box: Box, out: tuple[int, int]) -> bool:
    """
    Whether a wire attached at one end (at_start or not) to a pin on the
    box's border runs over the box: its last leg must leave the pin straight
    out of its side, and no other leg may touch the box.
    """
    pts = list(reversed(points)) if at_start else list(points)
    if len(pts) < 2:
        return False
    pin, prev = pts[-1], pts[-2]
    dx, dy = prev.x - pin.x, prev.y - pin.y
    straight_out = (_same(dy, 0.0) and dx * out[0] > _TOL) if out[0] else (_same(dx, 0.0) and dy * out[1] > _TOL)
    if not straight_out:
        return True
    return any(_leg_hits_box(a, b, box) for a, b in zip(pts[:-2], pts[1:-1]))


def _outward(edge: float, sign: int, clearance: float, grid: float) -> float:
    """A line `clearance` mm or more outside a box edge, on the grid when there is one."""
    v = edge + sign * clearance
    if grid > 0:
        v = math.ceil(v / grid - 1e-9) * grid if sign > 0 else math.floor(v / grid + 1e-9) * grid
    return round(v, 6)


def route_to_box_pin(points: list[Point], at_start: bool, pin: Point, box: Box,
                     out: tuple[int, int], grid: float = 0.0, clearance: float = 2.5) -> list[Point] | None:
    """
    The wire with its end (at_start or not) moved to `pin` on the box's
    border, rerouted round the box: the wire is kept from its other end up
    to where it first comes near the box (an earlier detour round it is
    dropped, so moving a pin back and forth does not pile detours up), the
    rest goes the shortest way with the fewest corners round the box, and
    the last leg leaves the pin straight out of its side. None when there
    is no such way (the other end is on the box too).
    """
    pts = list(reversed(points)) if at_start else list(points)
    pts = pts[:-1]                                           # the old end
    if not pts:
        return None
    left, top, right, bottom = box
    reach = clearance + max(grid, 0.0) + 2 * _TOL            # a detour round the box lies within this
    zone = (left - reach, top - reach, right + reach, bottom + reach)
    first_near = next((k for k, p in enumerate(pts) if _inside(p, zone)), len(pts))
    kept = pts[:max(first_near, 1)]
    q = kept[-1]
    if _inside(q, (left - _TOL, top - _TOL, right + _TOL, bottom + _TOL)) or _leg_hits_box(q, q, box):
        return None
    sx = _outward(right if out[0] > 0 else left, out[0], clearance, grid) if out[0] else pin.x
    sy = _outward(bottom if out[1] > 0 else top, out[1], clearance, grid) if out[1] else pin.y
    s = Point(sx, sy)
    xs = sorted({round(v, 6) for v in (q.x, s.x, _outward(left, -1, clearance, grid),
                                       _outward(right, 1, clearance, grid))})
    ys = sorted({round(v, 6) for v in (q.y, s.y, _outward(top, -1, clearance, grid),
                                       _outward(bottom, 1, clearance, grid))})

    start = (xs.index(round(q.x, 6)), ys.index(round(q.y, 6)))
    goal = (xs.index(round(s.x, 6)), ys.index(round(s.y, 6)))
    came_in = None
    if len(kept) >= 2:
        a = kept[-2]
        came_in = ((q.x > a.x) - (q.x < a.x), (q.y > a.y) - (q.y < a.y))
    final = (-out[0], -out[1])                               # the direction of the last leg, into the pin
    bend = clearance                                         # a corner costs this many mm
    tie = itertools.count()
    heap: list = [(0.0, next(tie), start, came_in)]
    parent: dict = {(start, came_in): None}
    dist: dict = {(start, came_in): 0.0}
    done: set = set()
    found: tuple[float, tuple] | None = None
    while heap:
        cost, _n, node, d = heapq.heappop(heap)
        if found is not None and cost >= found[0]:
            break
        if (node, d) in done:
            continue
        done.add((node, d))
        if node == goal:
            total = cost + (bend if d is not None and d != final else 0.0)
            if found is None or total < found[0]:
                found = (total, (node, d))
            continue
        i, j = node
        for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ni, nj = i + step[0], j + step[1]
            if not (0 <= ni < len(xs) and 0 <= nj < len(ys)):
                continue
            a, b = Point(xs[i], ys[j]), Point(xs[ni], ys[nj])
            if _leg_hits_box(b, b, box) or _leg_hits_box(a, b, box) or ((ni, nj), step) in done:
                continue
            new_cost = cost + abs(b.x - a.x) + abs(b.y - a.y) + (bend if d is not None and d != step else 0.0)
            if new_cost < dist.get(((ni, nj), step), math.inf):
                dist[((ni, nj), step)] = new_cost
                parent[((ni, nj), step)] = (node, d)
                heapq.heappush(heap, (new_cost, next(tie), (ni, nj), step))
    if found is None:
        return None
    path, st = [], found[1]
    while st is not None:
        (i, j), _d = st
        path.append(Point(xs[i], ys[j]))
        st = parent[st]
    path.reverse()
    result = _drop_spikes(simplify(kept[:-1] + path + [pin]))
    if at_start:
        result.reverse()
    return result
