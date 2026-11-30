# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the "wires on top of each other" rule from stored data
(utils/wire_rules): which wires of a logical sheet overlap against the rule,
which run between the same two pins, and the DRC entries for both.

A wire's ends come from its wire_connection: from = the polyline's first
point, to = its last (link_segment_to_pins); an end on no pin is keyed by
the sheet port there, else by its position.
"""

from __future__ import annotations

import math

from app.database.connection import db
from app.models.net import DrcViolation, Point
from app.utils import wire_rules as wr

_PORT_TOL_MM = 0.05


def sheet_wire_ends(sheet_id: int) -> list[wr.WireEnds]:
    """Every drawn wire on the sheet with the keys of its ends (wire_id = wire_segments id)."""
    import json

    from app.database.net_queries import get_sheet_ports_for_sheet
    ports = [(p.x, p.y, p.port_name) for p in get_sheet_ports_for_sheet(sheet_id)]

    def key_at(pt: Point, inst, pin) -> wr.EndKey:
        if inst is not None and pin is not None:
            return ("pin", inst, pin)
        for x, y, name in ports:
            if math.hypot(x - pt.x, y - pt.y) <= _PORT_TOL_MM:
                return ("port", name)
        return wr.point_key(pt)

    out = []
    for r in db.fetchall(
        """
        SELECT ws.id, ws.points_json, wc.from_instance_id, wc.from_pin_id,
               wc.to_instance_id, wc.to_pin_id
        FROM wire_segments ws LEFT JOIN wire_connections wc ON wc.id = ws.connection_id
        WHERE ws.sheet_id = ? ORDER BY ws.id
        """, (sheet_id,)):
        pts = [Point(p["x"], p["y"]) if isinstance(p, dict) else Point(p[0], p[1])
               for p in json.loads(r["points_json"] or "[]")]
        if len(pts) < 2:
            continue
        out.append(wr.WireEnds(r["id"], pts, (
            key_at(pts[0], r["from_instance_id"], r["from_pin_id"]),
            key_at(pts[-1], r["to_instance_id"], r["to_pin_id"]))))
    return out


def sheet_overlaps(sheet_id: int) -> list[tuple[int, int]]:
    return wr.overlaps(sheet_wire_ends(sheet_id))


def overlap_drc(sheet_id: int) -> list[DrcViolation]:
    """WIRE_OVERLAP (on top of each other against the rule), WIRE_DUPLICATE (same two pins)."""
    from app.database.wires import ensure_wire_numbers
    wires = sheet_wire_ends(sheet_id)
    if not wires:
        return []
    numbers = ensure_wire_numbers()
    conn_of = {r["id"]: r["connection_id"] for r in db.fetchall(
        "SELECT id, connection_id FROM wire_segments WHERE sheet_id = ?", (sheet_id,))}

    from app.database.wires import harness_by_number, qualified_label
    harness = harness_by_number()

    def name(seg_id: int) -> str:     # with its harness when another harness uses the same ID
        return qualified_label(numbers.get(conn_of.get(seg_id) or 0), harness) or "a wire"

    def where(seg_id: int) -> tuple[float | None, float | None]:
        w = next((w for w in wires if w.wire_id == seg_id), None)
        if w is None:
            return None, None
        mid = w.points[len(w.points) // 2]
        return mid.x, mid.y

    out: list[DrcViolation] = []
    overlapping = wr.overlaps(wires)
    for a, b in overlapping:
        x, y = where(a)
        out.append(DrcViolation(
            rule="WIRE_OVERLAP", severity="warning", sheet_id=sheet_id, x=x, y=y,
            message=f"{name(a)} and {name(b)} lie on top of each other, but do not share one end "
                    "and split towards different pins: move one of them (select it, drag its leg)."))
    on_top = {frozenset(p) for p in overlapping}
    for a, b in wr.duplicates(wires):
        if frozenset((a, b)) in on_top:
            continue
        x, y = where(a)
        out.append(DrcViolation(
            rule="WIRE_DUPLICATE", severity="warning", sheet_id=sheet_id, x=x, y=y,
            message=f"{name(a)} and {name(b)} both run between the same two pins."))
    return out
