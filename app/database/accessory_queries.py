# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness accessories on harness sheets (Phase 7a).

Storage, geometry along segments, applied lengths, BOM quantities and the
accessory design rule checks. See app/models/accessory.py for the types.

Positions are measured along *typed* segment lengths: an accessory is
placed by clicking, and where a segment has a length the clicked point
becomes a distance in mm (typed afterwards for exact values). On a segment
with no length yet the clicked fraction is kept, and the distance follows
once the length is typed. Spans follow top-level segments: a splice does
not cut them (S1a + S1b are S1), while breakout points may be crossed.
"""

from __future__ import annotations

import json
import math

from app.database.connection import db
from app.models.accessory import (
    ACC_CONDUIT, ACC_TAPE, KIND_POINT, KIND_SPAN, KIND_SPLITTER,
    AccessoryPlacement, kind_of, number, port_diameters,
)
from app.models.harness import NODE_BREAKOUT
from app.models.net import DrcViolation

# Estimated outer diameter of a round bundle of round wires: K·√(Σ d²).
# 1.25 lies in the usual 1.15–1.3 range and errs towards a larger bundle.
BUNDLE_FACTOR = 1.25
PORT_TOLERANCE_MM = 0.5     # splitter port inner diameter vs conduit outer diameter
NODE_SNAP_FRAC = 0.03       # a click this close to a segment end is at the node


class AccessoryError(ValueError):
    """An accessory placement that is refused (shown to the user as is)."""


# ═══════════════════════════════════════════════════════════════════
# STORAGE
# ═══════════════════════════════════════════════════════════════════

_SELECT = """
    SELECT ap.*, c.sub_type, c.name AS comp_name, c.part_number, c.attributes_json
    FROM accessory_placements ap JOIN components c ON c.id = ap.component_id
"""


def _row(r) -> AccessoryPlacement:
    return AccessoryPlacement(
        id=r["id"], sheet_id=r["sheet_id"], harness_id=r["harness_id"],
        component_id=r["component_id"], kind=r["kind"],
        path=json.loads(r["path_json"] or "[]"), start_node_id=r["start_node_id"],
        start_offset_mm=r["start_offset_mm"], start_frac=r["start_frac"] or 0.0,
        end_offset_mm=r["end_offset_mm"], end_frac=r["end_frac"] or 0.0,
        segment_id=r["segment_id"], node_id=r["node_id"],
        offset_mm=r["offset_mm"], offset_frac=r["offset_frac"] or 0.0,
        layers=r["layers"] or 1, text=r["text"] or "",
        sub_type=r["sub_type"] or "", component_name=r["comp_name"] or "",
        part_number=r["part_number"] or "",
        attributes=json.loads(r["attributes_json"] or "{}"),
    )


def get_placements(sheet_id: int) -> list[AccessoryPlacement]:
    return [_row(r) for r in db.fetchall(_SELECT + " WHERE ap.sheet_id = ? ORDER BY ap.id", (sheet_id,))]


def get_placements_for_harness(harness_id: int) -> list[AccessoryPlacement]:
    """A harness's accessories, sorted by kind of accessory, then part and placement order."""
    rows = [_row(r) for r in db.fetchall(_SELECT + " WHERE ap.harness_id = ?", (harness_id,))]
    order = {sub: i for i, sub in enumerate(
        ("conduit", "sleeve", "tape", "clamp", "grommet", "label",
         "splitter_y", "splitter_t", "splitter_3axis"))}
    return sorted(rows, key=lambda p: (order.get(p.sub_type, 99), p.component_name, p.id))


def tree_text(p: AccessoryPlacement) -> str:
    """Device Tree row: 'Conduit Ø13   CONDUIT-NW13-PA6   S1 → BP1 → S2   870 mm'."""
    label = p.short_label + (f" ×{p.layers}" if p.sub_type == ACC_TAPE and p.layers > 1 else "")
    parts = [label, p.component_name]
    if p.text:
        parts.append(f"“{p.text}”")
    parts.append(path_text(p))
    if p.kind == KIND_SPAN:
        length = applied_length(p)
        qty, _unit = quantity(p)
        if length is None:
            parts.append("length ?")
        elif p.sub_type == ACC_TAPE:
            parts.append(f"{length:g} mm (tape {qty:g} mm)")
        else:
            parts.append(f"{length:g} mm")
    return "   ".join(parts)


def get_placement(placement_id: int) -> AccessoryPlacement | None:
    row = db.fetchone(_SELECT + " WHERE ap.id = ?", (placement_id,))
    return _row(row) if row else None


def placeable_accessories() -> list[dict]:
    """Accessory parts in the library: [{id, name, part_number, sub_type, kind}]."""
    return [{"id": r["id"], "name": r["name"], "part_number": r["part_number"] or "",
             "sub_type": r["sub_type"], "kind": kind_of(r["sub_type"])}
            for r in db.fetchall("SELECT id, name, part_number, sub_type FROM components "
                                 "WHERE component_type = 'accessory' ORDER BY sub_type, name")]


def _component(component_id: int):
    row = db.fetchone("SELECT component_type, sub_type, name, attributes_json FROM components "
                      "WHERE id = ?", (component_id,))
    if row is None or row["component_type"] != "accessory":
        raise AccessoryError("That component is not a harness accessory.")
    return row


def _sheet_harness(sheet_id: int) -> int:
    from app.database.harness_queries import sheet_harness_id
    hid = sheet_harness_id(sheet_id)
    if hid is None:
        raise AccessoryError("This harness sheet is not bound to a harness yet (Sheet → Assign Harness…).")
    return hid


def _mm(frac: float, length: float | None) -> float | None:
    return round(frac * length, 1) if length is not None else None


def create_span(sheet_id: int, component_id: int, path: list[int], start_node_id: int,
                start_frac: float, end_frac: float, layers: int = 1) -> AccessoryPlacement:
    comp = _component(component_id)
    if kind_of(comp["sub_type"]) != KIND_SPAN:
        raise AccessoryError(f"{comp['name']} is placed at one point, not along a stretch.")
    hid = _sheet_harness(sheet_id)
    if not path_nodes(path, start_node_id):
        raise AccessoryError("The accessory must follow connected segments.")
    first, last = _seg_len(path[0]), _seg_len(path[-1])
    pid = db.lastrowid(
        "INSERT INTO accessory_placements (sheet_id, harness_id, component_id, kind, path_json, "
        "start_node_id, start_offset_mm, start_frac, end_offset_mm, end_frac, layers) "
        "VALUES (?, ?, ?, 'span', ?, ?, ?, ?, ?, ?, ?)",
        (sheet_id, hid, component_id, json.dumps(path), start_node_id,
         _mm(start_frac, first), start_frac, _mm(end_frac, last), end_frac, max(1, layers)))
    p = get_placement(pid)
    assert p is not None
    if (length := applied_length(p)) is not None and length <= 0:
        delete_placement(pid)
        raise AccessoryError("The start and end are the same point.")
    return p


def create_point(sheet_id: int, component_id: int, segment_id: int, node_id: int,
                 frac: float, text: str = "") -> AccessoryPlacement:
    comp = _component(component_id)
    if kind_of(comp["sub_type"]) != KIND_POINT:
        raise AccessoryError(f"{comp['name']} is not a point accessory.")
    hid = _sheet_harness(sheet_id)
    pid = db.lastrowid(
        "INSERT INTO accessory_placements (sheet_id, harness_id, component_id, kind, segment_id, "
        "node_id, offset_mm, offset_frac, text) VALUES (?, ?, ?, 'point', ?, ?, ?, ?, ?)",
        (sheet_id, hid, component_id, segment_id, node_id,
         _mm(frac, _seg_len(segment_id)), frac, text))
    return get_placement(pid)  # type: ignore[return-value]


def create_splitter(sheet_id: int, component_id: int, node_id: int) -> AccessoryPlacement:
    from app.database import harness_queries as hq
    comp = _component(component_id)
    if kind_of(comp["sub_type"]) != KIND_SPLITTER:
        raise AccessoryError(f"{comp['name']} is not a splitter.")
    hid = _sheet_harness(sheet_id)
    node = hq.get_node(node_id)
    if node is None or node.node_type != NODE_BREAKOUT:
        raise AccessoryError("A TPU splitter goes on a breakout point.")
    branches = len(hq.segments_at(node_id))
    if branches != 3:
        raise AccessoryError(f"{node.label} has {branches} branches; a splitter joins exactly 3.")
    if db.fetchone("SELECT 1 FROM accessory_placements WHERE kind = 'splitter' AND node_id = ?",
                   (node_id,)):
        raise AccessoryError(f"{node.label} already has a splitter.")
    pid = db.lastrowid(
        "INSERT INTO accessory_placements (sheet_id, harness_id, component_id, kind, node_id) "
        "VALUES (?, ?, ?, 'splitter', ?)", (sheet_id, hid, component_id, node_id))
    return get_placement(pid)  # type: ignore[return-value]


def update_span(placement_id: int, start_mm: float | None, end_mm: float | None,
                layers: int | None = None) -> None:
    """Typed distances (from the start node / from the end node); None keeps the clicked point."""
    p = get_placement(placement_id)
    if p is None or p.kind != KIND_SPAN:
        return
    first, last = _seg_len(p.path[0]), _seg_len(p.path[-1])
    for value, length, what in ((start_mm, first, "start"), (end_mm, last, "end")):
        if value is None:
            continue
        if value < 0:
            raise AccessoryError(f"The {what} distance cannot be negative.")
        if length is not None and value > length:
            raise AccessoryError(f"The {what} distance is longer than its segment ({length:g} mm).")
    new_start_frac = start_mm / first if start_mm is not None and first else p.start_frac
    new_end_frac = end_mm / last if end_mm is not None and last else p.end_frac
    trial = AccessoryPlacement(**{**p.__dict__, "start_offset_mm": start_mm if start_mm is not None
                                  else p.start_offset_mm, "end_offset_mm": end_mm if end_mm is not None
                                  else p.end_offset_mm, "start_frac": new_start_frac,
                                  "end_frac": new_end_frac})
    length = applied_length(trial)
    if length is not None and length <= 0:
        raise AccessoryError("The start would be at or past the end.")
    db.execute("UPDATE accessory_placements SET start_offset_mm = ?, start_frac = ?, "
               "end_offset_mm = ?, end_frac = ?, layers = ? WHERE id = ?",
               (trial.start_offset_mm, new_start_frac, trial.end_offset_mm, new_end_frac,
                max(1, layers if layers is not None else p.layers), placement_id))
    db.commit()


def update_point(placement_id: int, offset_mm: float | None, text: str | None = None,
                 from_node_id: int | None = None) -> None:
    p = get_placement(placement_id)
    if p is None or p.kind != KIND_POINT or p.segment_id is None:
        return
    length = _seg_len(p.segment_id)
    node_id = from_node_id or p.node_id
    if offset_mm is not None:
        if offset_mm < 0 or (length is not None and offset_mm > length):
            raise AccessoryError(f"The distance must be within the segment (0 – {length:g} mm)."
                                 if length is not None else "The distance cannot be negative.")
    if offset_mm is not None and length:
        frac = offset_mm / length
    elif node_id != p.node_id:          # measured from the other end: the same point
        frac = 1 - p.offset_frac
    else:
        frac = p.offset_frac
    db.execute("UPDATE accessory_placements SET node_id = ?, offset_mm = ?, offset_frac = ?, text = ? "
               "WHERE id = ?", (node_id, offset_mm if offset_mm is not None else p.offset_mm, frac,
                                text if text is not None else p.text, placement_id))
    db.commit()


def delete_placement(placement_id: int) -> None:
    db.execute("DELETE FROM accessory_placements WHERE id = ?", (placement_id,))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# GEOMETRY ALONG SEGMENTS
# ═══════════════════════════════════════════════════════════════════

def _seg(segment_id: int):
    return db.fetchone("SELECT * FROM harness_segments WHERE id = ?", (segment_id,))


def _seg_len(segment_id: int) -> float | None:
    row = _seg(segment_id)
    return row["length_mm"] if row is not None else None


def path_nodes(path: list[int], start_node_id: int | None) -> list[int] | None:
    """Node ids along a span (start node, …, end node), or None if the path is broken."""
    if not path or start_node_id is None:
        return None
    nodes = [start_node_id]
    for sid in path:
        row = _seg(sid)
        if row is None or row["parent_id"] is not None:
            return None
        here = nodes[-1]
        if row["from_node_id"] == here:
            nodes.append(row["to_node_id"])
        elif row["to_node_id"] == here:
            nodes.append(row["from_node_id"])
        else:
            return None
    return nodes


def start_mm(p: AccessoryPlacement) -> float | None:
    if p.start_offset_mm is not None:
        return p.start_offset_mm
    length = _seg_len(p.path[0]) if p.path else None
    return p.start_frac * length if length is not None else None


def end_mm(p: AccessoryPlacement) -> float | None:
    if p.end_offset_mm is not None:
        return p.end_offset_mm
    length = _seg_len(p.path[-1]) if p.path else None
    return p.end_frac * length if length is not None else None


def start_fraction(p: AccessoryPlacement) -> float:
    length = _seg_len(p.path[0]) if p.path else None
    if p.start_offset_mm is not None and length:
        return min(max(p.start_offset_mm / length, 0.0), 1.0)
    return p.start_frac


def end_fraction(p: AccessoryPlacement) -> float:
    length = _seg_len(p.path[-1]) if p.path else None
    if p.end_offset_mm is not None and length:
        return min(max(p.end_offset_mm / length, 0.0), 1.0)
    return p.end_frac


def point_fraction(p: AccessoryPlacement) -> float:
    """Fraction from p.node_id along p.segment_id."""
    length = _seg_len(p.segment_id) if p.segment_id else None
    if p.offset_mm is not None and length:
        return min(max(p.offset_mm / length, 0.0), 1.0)
    return p.offset_frac


def point_mm(p: AccessoryPlacement) -> float | None:
    if p.offset_mm is not None:
        return p.offset_mm
    length = _seg_len(p.segment_id) if p.segment_id else None
    return p.offset_frac * length if length is not None else None


def applied_length(p: AccessoryPlacement) -> float | None:
    """A span's length along the harness, in mm (None while a segment on it has no length)."""
    if p.kind != KIND_SPAN or path_nodes(p.path, p.start_node_id) is None:
        return None
    lengths = [_seg_len(s) for s in p.path]
    a, b = start_mm(p), end_mm(p)
    if any(v is None for v in lengths) or a is None or b is None:
        return None
    return round(sum(lengths) - a - b, 1)  # type: ignore[arg-type]


def quantity(p: AccessoryPlacement) -> tuple[float | None, str]:
    """
    BOM quantity of one placement: (value, unit). Spans in mm of material
    (tape: applied length × (1 + overlap/100) × layers), the rest 1 piece.
    """
    if p.kind != KIND_SPAN:
        return 1.0, "pc"
    length = applied_length(p)
    if length is None:
        return None, "mm"
    if p.sub_type == ACC_TAPE:
        overlap = number(p.attributes, "overlap_pct") or 0.0
        return round(length * (1 + overlap / 100) * max(1, p.layers), 1), "mm"
    return length, "mm"


def path_text(p: AccessoryPlacement) -> str:
    """'S1 → BP1 → S2' for a span, 'S3 (120 mm from X1)' for a point."""
    from app.database import harness_queries as hq
    if p.kind == KIND_SPAN:
        nodes = path_nodes(p.path, p.start_node_id)
        if nodes is None:
            return "broken path"
        parts: list[str] = []
        for i, sid in enumerate(p.path):
            seg = hq.get_segment(sid)
            parts.append(seg.label if seg else "?")
            if i < len(p.path) - 1:
                node = hq.get_node(nodes[i + 1])
                parts.append(node.display_name if node else "?")
        return " → ".join(parts)
    if p.kind == KIND_POINT and p.segment_id is not None:
        seg, node = hq.get_segment(p.segment_id), hq.get_node(p.node_id or 0)
        d = point_mm(p)
        where = f"{d:g} mm from {node.display_name}" if d is not None and node else (
            f"{p.offset_frac * 100:.0f} % from {node.display_name}" if node else "")
        return f"{seg.label if seg else '?'} ({where})"
    node = hq.get_node(p.node_id or 0)
    return node.display_name if node else "?"


# ═══════════════════════════════════════════════════════════════════
# CLICKS → PLACEMENTS
# ═══════════════════════════════════════════════════════════════════

def _top_graph(sheet_id: int) -> dict[int, list[tuple[int, int]]]:
    """node id → [(neighbour node, top-level segment id)]."""
    adj: dict[int, list[tuple[int, int]]] = {}
    for r in db.fetchall("SELECT id, from_node_id, to_node_id FROM harness_segments "
                         "WHERE sheet_id = ? AND parent_id IS NULL", (sheet_id,)):
        adj.setdefault(r["from_node_id"], []).append((r["to_node_id"], r["id"]))
        adj.setdefault(r["to_node_id"], []).append((r["from_node_id"], r["id"]))
    return adj


def _hops(adj, start: int, goal: int, banned: set[int]) -> list[int] | None:
    """Fewest top-level segments from start to goal, not using `banned` ones."""
    from collections import deque
    prev: dict[int, tuple[int, int] | None] = {start: None}
    todo = deque([start])
    while todo:
        n = todo.popleft()
        if n == goal:
            out = []
            while prev[n] is not None:
                p, s = prev[n]   # type: ignore[misc]
                out.append(s)
                n = p
            return list(reversed(out))
        for nxt, sid in adj.get(n, []):
            if nxt not in prev and sid not in banned:
                prev[nxt] = (n, sid)
                todo.append(nxt)
    return None


def span_between(sheet_id: int, seg_a: int, t_a: float, seg_b: int, t_b: float
                 ) -> tuple[list[int], int, float, float]:
    """
    The span from a click on top-level segment seg_a (fraction t_a from its
    from-node) to a click on seg_b: (path, start node, start fraction from
    the start node, end fraction from the end node). Clicks next to a node
    count as at that node.
    """
    def snap(t: float) -> float:
        return 0.0 if t < NODE_SNAP_FRAC else 1.0 if t > 1 - NODE_SNAP_FRAC else t
    t_a, t_b = snap(t_a), snap(t_b)
    a, b = _seg(seg_a), _seg(seg_b)
    if a is None or b is None:
        raise AccessoryError("Click on segments of this harness sheet.")
    if seg_a == seg_b:
        if t_a <= t_b:
            return [seg_a], a["from_node_id"], t_a, 1 - t_b
        return [seg_a], a["to_node_id"], 1 - t_a, t_b
    adj = _top_graph(sheet_id)
    best: tuple[int, list[int], int, int] | None = None
    for near_a in (a["from_node_id"], a["to_node_id"]):
        for near_b in (b["from_node_id"], b["to_node_id"]):
            mid = _hops(adj, near_a, near_b, {seg_a, seg_b})
            if mid is not None and (best is None or len(mid) < best[0]):
                best = (len(mid), mid, near_a, near_b)
    if best is None:
        raise AccessoryError("The two points are not joined by segments.")
    _n, mid, near_a, near_b = best
    start_node = a["to_node_id"] if near_a == a["from_node_id"] else a["from_node_id"]
    end_node = b["to_node_id"] if near_b == b["from_node_id"] else b["from_node_id"]
    start_frac = t_a if start_node == a["from_node_id"] else 1 - t_a
    end_frac = t_b if end_node == b["from_node_id"] else 1 - t_b
    return [seg_a] + mid + [seg_b], start_node, start_frac, end_frac


def nearer_node(segment_id: int, t: float) -> tuple[int, float]:
    """For a point at fraction t from a segment's from-node: (nearer node, fraction from it)."""
    s = _seg(segment_id)
    if s is None:
        raise AccessoryError("That segment no longer exists.")
    return (s["from_node_id"], t) if t <= 0.5 else (s["to_node_id"], 1 - t)


# ═══════════════════════════════════════════════════════════════════
# CHECKS
# ═══════════════════════════════════════════════════════════════════

def _wires_on_top_segment(segment_id: int, through: dict[int, list[int]]) -> set[int]:
    from app.database import harness_queries as hq
    out: set[int] = set()
    for leaf in hq.leaves_of(segment_id):
        out.update(through.get(leaf.id, []))
    return out


def bundle_diameter(connection_ids: set[int]) -> tuple[float | None, list[str]]:
    """
    Estimated bundle outer diameter from the wires' outer diameters, and the
    wires whose type gives none ('W003 (no wire type)', 'W004 (WIRE-1.0mm²-RD)').
    A cable's conductors count as the cable, with its outer diameter (§107).
    """
    from app.database import cable_queries as cabq
    from app.database.wires import ensure_wire_numbers, wire_label
    numbers = ensure_wire_numbers()
    conductors = cabq.conductor_map()
    cables: dict[int, cabq.CableData] = {}
    squares, missing = 0.0, []
    for cid in sorted(connection_ids):
        if cid in conductors:                 # a cable counts once, with its own outer diameter
            cable_id = conductors[cid][0]
            if cable_id in cables:
                continue
            cable = cabq.get_cable(cable_id)
            if cable is None:
                continue
            cables[cable_id] = cable
            if cable.outer_diameter_mm > 0:
                squares += cable.outer_diameter_mm ** 2
            else:
                missing.append(f"{cable.label} ({cable.type_name}: no outer diameter)")
            continue
        row = db.fetchone("SELECT c.name, c.attributes_json FROM wire_connections wc "
                          "LEFT JOIN components c ON c.id = wc.wire_type_id WHERE wc.id = ?", (cid,))
        attrs = json.loads(row["attributes_json"] or "{}") if row and row["attributes_json"] else {}
        d = number(attrs, "outer_diameter_mm")
        if d is None:
            missing.append(f"{wire_label(numbers.get(cid)) or 'wire'} "
                           f"({row['name'] if row and row['name'] else 'no wire type'})")
        else:
            squares += d * d
    if not connection_ids:
        return 0.0, []
    return (round(BUNDLE_FACTOR * math.sqrt(squares), 2) if not missing else None), missing


def accessory_drc(sheet_id: int, routes: dict) -> list[DrcViolation]:
    """Warnings for the accessories on a harness sheet (spec §6, design log §90)."""
    from app.database import harness_queries as hq
    out: list[DrcViolation] = []

    def warn(rule: str, msg: str) -> None:
        out.append(DrcViolation(rule=rule, severity="warning", message=msg, sheet_id=sheet_id))

    through = hq.segment_wires(routes)
    placements = get_placements(sheet_id)
    for p in placements:
        name = f"{p.short_label} ({p.component_name})"
        if p.kind == KIND_SPAN:
            if path_nodes(p.path, p.start_node_id) is None:
                warn("ACC_PATH", f"{name} no longer follows connected segments "
                                 "(the harness was changed under it): delete and place it again.")
                continue
            if applied_length(p) is None:
                unset = [s.label for sid in p.path if (s := hq.get_segment(sid)) and s.length_mm is None]
                warn("ACC_LENGTH", f"{name} on {path_text(p)}: length unknown — "
                                   f"{', '.join(unset) or 'a segment'} has no length.")
            if p.sub_type == ACC_CONDUIT:
                inner = number(p.attributes, "inner_diameter_mm")
                for sid in p.path:
                    seg = hq.get_segment(sid)
                    d, missing = bundle_diameter(_wires_on_top_segment(sid, through))
                    label = seg.label if seg else "?"
                    if missing:
                        warn("ACC_WIRE_OD", f"{name} on {label}: the bundle size cannot be checked — "
                                            f"no outer diameter for {', '.join(missing)}.")
                    elif inner and d is not None and d > inner:
                        warn("ACC_CONDUIT_SIZE", f"{name} on {label}: the bundle (about {d:g} mm) is "
                                                 f"larger than its inner diameter ({inner:g} mm).")
        elif p.kind == KIND_POINT and p.segment_id is not None:
            length = _seg_len(p.segment_id)
            if p.offset_mm is not None and length is not None and p.offset_mm > length:
                warn("ACC_POSITION", f"{name}: {p.offset_mm:g} mm is beyond the end of its segment "
                                     f"({length:g} mm).")
        elif p.kind == KIND_SPLITTER and p.node_id is not None:
            out.extend(_splitter_check(p, placements, sheet_id))
    return out


def _splitter_check(splitter: AccessoryPlacement, placements: list[AccessoryPlacement],
                    sheet_id: int) -> list[DrcViolation]:
    """Each conduit ending at the splitter's breakout must fit a port (ID ≈ conduit OD)."""
    from app.database import harness_queries as hq
    node = hq.get_node(splitter.node_id or 0)
    ports = sorted(port_diameters(splitter.attributes))
    reach = max((number(splitter.attributes, k) or 0 for k in
                 ("port_a_insert_mm", "port_b_insert_mm", "port_c_insert_mm")), default=0) or 20.0
    ending: list[tuple[str, float | None]] = []
    for p in placements:
        if p.kind != KIND_SPAN or p.sub_type != ACC_CONDUIT:
            continue
        nodes = path_nodes(p.path, p.start_node_id)
        if nodes is None:
            continue
        od = number(p.attributes, "outer_diameter_mm")
        for end_node, dist in ((nodes[0], start_mm(p)), (nodes[-1], end_mm(p))):
            if end_node == splitter.node_id and (dist if dist is not None else 0.0) <= reach:
                ending.append((p.short_label, od))
    out: list[DrcViolation] = []
    free = list(ports)
    for label, od in ending:
        match = next((d for d in free if od is not None and abs(d - od) <= PORT_TOLERANCE_MM), None)
        if match is None:
            out.append(DrcViolation(
                rule="ACC_SPLITTER_PORT", severity="warning", sheet_id=sheet_id,
                message=(f"Splitter {splitter.component_name} at {node.display_name if node else '?'}: "
                         f"{label} (outer diameter {od:g} mm) fits none of its free ports "
                         f"({', '.join(f'{d:g}' for d in free) or 'none'} mm)." if od is not None else
                         f"Splitter {splitter.component_name}: {label} has no outer diameter.")))
        else:
            free.remove(match)
    return out
