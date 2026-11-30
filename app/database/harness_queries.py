# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness sheet topology (Phase 6).

Nodes (connectors, breakout points) and segments on a harness sheet, segment
lengths, and the automatic routing of each wire of the harness along the
segments between its two connectors. A wire's length is the sum of the
lengths of the segments it runs through; breakout points add nothing.

Harness sheets never create electrical connections: they only lay out the
connectors that the logical sheets already wired together.
"""

from __future__ import annotations

import heapq
import math

from app.database.connection import db
from app.models.harness import (
    NODE_BREAKOUT, NODE_CONNECTOR, NODE_DEVICE, NODE_SPLICE, REFERENCE_TYPES,
    LENGTH_DEFAULT, LENGTH_MANUAL, LENGTH_SEGMENTS,
    ROUTE_BLOCKED, ROUTE_INCOMPLETE, ROUTE_JUMPER, ROUTE_NO_SHEET, ROUTE_OK, ROUTE_UNROUTED,
    HarnessNodeData, HarnessSegmentData, WireRoute,
)
from app.models.net import DrcViolation, WireConnectionData
from app.utils.constants import DEFAULT_JUMPER_LENGTH_MM

# On a 1:1 sheet a segment counts as drawn to scale when its drawn length is
# within this of its typed length.
SCALE_TOLERANCE_MM = 1.0


ASSEMBLY_TOLERANCE_MM = 5.0   # a cable assembly's route may differ this much from its length (§141)


class HarnessError(ValueError):
    """A harness sheet edit that breaks a rule (shown to the user as is)."""


# ═══════════════════════════════════════════════════════════════════
# SHEETS
# ═══════════════════════════════════════════════════════════════════

def _other_harness(desig: str, what: str, theirs: str, sheet_id: int, hid: int) -> str:
    """Refusal for an item of another harness: say which harness this sheet shows, and the way out."""
    ours = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (hid,))
    sheet = db.fetchone("SELECT name FROM sheets WHERE id = ?", (sheet_id,))
    theirs_sheet = db.fetchone("SELECT name FROM sheets WHERE sheet_type = 'harness' AND harness_id = "
                               "(SELECT id FROM harnesses WHERE name = ?)", (theirs,))
    where = (f"put it on its harness sheet '{theirs_sheet['name']}'" if theirs_sheet else
             f"make a harness sheet for {theirs} (New Sheet → Harness)"
             + (", or, while this sheet is empty, Sheet → Assign Harness…" if sheet_is_empty(sheet_id) else ""))
    return (f"{desig} belongs to {theirs}, but this sheet ('{sheet['name'] if sheet else '?'}') shows "
            f"{ours['name'] if ours else '?'}. A {what} can only be in one harness: {where}.")


def sheet_harness_id(sheet_id: int) -> int | None:
    row = db.fetchone("SELECT harness_id FROM sheets WHERE id = ?", (sheet_id,))
    return row["harness_id"] if row else None


def harness_sheet_id(harness_id: int) -> int | None:
    row = db.fetchone(
        "SELECT id FROM sheets WHERE harness_id = ? AND sheet_type = 'harness'", (harness_id,)
    )
    return row["id"] if row else None


def harnesses_without_sheet() -> list[tuple[int, str]]:
    """(id, name) of harnesses that have no harness sheet yet."""
    return [
        (r["id"], r["name"])
        for r in db.fetchall(
            """
            SELECT h.id, h.name FROM harnesses h
            WHERE NOT EXISTS (SELECT 1 FROM sheets s WHERE s.harness_id = h.id)
            ORDER BY h.order_index, h.name
            """
        )
    ]


def sheet_is_empty(sheet_id: int) -> bool:
    """Nothing drawn on the harness sheet yet: no nodes, segments, accessories or wiring tables."""
    return not any(db.fetchone(f"SELECT 1 FROM {table} WHERE sheet_id = ? LIMIT 1", (sheet_id,))
                   for table in ("harness_nodes", "harness_segments", "accessory_placements", "wiring_tables"))


def set_sheet_harness(sheet_id: int, harness_id: int) -> None:
    """
    Bind a harness sheet to a harness: one that has none yet (e.g. made
    before Phase 6), or another one while nothing is drawn on it yet.
    """
    if sheet_harness_id(sheet_id) is not None and not sheet_is_empty(sheet_id):
        raise HarnessError("This sheet already shows a harness, and something is drawn on it.")
    other = harness_sheet_id(harness_id)
    if other is not None:
        raise HarnessError("That harness already has a harness sheet.")
    db.execute("UPDATE sheets SET harness_id = ? WHERE id = ?", (harness_id, sheet_id))
    db.commit()


def set_scale_check(sheet_id: int, on: bool) -> None:
    db.execute("UPDATE sheets SET scale_check = ? WHERE id = ?", (1 if on else 0, sheet_id))
    db.commit()


def set_show_jumper_loops(sheet_id: int, on: bool) -> None:
    db.execute("UPDATE sheets SET show_jumper_loops = ? WHERE id = ?", (1 if on else 0, sheet_id))
    db.commit()


def orient_by_hand(sheet_id: int) -> bool:
    """A harness sheet whose items are turned by hand (§177), not facing their segments."""
    r = db.fetchone("SELECT orient_by_hand FROM sheets WHERE id = ?", (sheet_id,))
    return bool(r["orient_by_hand"]) if r else False


def set_orient_by_hand(sheet_id: int, on: bool) -> None:
    db.execute("UPDATE sheets SET orient_by_hand = ? WHERE id = ?", (1 if on else 0, sheet_id))
    db.commit()


def set_hand_angle(node_id: int, angle: float | None) -> None:
    """A node's angle turned by hand (§177), degrees with y down; None = never turned."""
    db.execute("UPDATE harness_nodes SET hand_angle = ? WHERE id = ?",
               (None if angle is None else round(angle % 360.0, 3), node_id))
    db.commit()


def set_show_table_leaders(sheet_id: int, on: bool) -> None:
    db.execute("UPDATE sheets SET show_table_leaders = ? WHERE id = ?", (1 if on else 0, sheet_id))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# NODES
# ═══════════════════════════════════════════════════════════════════

def _row_to_node(r) -> HarnessNodeData:
    return HarnessNodeData(
        id=r["id"], harness_id=r["harness_id"], sheet_id=r["sheet_id"],
        node_type=r["node_type"], instance_id=r["instance_id"], label=r["label"] or "",
        x=r["x_mm"], y=r["y_mm"],
        designation=r["designation"] or "", component_name=r["comp_name"] or "",
        position=r["position"], hv=(r["comp_sub"] == "hv_connector"),
        component_id=r["comp_id"], view_flip=bool(r["view_flip"]),
        hand_angle=r["hand_angle"] if "hand_angle" in r.keys() else None,
    )


_NODE_SELECT = """
    SELECT hn.*, ci.designation, c.name AS comp_name, c.sub_type AS comp_sub, c.id AS comp_id
    FROM harness_nodes hn
    LEFT JOIN component_instances ci ON ci.id = hn.instance_id
    LEFT JOIN components c ON c.id = ci.component_id
"""


def get_nodes(sheet_id: int) -> list[HarnessNodeData]:
    return [_row_to_node(r) for r in db.fetchall(
        _NODE_SELECT + " WHERE hn.sheet_id = ? ORDER BY hn.id", (sheet_id,))]


def get_node(node_id: int) -> HarnessNodeData | None:
    row = db.fetchone(_NODE_SELECT + " WHERE hn.id = ?", (node_id,))
    return _row_to_node(row) if row else None


def _next_label(table: str, prefix: str, harness_id: int, extra: str = "") -> str:
    used = {r["label"] for r in db.fetchall(
        f"SELECT label FROM {table} WHERE harness_id = ? {extra}", (harness_id,))}
    n = 1
    while f"{prefix}{n}" in used:
        n += 1
    return f"{prefix}{n}"


def _require_harness(sheet_id: int) -> int:
    hid = sheet_harness_id(sheet_id)
    if hid is None:
        raise HarnessError("This harness sheet is not bound to a harness yet (Sheet → Assign Harness…).")
    return hid


def add_breakout(sheet_id: int, x: float, y: float) -> HarnessNodeData:
    hid = _require_harness(sheet_id)
    label = _next_label("harness_nodes", "BP", hid, f"AND node_type = '{NODE_BREAKOUT}'")
    nid = db.lastrowid(
        "INSERT INTO harness_nodes (harness_id, sheet_id, node_type, label, x_mm, y_mm) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (hid, sheet_id, NODE_BREAKOUT, label, x, y),
    )
    return get_node(nid)  # type: ignore[return-value]


def placeable_connectors(sheet_id: int) -> list[dict]:
    """
    Connector instances that can go on this harness sheet: those of its
    harness, or in no harness and no vehicle section yet, that are not on it.
    [{instance_id, designation, component_name, harness_id}]
    """
    hid = sheet_harness_id(sheet_id)
    if hid is None:
        return []
    rows = db.fetchall(
        """
        SELECT ci.id, ci.designation, c.name, ci.harness_id
        FROM component_instances ci JOIN components c ON c.id = ci.component_id
        WHERE (c.component_type IN ('connector', 'test_contact'))      -- test points and their sets (§176)
          AND (ci.harness_id = ? OR (ci.harness_id IS NULL AND ci.section_id IS NULL))
          AND NOT EXISTS (SELECT 1 FROM harness_nodes hn
                          WHERE hn.sheet_id = ? AND hn.instance_id = ci.id)
        ORDER BY ci.designation
        """,
        (hid, sheet_id),
    )
    return [{"instance_id": r["id"], "designation": r["designation"] or "?",
             "component_name": r["name"], "harness_id": r["harness_id"]} for r in rows]


def add_connector_node(sheet_id: int, instance_id: int, x: float, y: float) -> HarnessNodeData:
    """
    Put a connector on the harness sheet. A connector in no harness joins
    this sheet's harness; one in another harness is refused (one connector,
    one harness).
    """
    hid = _require_harness(sheet_id)
    row = db.fetchone(
        """
        SELECT ci.designation, ci.harness_id, ci.section_id, c.component_type,
               h.name AS harness_name
        FROM component_instances ci JOIN components c ON c.id = ci.component_id
        LEFT JOIN harnesses h ON h.id = ci.harness_id
        WHERE ci.id = ?
        """,
        (instance_id,),
    )
    if row is None:
        raise HarnessError("That item no longer exists.")
    desig = row["designation"] or "?"
    if row["component_type"] not in ("connector", "test_contact"):    # a test contact ends a wire too (§169)
        raise HarnessError(f"{desig} is not a connector. Harness sheets show connectors only.")
    if row["harness_id"] is not None and row["harness_id"] != hid:
        raise HarnessError(_other_harness(desig, "connector", row["harness_name"], sheet_id, hid))
    if row["section_id"] is not None:
        raise HarnessError(
            f"{desig} is filed under a vehicle section. Move it to this harness first.")
    if db.fetchone("SELECT 1 FROM harness_nodes WHERE sheet_id = ? AND instance_id = ?",
                   (sheet_id, instance_id)):
        raise HarnessError(f"{desig} is already on this harness sheet.")
    if row["harness_id"] is None:
        db.execute("UPDATE component_instances SET harness_id = ? WHERE id = ?", (hid, instance_id))
    nid = db.lastrowid(
        "INSERT INTO harness_nodes (harness_id, sheet_id, node_type, instance_id, x_mm, y_mm) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (hid, sheet_id, NODE_CONNECTOR, instance_id, x, y),
    )
    return get_node(nid)  # type: ignore[return-value]


def placeable_references(sheet_id: int) -> list[dict]:
    """
    Devices and busbars that wires of this harness end on, not yet on the
    sheet: they go on as reference endpoints so those wires can be routed.
    [{instance_id, designation, component_name}]
    """
    hid = sheet_harness_id(sheet_id)
    if hid is None:
        return []
    ends = {e for c in _harness_connections(hid)
            for e in (c.from_instance_id, c.to_instance_id) if e is not None}
    # A device whose attached cable mates with a connector of this harness (§141).
    from app.database import matings as mq
    mine = {r["id"] for r in db.fetchall("SELECT id FROM component_instances WHERE harness_id = ?", (hid,))}
    for r in db.fetchall("SELECT id, parent_instance_id FROM component_instances "
                         "WHERE part_role IN ('cable_end', 'fitted')"):
        if mq.counterpart(r["id"]) in mine:
            ends.add(r["parent_instance_id"])
    on_sheet = {n.instance_id for n in get_nodes(sheet_id)}
    out = []
    for r in db.fetchall(
        f"""
        SELECT ci.id, ci.designation, c.name FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        WHERE c.component_type IN ({",".join("?" * len(REFERENCE_TYPES))})
        ORDER BY ci.designation
        """,
        REFERENCE_TYPES,
    ):
        if r["id"] in ends and r["id"] not in on_sheet:
            out.append({"instance_id": r["id"], "designation": r["designation"] or "?",
                        "component_name": r["name"]})
    return out


def add_reference_node(sheet_id: int, instance_id: int, x: float, y: float) -> HarnessNodeData:
    """
    Put a device or busbar on the harness sheet as a reference endpoint. It
    stays in its vehicle section (it is infrastructure, already in the
    section BOM) and can appear on several harness sheets.
    """
    hid = _require_harness(sheet_id)
    row = db.fetchone(
        "SELECT ci.designation, c.component_type FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    if row is None:
        raise HarnessError("That item no longer exists.")
    desig = row["designation"] or "?"
    if row["component_type"] not in REFERENCE_TYPES:
        raise HarnessError(f"{desig} is not a device or busbar.")
    if db.fetchone("SELECT 1 FROM harness_nodes WHERE sheet_id = ? AND instance_id = ?",
                   (sheet_id, instance_id)):
        raise HarnessError(f"{desig} is already on this harness sheet.")
    nid = db.lastrowid(
        "INSERT INTO harness_nodes (harness_id, sheet_id, node_type, instance_id, x_mm, y_mm) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (hid, sheet_id, NODE_DEVICE, instance_id, x, y),
    )
    return get_node(nid)  # type: ignore[return-value]


def add_endpoint_node(sheet_id: int, instance_id: int, x: float, y: float) -> HarnessNodeData:
    """A connector, or a device / busbar reference, whichever the instance is."""
    row = db.fetchone(
        "SELECT c.component_type FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    if row is not None and row["component_type"] in REFERENCE_TYPES:
        return add_reference_node(sheet_id, instance_id, x, y)
    return add_connector_node(sheet_id, instance_id, x, y)


def move_node(node_id: int, x: float, y: float) -> None:
    db.execute("UPDATE harness_nodes SET x_mm = ?, y_mm = ? WHERE id = ?", (x, y, node_id))
    db.commit()


def delete_node(node_id: int) -> None:
    """
    Remove a node and its segments. A breakout point joining exactly two
    segments is dissolved instead: the two merge back into one segment
    (length summed when both are set), the reverse of splitting a segment.
    """
    node = get_node(node_id)
    if node is None:
        return
    if node.node_type == NODE_SPLICE:
        remove_splice(node_id)
        return
    segs = segments_at(node_id)
    if any(children(s.id) for s in segs):
        # Segments split by splices are not merged: they go, with their splices.
        for s in segs:
            _delete_chain(s.id)
        db.execute("DELETE FROM harness_nodes WHERE id = ?", (node_id,))
        db.commit()
        return
    if node.node_type == NODE_BREAKOUT and len(segs) == 2:
        a, b = segs
        ends = [s.to_node_id if s.from_node_id == node_id else s.from_node_id for s in (a, b)]
        if ends[0] != ends[1]:
            length = (a.length_mm + b.length_mm
                      if a.length_mm is not None and b.length_mm is not None else None)
            db.execute(
                "UPDATE harness_segments SET from_node_id = ?, to_node_id = ?, length_mm = ? "
                "WHERE id = ?",
                (ends[0], ends[1], length, a.id),
            )
            db.execute("DELETE FROM harness_segments WHERE id = ?", (b.id,))
    db.execute("DELETE FROM harness_nodes WHERE id = ?", (node_id,))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# SEGMENTS
# ═══════════════════════════════════════════════════════════════════

def _row_to_segment(r) -> HarnessSegmentData:
    return HarnessSegmentData(
        id=r["id"], harness_id=r["harness_id"], sheet_id=r["sheet_id"],
        from_node_id=r["from_node_id"], to_node_id=r["to_node_id"],
        label=r["label"] or "", length_mm=r["length_mm"], parent_id=r["parent_id"],
    )


def get_segments(sheet_id: int) -> list[HarnessSegmentData]:
    """Every segment, including ones split by splices (parents of sub-segments)."""
    return [_row_to_segment(r) for r in db.fetchall(
        "SELECT * FROM harness_segments WHERE sheet_id = ? ORDER BY id", (sheet_id,))]


def get_leaf_segments(sheet_id: int) -> list[HarnessSegmentData]:
    """
    The segments actually drawn and routed through: those not split by a
    splice (a split segment is represented by its sub-segments).
    """
    return [_row_to_segment(r) for r in db.fetchall(
        """
        SELECT * FROM harness_segments s WHERE s.sheet_id = ?
          AND NOT EXISTS (SELECT 1 FROM harness_segments c WHERE c.parent_id = s.id)
        ORDER BY s.id
        """, (sheet_id,))]


def get_segment(segment_id: int) -> HarnessSegmentData | None:
    row = db.fetchone("SELECT * FROM harness_segments WHERE id = ?", (segment_id,))
    return _row_to_segment(row) if row else None


def require_segment(segment_id: int) -> HarnessSegmentData:
    """A segment that must exist (refers to one just read or created)."""
    seg = get_segment(segment_id)
    if seg is None:
        raise HarnessError("That segment no longer exists.")
    return seg


def require_node(node_id: int) -> HarnessNodeData:
    """A node that must exist."""
    node = get_node(node_id)
    if node is None:
        raise HarnessError("That node no longer exists.")
    return node


def segments_at(node_id: int) -> list[HarnessSegmentData]:
    """Top-level segments ending at this node (not sub-segments)."""
    return [_row_to_segment(r) for r in db.fetchall(
        "SELECT * FROM harness_segments WHERE (from_node_id = ? OR to_node_id = ?) "
        "AND parent_id IS NULL ORDER BY id",
        (node_id, node_id))]


def add_segment(from_node_id: int, to_node_id: int) -> HarnessSegmentData:
    if from_node_id == to_node_id:
        raise HarnessError("A segment needs two different nodes.")
    a, b = get_node(from_node_id), get_node(to_node_id)
    if a is None or b is None or a.sheet_id != b.sheet_id:
        raise HarnessError("Both ends of a segment must be nodes on this sheet.")
    if NODE_SPLICE in (a.node_type, b.node_type):
        raise HarnessError("A splice sits on a segment and does not branch the harness. "
                           "Use a breakout point to branch.")
    if db.fetchone(
        """SELECT 1 FROM harness_segments WHERE parent_id IS NULL
           AND ((from_node_id = ? AND to_node_id = ?) OR (from_node_id = ? AND to_node_id = ?))""",
        (from_node_id, to_node_id, to_node_id, from_node_id),
    ):
        raise HarnessError(f"{a.display_name} and {b.display_name} are already joined by a segment.")
    label = _next_label("harness_segments", "S", a.harness_id)
    sid = db.lastrowid(
        "INSERT INTO harness_segments (harness_id, sheet_id, from_node_id, to_node_id, label) "
        "VALUES (?, ?, ?, ?, ?)",
        (a.harness_id, a.sheet_id, from_node_id, to_node_id, label),
    )
    return get_segment(sid)  # type: ignore[return-value]


def set_segment_length(segment_id: int, length_mm: float | None) -> None:
    """
    Set a segment's length. For a segment split by splices, or one of its
    sub-segments, the project's sub-segment rule applies (set_split_length).
    """
    if length_mm is not None and length_mm <= 0:
        raise HarnessError("A segment length must be greater than 0 mm.")
    seg = get_segment(segment_id)
    if seg is not None and (seg.parent_id is not None or children(segment_id)):
        set_split_length(segment_id, length_mm)
        return
    db.execute("UPDATE harness_segments SET length_mm = ? WHERE id = ?", (length_mm, segment_id))
    db.commit()


def delete_segment(segment_id: int) -> None:
    """
    Delete a segment. A segment split by splices goes with its sub-segments,
    and its splices come off the sheet. A sub-segment on its own cannot be
    deleted: remove its splice instead.
    """
    seg = get_segment(segment_id)
    if seg is None:
        return
    if seg.parent_id is not None:
        root = get_segment(root_of(segment_id))
        raise HarnessError(f"{seg.label} is a sub-segment of {root.label if root else 'a split segment'}: "
                           "remove its splice to merge it back.")
    _delete_chain(segment_id)
    db.commit()


def _delete_chain(root_id: int) -> None:
    """Delete a top-level segment with all its sub-segments and the splices on it (no commit)."""
    for nid in chain_nodes(root_id)[1:-1]:
        db.execute("DELETE FROM harness_nodes WHERE id = ?", (nid,))
    for sid in reversed(_subtree(root_id)):
        db.execute("DELETE FROM harness_segments WHERE id = ?", (sid,))


def split_segment(segment_id: int, x: float, y: float) -> HarnessNodeData:
    """
    Insert a breakout point into a segment, so a branch can leave from it.
    The first half keeps the designator; both halves start with no length,
    since only the engineer knows where along the bundle the split is.
    """
    seg = get_segment(segment_id)
    if seg is None:
        raise HarnessError("That segment no longer exists.")
    if seg.parent_id is not None or children(segment_id):
        raise HarnessError(f"{seg.label} is split by a splice. Place breakout points before "
                           "splices, or remove the splice first.")
    bp = add_breakout(seg.sheet_id, x, y)
    db.execute(
        "UPDATE harness_segments SET to_node_id = ?, length_mm = NULL WHERE id = ?",
        (bp.id, seg.id),
    )
    db.commit()
    add_segment(bp.id, seg.to_node_id)
    return bp


def segment_sides(segment_id: int) -> tuple[set[int], set[int], bool]:
    """
    The node ids on the from side and on the to side of a segment: what
    stays connected to each end when the segment is cut. The third value is
    False when the segment closes a loop: then both ends stay connected, and
    each "side" is only that end node itself.
    """
    seg = get_segment(segment_id)
    if seg is None:
        raise HarnessError("That segment no longer exists.")
    cut = set(_subtree(segment_id))   # a split segment is cut as a whole
    adj: dict[int, list[int]] = {}
    for s in get_leaf_segments(seg.sheet_id):
        if s.id not in cut:
            adj.setdefault(s.from_node_id, []).append(s.to_node_id)
            adj.setdefault(s.to_node_id, []).append(s.from_node_id)

    def reach(start: int) -> set[int]:
        seen, todo = {start}, [start]
        while todo:
            for nxt in adj.get(todo.pop(), []):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen
    a, b = reach(seg.from_node_id), reach(seg.to_node_id)
    if seg.to_node_id in a:   # loop: no clean split
        return {seg.from_node_id}, {seg.to_node_id}, False
    return a, b, True


def fit_drawing_to_length(segment_id: int, move_end: str) -> list[int]:
    """
    On a 1:1 sheet, make the segment's drawn length equal its typed length
    by moving one end ('from' or 'to') along the segment's direction. All
    nodes on that end's side move with it by the same offset, so the branch
    keeps its shape and the other side of the harness stays put. Returns
    the ids of the nodes moved.
    """
    seg = get_segment(segment_id)
    if seg is None or seg.length_mm is None:
        raise HarnessError("Set a length first.")
    nodes = {n.id: n for n in get_nodes(seg.sheet_id)}
    fixed, moving = ((seg.to_node_id, seg.from_node_id) if move_end == "from"
                     else (seg.from_node_id, seg.to_node_id))
    dx, dy = nodes[moving].x - nodes[fixed].x, nodes[moving].y - nodes[fixed].y
    drawn = math.hypot(dx, dy)
    if drawn < 1e-9:
        raise HarnessError(f"{seg.label} has no drawn direction (both ends at one point).")
    k = (seg.length_mm - drawn) / drawn
    off_x, off_y = dx * k, dy * k
    from_side, to_side, _bridge = segment_sides(segment_id)
    side = from_side if move_end == "from" else to_side
    for nid in side:
        n = nodes[nid]
        db.execute("UPDATE harness_nodes SET x_mm = ?, y_mm = ? WHERE id = ?",
                   (round(n.x + off_x, 6), round(n.y + off_y, 6), nid))
    db.commit()
    # Splices ride along the segments whose ends moved.
    for s in get_segments(seg.sheet_id):
        if s.parent_id is None and children(s.id) and side & {s.from_node_id, s.to_node_id}:
            layout_splices(s.id)
    return sorted(side)


def drawn_length(seg: HarnessSegmentData, nodes: dict[int, HarnessNodeData]) -> float:
    a, b = nodes[seg.from_node_id], nodes[seg.to_node_id]
    return math.hypot(b.x - a.x, b.y - a.y)


def is_to_scale(seg: HarnessSegmentData, nodes: dict[int, HarnessNodeData]) -> bool | None:
    """On a 1:1 sheet: drawn length matches typed length (None if no length is set)."""
    if seg.length_mm is None:
        return None
    return abs(drawn_length(seg, nodes) - seg.length_mm) <= SCALE_TOLERANCE_MM


# ═══════════════════════════════════════════════════════════════════
# SPLICES ON SEGMENTS
# ═══════════════════════════════════════════════════════════════════
# A splice sits on a segment without branching it. Placing one splits the
# segment into two sub-segments (S1 → S1a + S1b); a splice on a sub-segment
# splits it again (S1b → S1b-1 + S1b-2). The split segment stays as their
# parent (parent_id) and keeps its length; only the innermost sub-segments
# ("leaves") are drawn and routed through. A splice node's position is its
# fraction along the top-level segment, so it stays on the line when the
# segment's end nodes move.
#
# Sub-segment lengths (project setting 'subsegment_lengths'):
#   enforce — sub-segments always add up to their parent: setting one
#             adjusts its sibling (and that sibling's own parts, at the end
#             next to the change); setting a split segment's whole length
#             keeps the distance of its splices from its from-end.
#   warn    — each length is typed freely; DRC warns when they don't add up.

SUBSEG_ENFORCE = "enforce"
SUBSEG_WARN = "warn"


def subsegment_mode() -> str:
    mode = (db.get_project_setting("subsegment_lengths", SUBSEG_ENFORCE) or "").lower()
    return mode if mode in (SUBSEG_ENFORCE, SUBSEG_WARN) else SUBSEG_ENFORCE


def children(segment_id: int) -> list[HarnessSegmentData]:
    """The two sub-segments a splice split this segment into (from-side first), or []."""
    return [_row_to_segment(r) for r in db.fetchall(
        "SELECT * FROM harness_segments WHERE parent_id = ? ORDER BY id", (segment_id,))]


def _ordered_children(seg: HarnessSegmentData) -> list[HarnessSegmentData]:
    kids = children(seg.id)
    return sorted(kids, key=lambda k: k.from_node_id != seg.from_node_id)


def root_of(segment_id: int) -> int:
    seg = get_segment(segment_id)
    while seg is not None and seg.parent_id is not None:
        seg = get_segment(seg.parent_id)
    return seg.id if seg else segment_id


def _subtree(segment_id: int) -> list[int]:
    """This segment and all its sub-segments, parents before children."""
    out = [segment_id]
    for kid in children(segment_id):
        out.extend(_subtree(kid.id))
    return out


def leaves_of(segment_id: int) -> list[HarnessSegmentData]:
    """The innermost sub-segments of a segment, in order from its from-node."""
    seg = get_segment(segment_id)
    if seg is None:
        return []
    kids = _ordered_children(seg)
    if not kids:
        return [seg]
    return [leaf for k in kids for leaf in leaves_of(k.id)]


def chain_nodes(root_id: int) -> list[int]:
    """Node ids along a segment: its from-node, the splices on it in order, its to-node."""
    leaves = leaves_of(root_id)
    return [leaves[0].from_node_id] + [leaf.to_node_id for leaf in leaves] if leaves else []


def _child_labels(label: str) -> tuple[str, str]:
    """S1 → S1a/S1b; S1b → S1b-1/S1b-2; S1b-1 → S1b-1a/S1b-1b."""
    if label and label[-1].isdigit():
        return f"{label}a", f"{label}b"
    return f"{label}-1", f"{label}-2"


def placeable_splices(sheet_id: int) -> list[dict]:
    """Splice instances of this harness (or in no harness / section) not on the sheet."""
    hid = sheet_harness_id(sheet_id)
    if hid is None:
        return []
    rows = db.fetchall(
        """
        SELECT ci.id, ci.designation, c.name, ci.harness_id
        FROM component_instances ci JOIN components c ON c.id = ci.component_id
        WHERE c.component_type = 'splice'
          AND (ci.harness_id = ? OR (ci.harness_id IS NULL AND ci.section_id IS NULL))
          AND NOT EXISTS (SELECT 1 FROM harness_nodes hn
                          WHERE hn.sheet_id = ? AND hn.instance_id = ci.id)
        ORDER BY ci.designation
        """,
        (hid, sheet_id),
    )
    return [{"instance_id": r["id"], "designation": r["designation"] or "?",
             "component_name": r["name"], "harness_id": r["harness_id"]} for r in rows]


def _fraction_of(node_id: int, root: HarnessSegmentData) -> float:
    if node_id == root.from_node_id:
        return 0.0
    if node_id == root.to_node_id:
        return 1.0
    node = get_node(node_id)
    return node.position if node and node.position is not None else 0.5


def add_splice(sheet_id: int, instance_id: int, segment_id: int, *,
               distance_mm: float | None = None, from_end: bool = True,
               fraction: float | None = None) -> HarnessNodeData:
    """
    Put a splice on a (sub-)segment, splitting it in two. With distance_mm
    (from its from-node, or its to-node when from_end is False) and a set
    length, the parts get their lengths from it; otherwise they have none
    yet and the splice sits at `fraction` along the top-level segment
    (where it was clicked).
    """
    hid = _require_harness(sheet_id)
    seg = get_segment(segment_id)
    if seg is None or seg.sheet_id != sheet_id:
        raise HarnessError("That segment no longer exists.")
    if children(segment_id):
        raise HarnessError(f"{seg.label} is already split; place the splice on one of its sub-segments.")
    row = db.fetchone(
        """
        SELECT ci.designation, ci.harness_id, ci.section_id, c.component_type, h.name AS harness_name
        FROM component_instances ci JOIN components c ON c.id = ci.component_id
        LEFT JOIN harnesses h ON h.id = ci.harness_id WHERE ci.id = ?
        """, (instance_id,))
    if row is None:
        raise HarnessError("That item no longer exists.")
    desig = row["designation"] or "?"
    if row["component_type"] != "splice":
        raise HarnessError(f"{desig} is not a splice.")
    if row["harness_id"] is not None and row["harness_id"] != hid:
        raise HarnessError(_other_harness(desig, "splice", row["harness_name"], sheet_id, hid))
    if row["section_id"] is not None:
        raise HarnessError(f"{desig} is filed under a vehicle section. Move it to this harness first.")
    if db.fetchone("SELECT 1 FROM harness_nodes WHERE sheet_id = ? AND instance_id = ?",
                   (sheet_id, instance_id)):
        raise HarnessError(f"{desig} is already on this harness sheet.")

    a_len = b_len = None
    if distance_mm is not None:
        if seg.length_mm is None:
            raise HarnessError(f"{seg.label} has no length yet: give its length first, "
                               "or place the splice without a distance.")
        if not 0 < distance_mm < seg.length_mm:
            raise HarnessError(f"The distance must be between 0 and {seg.length_mm:g} mm "
                               f"(the length of {seg.label}).")
        a_len = distance_mm if from_end else seg.length_mm - distance_mm
        b_len = round(seg.length_mm - a_len, 6)

    root = require_segment(root_of(segment_id))
    f_from, f_to = _fraction_of(seg.from_node_id, root), _fraction_of(seg.to_node_id, root)
    if a_len is not None and seg.length_mm:
        t = a_len / seg.length_mm
    elif fraction is not None and f_to != f_from:
        t = (fraction - f_from) / (f_to - f_from)
    else:
        t = 0.5
    t = min(max(t, 0.02), 0.98)
    pos = f_from + t * (f_to - f_from)
    nodes = {n.id: n for n in get_nodes(sheet_id)}
    a, b = nodes[root.from_node_id], nodes[root.to_node_id]

    if row["harness_id"] is None:
        db.execute("UPDATE component_instances SET harness_id = ? WHERE id = ?", (hid, instance_id))
    nid = db.lastrowid(
        "INSERT INTO harness_nodes (harness_id, sheet_id, node_type, instance_id, x_mm, y_mm, position) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (hid, sheet_id, NODE_SPLICE, instance_id,
         a.x + pos * (b.x - a.x), a.y + pos * (b.y - a.y), pos),
    )
    la, lb = _child_labels(seg.label)
    for frm, to, label, length in ((seg.from_node_id, nid, la, a_len), (nid, seg.to_node_id, lb, b_len)):
        db.execute(
            "INSERT INTO harness_segments (harness_id, sheet_id, from_node_id, to_node_id, label, "
            "length_mm, parent_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (seg.harness_id, sheet_id, frm, to, label, length, seg.id),
        )
    db.commit()
    layout_splices(root.id)
    return get_node(nid)  # type: ignore[return-value]


def layout_splices(root_id: int) -> None:
    """
    Place the splices on a top-level segment: by their distances along it
    when every part has a length, else where they were; always on the line
    between its end nodes.
    """
    root = get_segment(root_id)
    if root is None:
        return
    leaves = leaves_of(root_id)
    inner = chain_nodes(root_id)[1:-1]
    if not inner:
        return
    lengths = [leaf.length_mm for leaf in leaves]
    if all(v is not None and v > 0 for v in lengths):
        total = sum(lengths)   # type: ignore[arg-type]
        acc, fractions = 0.0, []
        for v in lengths[:-1]:
            acc += v   # type: ignore[operator]
            fractions.append(acc / total)
    else:
        fractions = [_fraction_of(n, root) for n in inner]
    a, b = require_node(root.from_node_id), require_node(root.to_node_id)
    for nid, f in zip(inner, fractions):
        db.execute("UPDATE harness_nodes SET position = ?, x_mm = ?, y_mm = ? WHERE id = ?",
                   (f, a.x + f * (b.x - a.x), a.y + f * (b.y - a.y), nid))
    db.commit()


def remove_splice(node_id: int) -> None:
    """
    Take a splice off its segment: the two parts on either side of it merge
    back (length summed when both are set). The other splices on the segment
    stay where they are; the sub-segments are rebuilt and relabelled.
    """
    node = get_node(node_id)
    if node is None:
        return
    leaf = db.fetchone("SELECT id FROM harness_segments WHERE to_node_id = ?", (node_id,))
    if leaf is None:   # not on a segment (should not happen): just remove it
        db.execute("DELETE FROM harness_nodes WHERE id = ?", (node_id,))
        db.commit()
        return
    root = require_segment(root_of(leaf["id"]))
    leaves = leaves_of(root.id)
    nodes = chain_nodes(root.id)
    i = nodes.index(node_id)          # leaves[i-1] ends at it, leaves[i] starts there
    left, right = leaves[i - 1], leaves[i]
    merged = (left.length_mm + right.length_mm
              if left.length_mm is not None and right.length_mm is not None else None)
    parts = [(leaf.length_mm) for leaf in leaves[:i - 1]] + [merged] + \
            [(leaf.length_mm) for leaf in leaves[i + 1:]]
    keep_nodes = nodes[1:i] + nodes[i + 1:-1]
    for sid in reversed(_subtree(root.id)[1:]):
        db.execute("DELETE FROM harness_segments WHERE id = ?", (sid,))
    db.execute("DELETE FROM harness_nodes WHERE id = ?", (node_id,))
    # Rebuild: split the segment at each remaining splice in turn.
    current: HarnessSegmentData = root
    for k, splice in enumerate(keep_nodes):
        la, lb = _child_labels(current.label)
        rest = parts[k + 1:]
        b_len = sum(rest) if all(v is not None for v in rest) else None   # type: ignore[arg-type]
        for frm, to, label, length in ((current.from_node_id, splice, la, parts[k]),
                                       (splice, current.to_node_id, lb, b_len)):
            db.execute(
                "INSERT INTO harness_segments (harness_id, sheet_id, from_node_id, to_node_id, label, "
                "length_mm, parent_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (root.harness_id, root.sheet_id, frm, to, label, length, current.id),
            )
        current = _row_to_segment(db.fetchone(
            "SELECT * FROM harness_segments WHERE parent_id = ? AND from_node_id = ?",
            (current.id, splice)))
    db.commit()
    layout_splices(root.id)


def _sibling(seg: HarnessSegmentData) -> HarnessSegmentData | None:
    if seg.parent_id is None:
        return None
    return next((k for k in children(seg.parent_id) if k.id != seg.id), None)


def set_split_length(segment_id: int, length_mm: float | None) -> None:
    """
    Length of a split segment or a sub-segment, under the sub-segment rule.
    Enforce: computed as a plan first, refused as a whole if any part would
    become 0 mm or shorter. Warn: just stored.
    """
    if length_mm is not None and length_mm <= 0:
        raise HarnessError("A segment length must be greater than 0 mm.")
    seg = get_segment(segment_id)
    if seg is None:
        return
    plan: dict[int, float | None] = {segment_id: length_mm}
    if subsegment_mode() == SUBSEG_ENFORCE and length_mm is not None:
        lengths = {s.id: s.length_mm for s in get_segments(seg.sheet_id)}

        def current(sid: int) -> float | None:
            return plan.get(sid, lengths.get(sid))

        def with_parts(sid: int, value: float, adjust_to_end: bool) -> None:
            """Keep sid's parts adding up: the part at the adjusted end takes the change."""
            plan[sid] = value
            s = require_segment(sid)
            kids = _ordered_children(s)
            if not kids:
                return
            fixed, adjusted = (kids[0], kids[1]) if adjust_to_end else (kids[1], kids[0])
            fixed_len = current(fixed.id)
            if fixed_len is None:
                return
            rest = round(value - fixed_len, 6)
            if rest <= 0:
                raise HarnessError(
                    f"{s.label} would be {value:g} mm, but {fixed.label} alone is {fixed_len:g} mm.")
            with_parts(adjusted.id, rest, adjust_to_end)

        # The edited segment's own parts: its splices keep their distance from its from-end.
        with_parts(segment_id, length_mm, adjust_to_end=True)
        # Upwards: the sibling takes the difference, or the parent gets the sum.
        child = seg
        while child.parent_id is not None:
            parent = get_segment(child.parent_id)
            sib = _sibling(child)
            if parent is None or sib is None:
                break
            sib_is_to_side = sib.from_node_id == child.to_node_id
            parent_len = current(parent.id)
            if parent_len is not None:
                rest = round(parent_len - current(child.id), 6)   # type: ignore[operator]
                if rest <= 0:
                    raise HarnessError(
                        f"{child.label} can be at most {parent_len:g} mm: {parent.label} is "
                        f"{parent_len:g} mm (sub-segment lengths are enforced; switch to warn-only "
                        "in File → Project Settings… to type them freely).")
                # The sibling's part next to the edited one takes the change.
                with_parts(sib.id, rest, adjust_to_end=not sib_is_to_side)
                break
            sib_len = current(sib.id)
            if sib_len is None:
                break
            plan[parent.id] = round(current(child.id) + sib_len, 6)   # type: ignore[operator]
            child = parent
    for sid, value in plan.items():
        db.execute("UPDATE harness_segments SET length_mm = ? WHERE id = ?", (value, sid))
    db.commit()
    layout_splices(root_of(segment_id))


# ═══════════════════════════════════════════════════════════════════
# WIRE ROUTING AND LENGTHS
# ═══════════════════════════════════════════════════════════════════

def _harness_groups(harness_id: int) -> list[list[WireConnectionData]]:
    """The physical wires of a harness (parts joined through sheet ports are one wire)."""
    from app.database.wires import group_harness, physical_wire_groups
    return [g for g in physical_wire_groups() if group_harness(g) == harness_id]


def _harness_connections(harness_id: int) -> list[WireConnectionData]:
    """Every wire_connection of the harness's physical wires."""
    return [c for g in _harness_groups(harness_id) for c in g]


def _shortest_path(start: int, goal: int,
                   segments: list[HarnessSegmentData]) -> list[HarnessSegmentData] | None:
    """
    Fewest segments from start to goal, ties broken by the shorter typed
    length. A harness is normally a tree, so there is only one path.
    """
    adj: dict[int, list[tuple[int, HarnessSegmentData]]] = {}
    for s in segments:
        adj.setdefault(s.from_node_id, []).append((s.to_node_id, s))
        adj.setdefault(s.to_node_id, []).append((s.from_node_id, s))
    queue: list[tuple[int, float, int, list[HarnessSegmentData]]] = [(0, 0.0, start, [])]
    seen: set[int] = set()
    while queue:
        hops, length, node, path = heapq.heappop(queue)
        if node == goal:
            return path
        if node in seen:
            continue
        seen.add(node)
        for nxt, seg in adj.get(node, []):
            if nxt not in seen:
                heapq.heappush(queue, (hops + 1, length + (seg.length_mm or 0.0), nxt, path + [seg]))
    return None


def default_jumper_length() -> float:
    """The project's default jumper length in mm (File → Project Settings…)."""
    try:
        value = float(db.get_project_setting("default_jumper_length_mm", DEFAULT_JUMPER_LENGTH_MM))
    except (TypeError, ValueError):
        return float(DEFAULT_JUMPER_LENGTH_MM)
    return value if value > 0 else float(DEFAULT_JUMPER_LENGTH_MM)


def set_nodes(node_of: dict) -> dict:
    """
    Test points (TP1.1 …) with no node of their own whose set (TP1) is on the
    harness sheet: each → its set's node, so their wires route to it (§176).
    """
    out = {}
    for r in db.fetchall("SELECT id, parent_instance_id FROM component_instances "
                         "WHERE part_role = 'contact' AND parent_instance_id IS NOT NULL"):
        if r["id"] not in node_of and r["parent_instance_id"] in node_of:
            out[r["id"]] = node_of[r["parent_instance_id"]]
    return out


def compute_routes(harness_id: int) -> dict[int, WireRoute]:
    """
    wire_connection id → WireRoute for every wire in this harness. A wire
    joined through sheet ports is one physical wire: it is routed between
    its far ends (the pins), and all its parts share the one route.

    A jumper (both ends on one connector) runs through no segment: its length
    is the one typed for it, else the project default, flagged "verify".
    """
    from app.database import wire_type_queries as wtq
    from app.database.wires import pin_ends

    groups = _harness_groups(harness_id)
    sheet_id = harness_sheet_id(harness_id)

    def assign(routes: dict[int, WireRoute], group: list[WireConnectionData], route: WireRoute) -> None:
        route.connection_ids = [c.id for c in group]
        for c in group:
            routes[c.id] = route

    desig = {r["id"]: r["designation"] or "?" for r in db.fetchall(
        "SELECT id, designation FROM component_instances")}
    # Strict enforcement: no lengths until every wire of the harness has a type.
    blocked = (wtq.get_wire_enforcement_mode() == "strict"
               and any(c.wire_type_id is None for g in groups for c in g))
    blocked_msg = ("Strict enforcement: lengths are calculated once every wire "
                   "in the harness has a wire type")
    jumper_default = default_jumper_length()
    nodes = get_nodes(sheet_id) if sheet_id is not None else []
    node_of = {n.instance_id: n for n in nodes if n.instance_id is not None}
    node_of.update(set_nodes(node_of))       # a test point set's node stands for its test points (§176)
    segments = get_leaf_segments(sheet_id) if sheet_id is not None else []   # split segments: their parts
    seg_by_id = {s.id: s for s in segments}

    routes: dict[int, WireRoute] = {}
    for g in groups:
        ends = [inst for inst, _pin in pin_ends(g)]
        if len(ends) == 2 and ends[0] == ends[1]:
            assign(routes, g, _jumper_route(g, ends[0], desig.get(ends[0], "?"),
                                            jumper_default, blocked_msg if blocked else ""))
            continue
        if sheet_id is None:
            assign(routes, g, WireRoute(ROUTE_NO_SHEET, message="its harness has no harness sheet"))
            continue
        if len(ends) < 2:
            assign(routes, g, WireRoute(ROUTE_UNROUTED, message="one end is not connected to a pin"))
            continue
        if len(ends) > 2:
            assign(routes, g, WireRoute(
                ROUTE_UNROUTED, message="joined through sheet ports to more than two pins"))
            continue
        a_end, b_end = ends
        missing = [desig.get(e, "?") for e in (a_end, b_end) if e not in node_of]
        if missing:
            assign(routes, g, WireRoute(
                ROUTE_UNROUTED, message=f"{' and '.join(missing)} not on the harness sheet"))
            continue
        path = _shortest_path(node_of[a_end].id, node_of[b_end].id, segments)
        if path is None:
            assign(routes, g, WireRoute(
                ROUTE_UNROUTED, message=f"no segments join {desig[a_end]} and {desig[b_end]}"))
            continue
        ids = [s.id for s in path]
        unset = [seg_by_id[i].label for i in ids if seg_by_id[i].length_mm is None]
        if blocked:
            assign(routes, g, WireRoute(ROUTE_BLOCKED, segment_ids=ids, message=blocked_msg))
        elif unset:
            assign(routes, g, WireRoute(
                ROUTE_INCOMPLETE, segment_ids=ids, message=f"length not set on {', '.join(unset)}"))
        else:
            assign(routes, g, WireRoute(
                ROUTE_OK, length_mm=round(sum(seg_by_id[i].length_mm or 0.0 for i in ids), 3),
                segment_ids=ids, length_source=LENGTH_SEGMENTS))
    return routes


def _jumper_route(group: list[WireConnectionData], instance_id: int, designation: str,
                  default_mm: float, blocked_msg: str) -> WireRoute:
    if blocked_msg:
        return WireRoute(ROUTE_BLOCKED, message=blocked_msg, jumper_instance_id=instance_id)
    typed = next((c.length_mm for c in group if c.length_mm is not None), None)
    if typed is not None:
        return WireRoute(ROUTE_JUMPER, length_mm=typed, length_source=LENGTH_MANUAL,
                         message=f"jumper on {designation}: length typed (manual)",
                         jumper_instance_id=instance_id)
    return WireRoute(ROUTE_JUMPER, length_mm=default_mm, length_source=LENGTH_DEFAULT,
                     message=f"jumper on {designation}: default length {default_mm:g} mm — verify",
                     jumper_instance_id=instance_id)


def set_jumper_length(connection_id: int, length_mm: float | None) -> None:
    """
    Type a jumper's length (None: back to the project default, flagged
    "verify" again). Stored on every part of a port-joined wire. Other wires
    get their length from the segments they run through, so are refused.
    """
    from app.database.wires import physical_wire_of, pin_ends
    group = physical_wire_of(connection_id)
    if not group:
        raise HarnessError("That wire no longer exists.")
    ends = [inst for inst, _pin in pin_ends(group)]
    if not (len(ends) == 2 and ends[0] == ends[1]):
        raise HarnessError("Only a jumper's length is typed. Other wires get theirs from the "
                           "segments they run through on the harness sheet.")
    if length_mm is not None and length_mm <= 0:
        raise HarnessError("A wire length must be greater than 0 mm.")
    for c in group:
        db.execute("UPDATE wire_connections SET length_mm = ? WHERE id = ?", (length_mm, c.id))
    db.commit()


def jumpers_by_instance(routes: dict[int, WireRoute]) -> dict[int, list[WireRoute]]:
    """Connector instance id → its jumpers (one route per physical wire, by first part)."""
    out: dict[int, list[WireRoute]] = {}
    for cid, route in sorted(routes.items()):
        if route.is_jumper and cid == min(route.connection_ids or [cid]):
            out.setdefault(route.jumper_instance_id, []).append(route)   # type: ignore[arg-type]
    return out


def all_wire_routes() -> dict[int, WireRoute]:
    """Routes for every wire that is in a harness, keyed by wire_connection id."""
    routes: dict[int, WireRoute] = {}
    for r in db.fetchall("SELECT id FROM harnesses"):
        routes.update(compute_routes(r["id"]))
    return routes


def segment_wires(routes: dict[int, WireRoute]) -> dict[int, list[int]]:
    """segment id → ids of the wire_connections routed through it."""
    out: dict[int, list[int]] = {}
    for conn_id, route in routes.items():
        # A physical wire of several parts counts once (its first part).
        if route.connection_ids and conn_id != min(route.connection_ids):
            continue
        for sid in route.segment_ids:
            out.setdefault(sid, []).append(conn_id)
    return out


# ═══════════════════════════════════════════════════════════════════
# DRC
# ═══════════════════════════════════════════════════════════════════

def device_cables(sheet_id: int) -> list[tuple[int, int, str]]:
    """
    A device's attached cable on a harness sheet (§141): (the device's node,
    the node of the harness connector its end connector mates with, "A1-W1
    🔒 500 mm"). Not a segment: the cable is the device's, of fixed length,
    and the harness starts at the mating connector.
    """
    from app.database import matings as mq
    from app.models import device_parts as dp
    nodes = get_nodes(sheet_id)
    node_of = {n.instance_id: n for n in nodes if n.instance_id is not None}
    out = []
    for n in nodes:
        if n.node_type != NODE_DEVICE or n.instance_id is None:
            continue
        dev = db.fetchone("SELECT ci.designation, ci.assembly_component_id, c.attributes_json FROM component_instances ci "
                          "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (n.instance_id,))
        if dev is None:
            continue
        import json
        parts = dp.device_parts(json.loads(dev["attributes_json"] or "{}"))
        fitted: dict[str, str] = {}
        if dev["assembly_component_id"]:
            asm = db.fetchone("SELECT attributes_json FROM components WHERE id = ?", (dev["assembly_component_id"],))
            if asm is not None:
                fitted = {f.slot: f.cable_slot for f in dp.device_assembly(json.loads(asm["attributes_json"] or "{}")).fitted}
        by_end = {c.end_slot: c for c in parts.cables if c.end_slot}
        by_slot = {c.slot: c for c in parts.cables}
        for r in db.fetchall("SELECT id, part_slot FROM component_instances WHERE parent_instance_id = ? "
                             "AND part_role IN ('cable_end', 'fitted')", (n.instance_id,)):
            cable = by_end.get(r["part_slot"]) or by_slot.get(fitted.get(r["part_slot"], ""))
            mate = mq.counterpart(r["id"])
            if cable is None or mate not in node_of:
                continue
            out.append((n.id, node_of[mate].id, f"{dev['designation'] or '?'}-{cable.slot}  🔒 {cable.length_mm:g} mm"))
    return out


def harness_drc(sheet_id: int) -> list[DrcViolation]:
    """
    Harness sheet checks (all warnings): no harness bound, segments with no
    length, a loop in the topology, sub-segments not adding up to their
    split segment, connectors / splices of the harness missing from the
    sheet, wires that cannot be routed, jumpers still on the default
    length, the accessories (accessory_queries.accessory_drc), and cables
    whose conductors do not run together (CABLE_ROUTE).
    """
    out: list[DrcViolation] = []

    def warn(rule: str, msg: str, x: float | None = None, y: float | None = None) -> None:
        out.append(DrcViolation(rule=rule, severity="warning", message=msg,
                                sheet_id=sheet_id, x=x, y=y))

    hid = sheet_harness_id(sheet_id)
    if hid is None:
        warn("HARNESS_SHEET", "Harness sheet is not bound to a harness.")
        return out

    nodes = {n.id: n for n in get_nodes(sheet_id)}
    segments = get_leaf_segments(sheet_id)
    for s in segments:
        if s.length_mm is None:
            a, b = nodes[s.from_node_id], nodes[s.to_node_id]
            warn("SEG_LENGTH", f"Segment {s.label} ({a.display_name}–{b.display_name}) has no length.",
                 (a.x + b.x) / 2, (a.y + b.y) / 2)

    parent = {n: n for n in nodes}

    def find(n: int) -> int:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    for s in segments:
        ra, rb = find(s.from_node_id), find(s.to_node_id)
        if ra == rb:
            warn("SEG_LOOP", f"Segment {s.label} closes a loop; a harness should branch like a tree.")
        else:
            parent[ra] = rb

    # Sub-segments must add up to the segment they were split from.
    by_id = {s.id: s for s in get_segments(sheet_id)}
    for parent_seg in by_id.values():
        kids = children(parent_seg.id)
        if parent_seg.length_mm is None or len(kids) != 2 or any(k.length_mm is None for k in kids):
            continue
        total = kids[0].length_mm + kids[1].length_mm   # type: ignore[operator]
        if abs(total - parent_seg.length_mm) > 1e-6:
            warn("SUBSEG_SUM", f"{kids[0].label} + {kids[1].label} = {total:g} mm, but "
                               f"{parent_seg.label} is {parent_seg.length_mm:g} mm.")

    on_sheet = {n.instance_id for n in nodes.values() if n.instance_id is not None}
    for r in db.fetchall(
        """
        SELECT ci.id, ci.designation, c.component_type FROM component_instances ci
        JOIN components c ON c.id = ci.component_id
        WHERE ci.harness_id = ? AND (c.component_type IN ('connector', 'splice')
                                     OR (c.component_type = 'test_contact' AND ci.part_role = 'contact'))
          AND EXISTS (SELECT 1 FROM placements p WHERE p.instance_id = ci.id)
        ORDER BY ci.designation
        """,
        (hid,),
    ):
        if r["id"] not in on_sheet and r["id"] not in set_nodes({i: None for i in on_sheet}):   # its set stands in
            kind = {"splice": "Splice", "test_contact": "Test contact"}.get(r["component_type"], "Connector")
            rule = "HARNESS_SPLICE" if r["component_type"] == "splice" else "HARNESS_CONN"
            warn(rule, f"{kind} {r['designation']} is in this harness but not on its sheet.")

    from app.database.wires import ensure_wire_numbers, wire_label
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM nets")}
    conns = {c.id: c for c in _harness_connections(hid)}
    numbers = ensure_wire_numbers()
    routes = compute_routes(hid)
    for cid, route in routes.items():
        if route.connection_ids and cid != min(route.connection_ids):
            continue                      # a port-joined wire is reported once
        if route.status == ROUTE_UNROUTED:
            warn("WIRE_ROUTE", f"Net {names.get(conns[cid].net_id, '?')}: wire not routed — {route.message}.")
        elif route.needs_verify:
            wire = wire_label(numbers.get(cid)) or "wire"
            warn("JUMPER_LENGTH", f"Net {names.get(conns[cid].net_id, '?')}: {wire} is a {route.message} "
                                  "(type its length in Wire Properties or on its loop on the harness sheet).")
    from app.database.accessory_queries import accessory_drc
    out.extend(accessory_drc(sheet_id, routes))
    # Cables (Phase 8a): the conductors of a cable run along one route — it is one jacket.
    from app.database import cable_queries as cabq
    # Cable assemblies (§141): a fixed length, which their route must match.
    for r in db.fetchall("SELECT ci.id, ci.designation, c.name, c.attributes_json FROM component_instances ci "
                         "JOIN components c ON c.id = ci.component_id WHERE ci.harness_id = ? "
                         "AND c.component_type = 'cable_assembly'", (hid,)):
        import json
        try:
            fixed = float(json.loads(r["attributes_json"] or "{}").get("length_mm") or 0)
        except (TypeError, ValueError):
            fixed = 0.0
        owned = [x["id"] for x in db.fetchall("SELECT id FROM wire_connections WHERE owner_instance_id = ?",
                                              (r["id"],))]
        lengths = [x for c in owned if c in routes and (x := routes[c].length_mm) is not None]
        if fixed and lengths and abs(max(lengths) - fixed) > ASSEMBLY_TOLERANCE_MM:
            route = max(lengths)
            why = ("it does not reach — shorten the route or choose a longer one" if route > fixed
                   else "longer than its route — the rest has to be stowed")
            warn("ASSEMBLY_LENGTH", f"{r['designation'] or '?'} ({r['name']}) is {fixed:g} mm, its route "
                                    f"{route:g} mm: {why}.")
    for cable in cabq.cables_for_harness(hid):
        if cabq.owner_of(cable.id):
            continue                      # a cable assembly's / device's cable: checked above
        problem = cabq.route_problem(cable, routes)
        if problem:
            warn("CABLE_ROUTE", f"Cable {cable.label} ({cable.type_name}): {problem}. "
                                "Route its conductors along the same segments.")
    return out
