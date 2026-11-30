# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — rules for wires lying on top of each other (logical sheets).

Two wires may run on top of each other (along the same line, over some
length) only if they share an end on one side and end somewhere different
on the other — the drawn line then visibly splits:
  allowed      X1:1 → X2:1  and  X1:1 → X2:2
  not allowed  X1:1 → X2:1  and  X1:1 → X2:1   (one unsplit line, two wires)
  not allowed  X1:1 → X2:1  and  X5:3 → X6:2   (nothing shared)
Crossing, or touching at a single point, is not "on top".

An end is identified by an *end key*: ("pin", instance id, pin id) on a pin
(a splice port is a pin of its own), ("port", name) on a sheet port, else
("pt", x, y) — its position, so a loose end shares nothing unless another
end is at exactly that point.

Two wires between the same two pins on separate routes are allowed but
reported (duplicates()).

Pure functions: no Qt, no database.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import NamedTuple

from app.models.net import Point

MIN_OVERLAP_MM = 0.5     # shorter common stretches are touching, not "on top"
LINE_TOL_MM = 0.05       # how far apart two legs may be and still be "on the same line"

EndKey = tuple


class WireEnds(NamedTuple):
    """A wire for the rule checks: its id, points and the keys of its two ends."""
    wire_id: int
    points: Sequence[Point]
    ends: tuple[EndKey, EndKey]


def point_key(p: Point) -> EndKey:
    return ("pt", round(p.x, 3), round(p.y, 3))


def _legs(points: Sequence[Point]) -> list[tuple[Point, Point]]:
    return [(a, b) for a, b in zip(points, points[1:]) if math.hypot(b.x - a.x, b.y - a.y) > 1e-9]


def _line_key(a: Point, b: Point) -> tuple:
    """Legs on the same infinite line share this key (rounded, direction-free)."""
    dx, dy = b.x - a.x, b.y - a.y
    if abs(dy) < 1e-9:
        return ("h", round(a.y, 2))
    if abs(dx) < 1e-9:
        return ("v", round(a.x, 2))
    angle = math.atan2(dy, dx) % math.pi
    # distance of the line from the origin, signed by its normal
    nx, ny = -math.sin(angle), math.cos(angle)
    return ("a", round(angle, 3), round(a.x * nx + a.y * ny, 1))


def leg_overlap(a: Point, b: Point, c: Point, d: Point) -> float:
    """Length along which leg c–d lies on leg a–b (0 if not on the same line)."""
    ux, uy = b.x - a.x, b.y - a.y
    length = math.hypot(ux, uy)
    if length < 1e-9:
        return 0.0
    ux, uy = ux / length, uy / length
    for p in (c, d):   # both ends of c–d on the line a–b
        if abs((p.x - a.x) * uy - (p.y - a.y) * ux) > LINE_TOL_MM:
            return 0.0
    tc = (c.x - a.x) * ux + (c.y - a.y) * uy
    td = (d.x - a.x) * ux + (d.y - a.y) * uy
    lo, hi = max(0.0, min(tc, td)), min(length, max(tc, td))
    return max(0.0, hi - lo)


def overlap_length(pa: Sequence[Point], pb: Sequence[Point]) -> float:
    """Total length along which two polylines lie on top of each other."""
    by_line: dict[tuple, list[tuple[Point, Point]]] = {}
    for leg in _legs(pb):
        by_line.setdefault(_line_key(*leg), []).append(leg)
    total = 0.0
    for a, b in _legs(pa):
        for c, d in by_line.get(_line_key(a, b), []):
            total += leg_overlap(a, b, c, d)
    return total


def may_overlap(ends_a: tuple[EndKey, EndKey], ends_b: tuple[EndKey, EndKey]) -> bool:
    """Share an end on one side, end somewhere different on the other."""
    a, b = set(ends_a), set(ends_b)
    shared = a & b
    return len(shared) == 1 and len(a) == 2 and len(b) == 2


def overlaps(wires: Iterable[WireEnds]) -> list[tuple[int, int]]:
    """Pairs of wires lying on top of each other against the rule."""
    items = list(wires)
    # Group legs by line so only legs on the same line are compared.
    lines: dict[tuple, set[int]] = {}
    for i, w in enumerate(items):
        for leg in _legs(w.points):
            lines.setdefault(_line_key(*leg), set()).add(i)
    candidates: set[tuple[int, int]] = set()
    for members in lines.values():
        ordered = sorted(members)
        for x in range(len(ordered)):
            for y in range(x + 1, len(ordered)):
                candidates.add((ordered[x], ordered[y]))
    out = []
    for i, j in sorted(candidates):
        a, b = items[i], items[j]
        if may_overlap(a.ends, b.ends):
            continue
        if overlap_length(a.points, b.points) > MIN_OVERLAP_MM:
            out.append((a.wire_id, b.wire_id))
    return out


def duplicates(wires: Iterable[WireEnds]) -> list[tuple[int, int]]:
    """Pairs of wires between the same two pins (on any route)."""
    seen: dict[frozenset, int] = {}
    out = []
    for w in wires:
        if not all(k and k[0] == "pin" for k in w.ends) or w.ends[0] == w.ends[1]:
            continue
        key = frozenset(w.ends)
        if key in seen:
            out.append((seen[key], w.wire_id))
        else:
            seen[key] = w.wire_id
    return out


def refusal(new_points: Sequence[Point], new_ends: tuple[EndKey, EndKey | None],
            existing: Iterable[WireEnds]) -> int | None:
    """
    While drawing: the id of an existing wire the new wire would lie on top
    of against the rule, else None. The new wire's far end may still be
    unknown (None, while it is being drawn): it may then lie on wires that
    share its start.
    """
    start, end = new_ends
    for w in existing:
        if overlap_length(new_points, w.points) <= MIN_OVERLAP_MM:
            continue
        if end is None:
            if start not in w.ends:
                return w.wire_id
        elif not may_overlap((start, end), w.ends):
            return w.wire_id
    return None
