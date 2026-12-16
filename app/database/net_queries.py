# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — net database queries.
CRUD for nets, wire_segments, net_labels, and sheet ports (stored as net_labels with type).
"""

from __future__ import annotations

import json
import re
import math

from app.database.connection import db
from app.models.net import (
    DrcViolation, NetData, NetLabelData, Point,
    SheetPortData, WireSegmentData,
)


# ── Auto-name counter ─────────────────────────────────────────────────────────

def _next_auto_net_name(sheet_id: int) -> str:
    """
    The next automatic net name (Net1, Net2, …), unique in the whole
    project: nets with the same name on different sheets are one net, so
    automatic names must never repeat across sheets.
    """
    rows = db.fetchall("SELECT name FROM nets WHERE name LIKE 'Net%'")
    used: set[int] = set()
    for r in rows:
        try:
            used.add(int(r["name"][3:]))
        except (ValueError, IndexError):
            pass
    n = 1
    while n in used:
        n += 1
    return f"Net{n}"


class NetNameTaken(ValueError):
    """
    rename_net: another net already has this name, on some sheet. Same name =
    same net, so joining them is never silent (design log §126): the user is
    asked, and rename_net(..., join=True) joins them.
    """

    def __init__(self, name: str, where: str) -> None:
        super().__init__(f"{name} already exists ({where}).")
        self.name, self.where = name, where


def sheets_text(sheet_ids) -> str:
    """'sheet 2', 'sheets 2 and 5', 'sheets 1, 2 and 5' — by sheet number, else name."""
    wanted = set(sheet_ids)
    names = [r["number"] or r["name"] for r in db.fetchall(
        "SELECT id, name, number FROM sheets ORDER BY order_index, id") if r["id"] in wanted]
    if len(names) <= 1:
        return f"sheet {names[0] if names else '?'}"
    return f"sheets {', '.join(names[:-1])} and {names[-1]}"


# ═══════════════════════════════════════════════════════════════════
# NETS
# ═══════════════════════════════════════════════════════════════════

def get_or_create_net(name: str, sheet_id: int | None) -> int:
    """Return the id of a net with this name on this sheet, creating if needed."""
    row = db.fetchone(
        "SELECT id FROM nets WHERE name=? AND sheet_id IS ?",
        (name, sheet_id),
    )
    if row:
        return row["id"]
    return db.lastrowid(
        "INSERT INTO nets (name, sheet_id) VALUES (?, ?)",
        (name, sheet_id),
    )


def get_nets_for_sheet(sheet_id: int) -> list[NetData]:
    rows = db.fetchall(
        """
        SELECT n.id, n.name, n.sheet_id, n.color
        FROM nets n
        WHERE n.sheet_id = ? OR n.sheet_id IS NULL
        ORDER BY n.name
        """,
        (sheet_id,),
    )
    return [
        NetData(
            id=r["id"],
            name=r["name"],
            sheet_id=r["sheet_id"],
            color=r["color"] or "",
        )
        for r in rows
    ]


def get_all_nets() -> list[NetData]:
    rows = db.fetchall("SELECT * FROM nets ORDER BY name")
    return [
        NetData(id=r["id"], name=r["name"],
                sheet_id=r["sheet_id"], color=r["color"] or "")
        for r in rows
    ]


def _names_on_net(net_id: int, sheet_id: int) -> set[str]:
    """
    The net names the sheet ports on this net's wires carry. Normally just the
    net's name; two names when they disagree (the net then takes the first,
    with a warning). Net labels only show their net (design log §126).
    """
    wires = [seg.points for seg in get_wire_segments_for_sheet(sheet_id)
             if seg.connection_id and db.fetchone("SELECT 1 FROM wire_connections WHERE id=? AND net_id=?",
                                                  (seg.connection_id, net_id))]
    names: set[str] = set()
    for port in get_sheet_ports_for_sheet(sheet_id):
        name = port.net_name.strip()
        if name and any(_on_polyline(pts, port.x, port.y) for pts in wires):
            names.add(name)
    return names


def rename_net(net_id: int, new_name: str, join: bool = False) -> int:
    """
    Rename a net by hand (Wire Properties, typing into one of its net labels,
    a sheet port's net name). The name then sticks: it is kept through
    re-derivation ('user'). Net labels only show their net, so they follow by
    themselves; the sheet ports carrying the old name get the new one. Port
    names are never changed: a port name only says which ports belong
    together, even where it reads like the net (design log §118).

    The old name is the net's name and every name the sheet ports on it give
    it on this sheet — when they disagree, the rename makes them one again.

    A given name is the same net on every sheet (spec §8.1), so it is renamed
    on every sheet. An automatic name (Net1…) belongs to one sheet only.

    A new name another net already has (with wires, on any sheet) joins the
    two — same name = same net — which is never silent (design log §126):
    without join, NetNameTaken is raised and nothing changes. With join, the
    wires move onto that net on the sheets where it is, and take its name on
    the others. Sheet ports join this way without asking (§126, 6).

    Raises ValueError for an empty name or a 'PORT:' prefix. Returns how many
    sheet ports changed.
    """
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("The net name cannot be empty.")
    if new_name.upper().startswith(_PORT_PREFIX):
        raise ValueError(f"Net names cannot start with '{_PORT_PREFIX}'.")
    row = db.fetchone("SELECT name, sheet_id, name_source FROM nets WHERE id=?", (net_id,))
    if row is None:
        raise ValueError(f"No net with id {net_id}")
    old_name, sheet_id = row["name"], row["sheet_id"]
    aliases = (_names_on_net(net_id, sheet_id) if sheet_id is not None else set()) | {old_name}
    if aliases == {new_name}:
        return 0
    aliases.discard(new_name)
    project_wide = row["name_source"] != "auto" or len(aliases) > 1
    marks_a = ",".join("?" * len(aliases))
    if project_wide:
        nets = db.fetchall(f"SELECT id, sheet_id FROM nets WHERE id=? OR "
                           f"(name IN ({marks_a}) AND name_source<>'auto')", (net_id, *aliases))
    else:
        nets = db.fetchall("SELECT id, sheet_id FROM nets WHERE id=?", (net_id,))
    net_ids = {r["id"] for r in nets}
    our_sheets = {r["sheet_id"] for r in nets}

    # Checks first: nothing changes if the rename is refused.
    others = [r for r in db.fetchall("SELECT id, sheet_id FROM nets WHERE name=?", (new_name,))
              if r["id"] not in net_ids]
    taken = {r["sheet_id"]: r["id"] for r in others
             if db.fetchone("SELECT 1 FROM wire_connections WHERE net_id=? LIMIT 1", (r["id"],))}
    if taken and not join:
        raise NetNameTaken(new_name, sheets_text(taken))
    leftovers = [r["id"] for r in others              # empty leftover nets with that name
                 if r["sheet_id"] not in taken and r["sheet_id"] in our_sheets]
    port_updates: list[tuple[int, str]] = []    # sheet ports carrying the net
    for r in db.fetchall("SELECT id, sheet_id, net_name FROM net_labels WHERE net_name LIKE ?",
                         (f"{_PORT_PREFIX}%",)):
        parts = r["net_name"][len(_PORT_PREFIX):].split(":", 2)
        if len(parts) < 3 or (not project_wide and r["sheet_id"] != sheet_id):
            continue
        direction, port_name, port_net = parts
        if port_net.strip() in aliases:
            port_updates.append((r["id"], f"{_PORT_PREFIX}{direction}:{port_name}:{new_name}"))

    for nid in leftovers:
        db.execute("DELETE FROM nets WHERE id=?", (nid,))
    kept = []
    for r in nets:
        target = taken.get(r["sheet_id"])
        if target is None:
            kept.append(r["id"])
        else:                                   # joined: the wires move onto the other net
            db.execute("UPDATE wire_connections SET net_id=? WHERE net_id=?", (target, r["id"]))
            db.execute("DELETE FROM nets WHERE id=?", (r["id"],))
    for port_id, encoded in port_updates:
        db.execute("UPDATE net_labels SET net_name=? WHERE id=?", (encoded, port_id))
    if kept:
        marks = ",".join("?" * len(kept))
        db.execute(f"UPDATE nets SET name=?, name_source='user' WHERE id IN ({marks})", (new_name, *kept))
    if taken:            # an automatic name typed (Net3): a given one now, joining on every sheet
        marks = ",".join("?" * len(taken))
        db.execute(f"UPDATE nets SET name_source='user' WHERE name_source='auto' AND id IN ({marks})",
                   tuple(taken.values()))
    db.commit()
    return len(port_updates)


def give_new_automatic_net(sheet_id: int, connection_ids) -> str:
    """
    Put these wires (one sheet) on a new net with an automatic name, which
    they then keep — Cut Net Here / Separate from Net (design log §126).
    Returns the new name.
    """
    name = _next_auto_net_name(sheet_id)
    net_id = get_or_create_net(name, sheet_id)
    ids = list(connection_ids)
    marks = ",".join("?" * len(ids))
    db.execute(f"UPDATE wire_connections SET net_id=? WHERE id IN ({marks})", (net_id, *ids))
    db.commit()
    return name


class _Joins:
    """Union-find over wire_connection ids, with join keys (a pin, a splice, a port…)."""

    def __init__(self, ids, aliases: dict | None = None) -> None:
        self.parent = {i: i for i in ids}
        self._first: dict[object, int] = {}
        self._aliases = aliases or {}       # pin keys of mated connectors → one key (§137)

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)

    def key(self, key: object, cid: int) -> None:
        if key in self._first:
            self.union(cid, self._first[key])
        else:
            self._first[key] = cid

    def ends(self, row, splices: set[int]) -> None:
        """A connection's pin ends: all ports of a splice are one node, and mated pins too (§137)."""
        for inst, pin in ((row["from_instance_id"], row["from_pin_id"]),
                          (row["to_instance_id"], row["to_pin_id"])):
            if inst is not None and pin is not None:
                k = ("splice", inst) if inst in splices else ("pin", inst, pin)
                self.key(self._aliases.get(k, k), row["conn_id"])

    def groups(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = {}
        for cid in self.parent:
            out.setdefault(self.find(cid), []).append(cid)
        return out


def net_pieces(net_id: int) -> list[set[int]]:
    """
    The separate pieces of a net: sets of wire_connection ids joined by pins,
    splices, junctions or sheet ports (carrying the net on one sheet, or
    matching between sheets). A given name is one net on every sheet, so its
    pieces are looked for on all of them; an automatic one only on its own.
    More than one piece: the pieces are joined by their name alone, and
    Separate from Net can split one off (design log §126).
    """
    from app.database.splice_queries import splice_instance_ids
    row = db.fetchone("SELECT name, name_source FROM nets WHERE id=?", (net_id,))
    if row is None:
        return []
    ids = [net_id] if row["name_source"] == "auto" else [r["id"] for r in db.fetchall(
        "SELECT id FROM nets WHERE name=? AND name_source<>'auto'", (row["name"],))]
    marks = ",".join("?" * len(ids))
    conns = db.fetchall(
        f"""
        SELECT wc.id AS conn_id, n.sheet_id, wc.from_instance_id, wc.from_pin_id,
               wc.to_instance_id, wc.to_pin_id
        FROM wire_connections wc JOIN nets n ON n.id = wc.net_id
        WHERE wc.net_id IN ({marks})
        """, tuple(ids))
    from app.database.matings import pin_aliases
    joins = _Joins((c["conn_id"] for c in conns), pin_aliases())
    splices = splice_instance_ids()
    for c in conns:
        joins.ends(c, splices)
    for sid in {c["sheet_id"] for c in conns}:
        segs = [sg for sg in get_wire_segments_for_sheet(sid) if sg.connection_id in joins.parent]
        for port in get_sheet_ports_for_sheet(sid):
            name = port.net_name.strip()
            for sg in segs:
                if name and _on_polyline(sg.points, port.x, port.y):
                    joins.key(("port", sid, name), sg.connection_id)
        for _jid, x, y in get_junctions(sid):
            through = [sg.connection_id for sg in segs if _on_polyline(sg.points, x, y)]
            for other in through[1:]:
                joins.union(through[0], other)
    for group in port_joined_groups():
        inside = [c for c in group if c in joins.parent]
        for other in inside[1:]:
            joins.union(inside[0], other)
    return [set(g) for g in joins.groups().values()]


def delete_net(net_id: int) -> None:
    db.execute("DELETE FROM nets WHERE id=?", (net_id,))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# WIRE SEGMENTS
# ═══════════════════════════════════════════════════════════════════

def create_wire_segment(seg: WireSegmentData) -> int:
    """Persist a wire segment and return its id."""
    points_json = json.dumps([[p.x, p.y] for p in seg.points])
    sid = db.lastrowid(
        """
        INSERT INTO wire_segments (sheet_id, connection_id, points_json)
        VALUES (?, ?, ?)
        """,
        (seg.sheet_id, seg.connection_id or None, points_json),
    )
    seg.id = sid
    return sid


def update_wire_segment_points(segment_id: int, points: list[Point]) -> None:
    points_json = json.dumps([[p.x, p.y] for p in points])
    db.execute(
        "UPDATE wire_segments SET points_json=? WHERE id=?",
        (points_json, segment_id),
    )
    db.commit()


def delete_wire_segment(segment_id: int) -> None:
    db.execute("DELETE FROM wire_segments WHERE id=?", (segment_id,))
    db.commit()


def is_locked_wire(segment_id: int) -> bool:
    """A pre-wired conductor of a device's attached cable or a cable assembly (§141)."""
    return db.fetchone("SELECT 1 FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
                       "WHERE ws.id = ? AND wc.owner_instance_id IS NOT NULL AND wc.extension = 0",
                       (segment_id,)) is not None


LOCKED_WIRE_TEXT = ("is a conductor of {owner}'s cable, made with it: it is not deleted, cut or "
                    "dragged on its own — move or delete {owner} instead.")


def locked_wire_owner(segment_id: int) -> str:
    """The designation of the item a pre-wired conductor belongs to ('' for a wire drawn by hand)."""
    r = db.fetchone("SELECT ci.designation FROM wire_segments ws JOIN wire_connections wc ON wc.id = ws.connection_id "
                    "JOIN component_instances ci ON ci.id = wc.owner_instance_id WHERE ws.id = ?", (segment_id,))
    return (r["designation"] or "?") if r else ""


def delete_owned_wires(instance_id: int) -> None:
    """An item's pre-wired conductors, their drawn segments and their cables (it is deleted, §141)."""
    ids = [r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE owner_instance_id = ?", (instance_id,))]
    if ids:
        marks = ",".join("?" * len(ids))
        db.execute(f"DELETE FROM wire_segments WHERE connection_id IN ({marks})", tuple(ids))
        db.execute(f"DELETE FROM wire_connections WHERE id IN ({marks})", tuple(ids))
    db.execute("DELETE FROM cables WHERE owner_instance_id = ?", (instance_id,))
    db.commit()


def delete_wire(segment_id: int) -> None:
    """Delete a drawn wire, and its connection unless another segment uses it."""
    row = db.fetchone("SELECT connection_id FROM wire_segments WHERE id=?", (segment_id,))
    if row is None:
        return
    db.execute("DELETE FROM wire_segments WHERE id=?", (segment_id,))
    cid = row["connection_id"]
    if cid:
        db.execute(
            """
            DELETE FROM wire_connections WHERE id=?
            AND NOT EXISTS (SELECT 1 FROM wire_segments WHERE connection_id=?)
            """,
            (cid, cid),
        )
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# JUNCTIONS (T-junctions on logical sheets)
# ═══════════════════════════════════════════════════════════════════

def get_junctions(sheet_id: int) -> list[tuple[int, float, float]]:
    """(id, x, y) of every junction on the sheet."""
    return [(r["id"], r["x_mm"], r["y_mm"]) for r in db.fetchall(
        "SELECT id, x_mm, y_mm FROM junctions WHERE sheet_id = ? ORDER BY id", (sheet_id,))]


def create_junction(sheet_id: int, x: float, y: float) -> int:
    """A junction at (x, y); an existing one there is reused."""
    for jid, jx, jy in get_junctions(sheet_id):
        if math.hypot(jx - x, jy - y) <= 0.01:
            return jid
    return db.lastrowid("INSERT INTO junctions (sheet_id, x_mm, y_mm) VALUES (?, ?, ?)",
                        (sheet_id, x, y))


def move_junction(junction_id: int, x: float, y: float) -> None:
    db.execute("UPDATE junctions SET x_mm = ?, y_mm = ? WHERE id = ?", (x, y, junction_id))
    db.commit()


def delete_junction(junction_id: int) -> None:
    db.execute("DELETE FROM junctions WHERE id = ?", (junction_id,))
    db.commit()


def _copy_connection_for_part(connection_id: int) -> int | None:
    """A new connection with a wire's properties, for the second part of a split wire."""
    from dataclasses import replace

    from app.database import wire_type_queries as wtq
    conn = wtq.get_wire_connection(connection_id)
    if conn is None:
        return None
    return wtq.create_wire_connection(replace(
        conn, id=0, from_instance_id=None, from_pin_id=None,
        from_terminal_id=None, from_terminal_source="none"))


def split_wire_at(segment_id: int, x: float, y: float) -> int | None:
    """
    Split a wire where its path passes through (x, y), not at one of its
    ends: the first part keeps the row and connection, the second gets a
    copy of its properties (as delete_wire_leg does). Returns the second
    part's id, or None if the point is not on the wire's middle.
    """
    row = db.fetchone("SELECT sheet_id, connection_id FROM wire_segments WHERE id=?", (segment_id,))
    if row is None or is_locked_wire(segment_id):
        return None
    seg = next((s for s in get_wire_segments_for_sheet(row["sheet_id"]) if s.id == segment_id), None)
    if seg is None or len(seg.points) < 2:
        return None
    pts = seg.points
    if any(math.hypot(e.x - x, e.y - y) <= 0.01 for e in (pts[0], pts[-1])):
        return None
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if _on_polyline([a, b], x, y):
            at = Point(x, y)
            first = pts[:i + 1] + ([at] if math.hypot(a.x - x, a.y - y) > 0.01 else [])
            second = ([at] if math.hypot(b.x - x, b.y - y) > 0.01 else []) + pts[i + 1:]
            if len(first) < 2:
                first = pts[:i + 1]
            update_wire_segment_points(segment_id, first)
            new_conn = _copy_connection_for_part(seg.connection_id) if seg.connection_id else None
            return create_wire_segment(WireSegmentData(
                sheet_id=seg.sheet_id, connection_id=new_conn or 0, points=second))
    return None


SPLIT_GAP_MM = 2.0     # Split Wire Here: the gap between the two loose ends
SPLIT_REACH_MM = 1.5   # how far from the wire's line a click still means this wire (its click area is 1 mm)


def split_wire_gap(segment_id: int, x: float, y: float, gap: float = SPLIT_GAP_MM) -> int | None:
    """
    Split Wire Here (design log §134): cut a wire at the point of its path
    nearest (x, y) — a click is hardly ever exactly on the line (§187) —
    leaving a small gap with two loose ends, on any leg, so a straight wire
    too. The first part keeps the row and connection; the second gets a copy
    of its properties (as delete_wire_leg does), so a wire ID of its own and
    the same net (a given name stays with both pieces, §128). Returns the
    second part's id, or None when (x, y) is farther than SPLIT_REACH_MM from
    the wire, or the wire is a pre-wired conductor (§141).
    """
    row = db.fetchone("SELECT sheet_id, connection_id FROM wire_segments WHERE id=?", (segment_id,))
    if row is None or is_locked_wire(segment_id):
        return None
    seg = next((s for s in get_wire_segments_for_sheet(row["sheet_id"]) if s.id == segment_id), None)
    if seg is None or len(seg.points) < 2:
        return None
    pts = seg.points
    nearest: tuple[float, int, float, float] | None = None       # distance, leg, its length, place along it
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        length = math.hypot(b.x - a.x, b.y - a.y)
        if length < 1e-9:
            continue
        t = ((x - a.x) * (b.x - a.x) + (y - a.y) * (b.y - a.y)) / length
        t = min(max(t, 0.0), length)
        off = math.hypot(a.x + (b.x - a.x) * t / length - x, a.y + (b.y - a.y) * t / length - y)
        if nearest is None or off < nearest[0] - 1e-9:
            nearest = (off, i, length, t)
    if nearest is None or nearest[0] > SPLIT_REACH_MM:
        return None
    _off, i, length, t = nearest
    a, b = pts[i], pts[i + 1]
    ux, uy = (b.x - a.x) / length, (b.y - a.y) / length
    half = min(gap / 2, length / 4)
    # Keep clear of the wire's own ends (a loose end stays a loose end, a pin end on its pin).
    lo = half + (0.0 if i > 0 else half)
    hi = length - half - (0.0 if i < len(pts) - 2 else half)
    t = max(min(t, hi), lo)                                      # half ≤ length / 4, so lo ≤ hi
    cut_a = Point(round(a.x + ux * (t - half), 6), round(a.y + uy * (t - half), 6))
    cut_b = Point(round(a.x + ux * (t + half), 6), round(a.y + uy * (t + half), 6))
    update_wire_segment_points(segment_id, pts[:i + 1] + [cut_a])
    new_conn = _copy_connection_for_part(seg.connection_id) if seg.connection_id else None
    return create_wire_segment(WireSegmentData(
        sheet_id=seg.sheet_id, connection_id=new_conn or 0, points=[cut_b] + pts[i + 1:]))


def _crossing(a: Point, b: Point, p: Point, q: Point) -> Point | None:
    """Where segment a–b crosses segment p–q, if it does."""
    d = (b.x - a.x) * (q.y - p.y) - (b.y - a.y) * (q.x - p.x)
    if abs(d) < 1e-12:
        return None                                              # parallel
    t = ((p.x - a.x) * (q.y - p.y) - (p.y - a.y) * (q.x - p.x)) / d
    u = ((p.x - a.x) * (b.y - a.y) - (p.y - a.y) * (b.x - a.x)) / d
    if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
        return Point(a.x + t * (b.x - a.x), a.y + t * (b.y - a.y))
    return None


def split_wires_along(sheet_id: int, p: Point, q: Point) -> tuple[int, list[int]]:
    """
    Split Wires Along a Line (§134): every wire on the sheet the line p–q
    crosses is split there, as Split Wire Here does — at each crossing, from
    the wire's far end back, so the first part keeps the earlier ones.
    Returns (how many wires were split, the new parts' segment ids).
    """
    split, new_ids = 0, []
    for seg in get_wire_segments_for_sheet(sheet_id):
        if seg.locked:
            continue                      # a pre-wired conductor is not cut (§141)
        pts = seg.points
        hits: list[tuple[float, Point]] = []
        along = 0.0
        for a, b in zip(pts, pts[1:]):
            at = _crossing(a, b, p, q)
            if at is not None and not any(math.hypot(at.x - h.x, at.y - h.y) < 0.01 for _d, h in hits):
                hits.append((along + math.hypot(at.x - a.x, at.y - a.y), at))   # a corner counts once
            along += math.hypot(b.x - a.x, b.y - a.y)
        done = False
        for _dist, at in sorted(hits, key=lambda h: -h[0]):
            part = split_wire_gap(seg.id, at.x, at.y)
            if part is not None:
                new_ids.append(part)
                done = True
        split += done
    return split, new_ids


def delete_wire_leg(segment_id: int, leg: int) -> int | None:
    """
    Remove one straight leg (between points leg and leg+1) of a drawn wire.

    - The only leg: the whole wire goes (delete_wire).
    - The first or last leg: the wire gets shorter; that end becomes loose.
    - A middle leg: the wire splits in two. The first part keeps the wire's
      row and connection; the second gets a new connection with the same
      wire type, design current, harness choice and terminal overrides, so
      redrawing the gap (from loose end to loose end) joins them back
      without losing anything. Pin attachments and nets follow on the next
      sync (wire_links.sync_wire_links).

    Returns the id of the new second part when the wire was split, else None.
    """
    row = db.fetchone("SELECT sheet_id FROM wire_segments WHERE id=?", (segment_id,))
    if row is None or is_locked_wire(segment_id):
        return None
    segs = {s.id: s for s in get_wire_segments_for_sheet(row["sheet_id"])}
    seg = segs.get(segment_id)
    if seg is None:
        return None
    pts = seg.points
    n_legs = len(pts) - 1
    if not 0 <= leg < n_legs:
        raise ValueError(f"wire {segment_id} has no leg {leg}")
    if n_legs == 1:
        delete_wire(segment_id)
        return None
    if leg == 0 or leg == n_legs - 1:
        update_wire_segment_points(segment_id, pts[1:] if leg == 0 else pts[:-1])
        return None

    first, second = pts[:leg + 1], pts[leg + 1:]
    update_wire_segment_points(segment_id, first)
    new_conn_id = _copy_connection_for_part(seg.connection_id) if seg.connection_id else None
    return create_wire_segment(WireSegmentData(
        sheet_id=seg.sheet_id, connection_id=new_conn_id or 0, points=second))


def extend_or_create_wire_segment(
    sheet_id: int,
    new_points: list[Point],
    snap_radius: float = 2.0,
    pin_points: list[Point] | None = None,
) -> tuple[WireSegmentData, list[int]]:
    """
    Persist a newly drawn wire polyline, extending an existing wire instead
    of creating a disconnected one when either end of the new polyline lands
    on an existing wire segment's endpoint (within snap_radius).

    Drawing a "second wire" starting from an existing wire's endpoint is,
    electrically, the same wire being extended — so it is merged into the
    existing wire_segments row rather than left as a separate one. If the
    new stroke bridges two previously separate existing segments (touches
    an endpoint on both ends), all three are merged into one.

    An end that lands on a component pin (any of pin_points) is never
    merged: it terminates the wire at that pin, and a second wire drawn to
    the same pin is a separate wire (e.g. two wires crimped in one cavity).

    Returns (resulting_segment, ids_of_segments_removed_by_merge).
    """
    existing = get_wire_segments_for_sheet(sheet_id)

    pins = pin_points or []

    def _on_pin(pt: Point) -> bool:
        return any(math.isclose(pt.x, p.x, abs_tol=0.001) and
                   math.isclose(pt.y, p.y, abs_tol=0.001) for p in pins)

    def _match(pt: Point) -> tuple[WireSegmentData, str] | None:
        if _on_pin(pt):
            return None
        for seg in existing:
            if not seg.points or seg.locked:   # a pre-wired lead is not extended (§141)
                continue
            for kind, end in (("start", seg.points[0]), ("end", seg.points[-1])):
                if (math.hypot(end.x - pt.x, end.y - pt.y) <= snap_radius
                        and not _on_pin(end)):
                    return seg, kind
        return None

    start_match = _match(new_points[0])
    end_match = _match(new_points[-1])
    if start_match and end_match and start_match[0].id == end_match[0].id:
        # Both ends landed on the same existing segment (e.g. closing a tiny
        # loop back onto itself) — only extend from one side.
        end_match = None

    merged_points = list(new_points)
    removed_ids: list[int] = []
    target_id: int | None = None
    connection_id = 0

    if start_match:
        seg, end_kind = start_match
        prefix = list(seg.points) if end_kind == "end" else list(reversed(seg.points))
        merged_points = prefix + merged_points[1:]  # shared point isn't duplicated
        target_id = seg.id
        connection_id = connection_id or seg.connection_id

    if end_match:
        seg, end_kind = end_match
        suffix = list(seg.points) if end_kind == "start" else list(reversed(seg.points))
        merged_points = merged_points[:-1] + suffix  # shared point isn't duplicated
        connection_id = connection_id or seg.connection_id
        if target_id is None:
            target_id = seg.id
        else:
            removed_ids.append(seg.id)  # bridged into target_id, this one goes away

    if target_id is not None:
        update_wire_segment_points(target_id, merged_points)
        db.execute(
            "UPDATE wire_segments SET connection_id=? WHERE id=?",
            (connection_id or None, target_id),
        )
        db.commit()
        removed_conn_ids = {
            seg.connection_id for seg in existing
            if seg.id in removed_ids and seg.connection_id
        } - {connection_id}
        for rid in removed_ids:
            delete_wire_segment(rid)
        # A wire merged into another one is gone; so is its connection,
        # unless some other segment still uses it.
        for cid in removed_conn_ids:
            db.execute(
                """
                DELETE FROM wire_connections WHERE id=?
                AND NOT EXISTS (SELECT 1 FROM wire_segments WHERE connection_id=?)
                """,
                (cid, cid),
            )
        db.commit()
        return (
            WireSegmentData(
                id=target_id, sheet_id=sheet_id, connection_id=connection_id,
                points=merged_points,
            ),
            removed_ids,
        )

    seg = WireSegmentData(sheet_id=sheet_id, connection_id=connection_id, points=merged_points)
    create_wire_segment(seg)
    return seg, []


def get_wire_segments_for_sheet(sheet_id: int) -> list[WireSegmentData]:
    rows = db.fetchall(
        """
        SELECT ws.id, ws.sheet_id, ws.connection_id, ws.points_json,
               COALESCE(n.name, '') as net_name,
               COALESCE(wc.id, 0)   as wc_id,
               COALESCE(n.id, 0)    as net_id,
               wc.owner_instance_id as owner,
               COALESCE(wc.extension, 0) as extension
        FROM wire_segments ws
        LEFT JOIN wire_connections wc ON wc.id = ws.connection_id
        LEFT JOIN nets n ON n.id = wc.net_id
        WHERE ws.sheet_id = ?
        """,
        (sheet_id,),
    )
    result = []
    for r in rows:
        pts: list[Point] = []
        try:
            raw = json.loads(r["points_json"])
            pts = [Point(p[0], p[1]) for p in raw]
        except (json.JSONDecodeError, TypeError, IndexError):
            pts = []
        result.append(
            WireSegmentData(
                id=r["id"],
                sheet_id=r["sheet_id"],
                connection_id=r["wc_id"],
                net_id=r["net_id"],
                net_name=r["net_name"],
                points=pts,
                owner_instance_id=r["owner"],
                extension=bool(r["extension"]),
            )
        )
    return result


# ═══════════════════════════════════════════════════════════════════
# NET DERIVATION
# ═══════════════════════════════════════════════════════════════════

def recompute_sheet_nets(sheet_id: int, segment_ports: dict[int, list[str]],
                         tee_joins: list[tuple[int, int]] | None = None) -> list[str]:
    """
    Re-derive which net every wire on a sheet belongs to.

    Wires are on the same net when they share a pin or a splice (several wires
    crimped into one cavity), end on pins that meet in a mated connector pair
    (§137), are joined by a T-junction, or carry sheet ports with the same net. Net labels take no part: they only show their wire's
    net (design log §126).

    A net's name: the net its sheet ports carry ('label'). Otherwise a real
    name one of its wires has — typed in Wire Properties or into a label
    ('user'), or carried by a port ('label'), kept when the port goes: every
    group of wires carrying it keeps it, since same name = same net on one
    sheet too: a wire cut in two stays one net (Cut Net Here / Separate from
    Net split it on purpose). Otherwise an automatic name one of its wires had that no other
    group took, so names stay stable, or a new one (Net1…, unique in the
    project). Nets on the sheet left with no wires are removed.

    segment_ports maps a wire_segments id to the nets carried by the sheet
    ports on that wire (worked out on the canvas); every wire with a port must
    already have a wire_connection. tee_joins lists pairs of wire_segments ids
    joined by a T-junction (one wire ending on the middle of the other); those
    are one net too, and must have connections as well.

    Returns warnings: wires joined into one net whose ports or names disagree.
    """
    rows = db.fetchall(
        """
        SELECT ws.id AS seg_id, wc.id AS conn_id, wc.net_id,
               wc.from_instance_id, wc.from_pin_id, wc.to_instance_id, wc.to_pin_id
        FROM wire_segments ws
        JOIN wire_connections wc ON wc.id = ws.connection_id
        WHERE ws.sheet_id = ?
        ORDER BY wc.id
        """,
        (sheet_id,),
    )
    from app.database.matings import pin_aliases
    joins = _Joins((r["conn_id"] for r in rows), pin_aliases())
    from app.database.splice_queries import splice_instance_ids
    splices = splice_instance_ids()
    ports_by_conn: dict[int, set[str]] = {}
    tee_keys: dict[int, list[object]] = {}
    for k, (seg_a, seg_b) in enumerate(tee_joins or []):
        tee_keys.setdefault(seg_a, []).append(("tee", k))
        tee_keys.setdefault(seg_b, []).append(("tee", k))
    for r in rows:
        cid = r["conn_id"]
        joins.ends(r, splices)
        for key in tee_keys.get(r["seg_id"], []):
            joins.key(key, cid)
        for name in segment_ports.get(r["seg_id"], []):
            ports_by_conn.setdefault(cid, set()).add(name)
            joins.key(("port", name), cid)

    groups: dict[int, list] = {}
    for r in rows:
        groups.setdefault(joins.find(r["conn_id"]), []).append(r)

    nets = {r["id"]: (r["name"], r["name_source"]) for r in db.fetchall(
        "SELECT id, name, name_source FROM nets WHERE sheet_id = ?", (sheet_id,))}
    source = {nid: src for nid, (_name, src) in nets.items()}
    warnings: list[str] = []
    claimed: set[int] = set()
    assignment: dict[int, int] = {}
    for root in sorted(groups):
        members = groups[root]
        ported = sorted(set().union(*(ports_by_conn.get(m["conn_id"], set()) for m in members)))
        given = sorted({m["net_id"] for m in members if source.get(m["net_id"]) in ("user", "label")})
        if ported:
            if len(ported) > 1:
                warnings.append(
                    f"Wires joined into one net carry different nets at their sheet ports: "
                    f"{', '.join(ported)}. Using '{ported[0]}'."
                )
            net_id = get_or_create_net(ported[0], sheet_id)
            if source.get(net_id) != "label":
                db.execute("UPDATE nets SET name_source='label' WHERE id=?", (net_id,))
                source[net_id] = "label"
        elif given:
            net_id = given[0]
            if len(given) > 1:
                names = [nets[g][0] for g in given]
                warnings.append(
                    f"Wires joined into one net had different names: {', '.join(names)}. "
                    f"Using '{names[0]}' — rename the net if that is wrong."
                )
        else:
            reusable = sorted({m["net_id"] for m in members
                               if m["net_id"] not in claimed and source.get(m["net_id"]) == "auto"})
            if reusable:
                net_id = reusable[0]
            else:
                net_id = get_or_create_net(_next_auto_net_name(sheet_id), sheet_id)
                source[net_id] = "auto"
        claimed.add(net_id)
        for m in members:
            assignment[m["conn_id"]] = net_id

    for r in rows:
        if r["net_id"] != assignment[r["conn_id"]]:
            db.execute("UPDATE wire_connections SET net_id=? WHERE id=?",
                       (assignment[r["conn_id"]], r["conn_id"]))
    db.execute(
        """
        DELETE FROM nets WHERE sheet_id = ?
        AND NOT EXISTS (SELECT 1 FROM wire_connections wc WHERE wc.net_id = nets.id)
        """,
        (sheet_id,),
    )
    db.commit()
    return warnings


# ═══════════════════════════════════════════════════════════════════
# NET LABELS
# ═══════════════════════════════════════════════════════════════════

def create_net_label(label: NetLabelData) -> int:
    lid = db.lastrowid(
        """
        INSERT INTO net_labels (sheet_id, net_name, x_mm, y_mm, rotation, text_scale, show_info)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (label.sheet_id, label.net_name, label.x, label.y, label.rotation,
         label.text_scale, 1 if label.show_info else 0),
    )
    label.id = lid
    return lid


def update_net_label(label: NetLabelData) -> None:
    db.execute(
        """
        UPDATE net_labels SET net_name=?, x_mm=?, y_mm=?, rotation=?, show_info=?
        WHERE id=?
        """,
        (label.net_name, label.x, label.y, label.rotation, 1 if label.show_info else 0, label.id),
    )
    db.commit()


LABEL_ON_WIRE_MM = 0.01      # a label's point this close to a wire's leg sits on it (wire_links._ON_PIN_TOL)


def labels_only_on(segment_ids: list[int]) -> list[int]:
    """
    The net labels that sit on these drawn wires and on no other wire running
    their way there — the ones that would be left showing "?" once the wires
    are deleted (§173). A label still on another wire along the same leg is not one.
    """
    if not segment_ids:
        return []
    marks = ",".join("?" * len(segment_ids))
    gone = db.fetchall(f"SELECT id, sheet_id, points_json FROM wire_segments WHERE id IN ({marks})",
                       tuple(segment_ids))
    out: list[int] = []
    for sheet_id in {r["sheet_id"] for r in gone}:
        mine = [json.loads(r["points_json"] or "[]") for r in gone if r["sheet_id"] == sheet_id]
        others = [json.loads(r["points_json"] or "[]") for r in db.fetchall(
            f"SELECT points_json FROM wire_segments WHERE sheet_id = ? AND id NOT IN ({marks})",
            (sheet_id, *segment_ids))]
        for lab in db.fetchall("SELECT id, x_mm, y_mm FROM net_labels WHERE sheet_id = ? "
                               "AND net_name NOT LIKE ?", (sheet_id, f"{_PORT_PREFIX}%")):
            x, y = lab["x_mm"], lab["y_mm"]
            # As the sheet sees it (wire_links.wire_under_label): a label is on a wire whose leg it
            # touches, whichever way it reads — a horizontal label on a short vertical leg too
            # (§176, MCP 14c: those were left behind showing "?").
            if any(_label_on(p, x, y) for p in mine) and not any(_label_on(p, x, y) for p in others):
                out.append(lab["id"])
    return out


def _label_on(points: list, x: float, y: float) -> bool:
    """A label at (x, y) touches a leg of these points, whichever way the leg runs (also a slanted one)."""
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        n2 = dx * dx + dy * dy
        t = 0.0 if n2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / n2))
        if math.hypot(ax + t * dx - x, ay + t * dy - y) <= LABEL_ON_WIRE_MM:
            return True
    return False


def delete_net_label(label_id: int) -> None:
    db.execute("DELETE FROM net_labels WHERE id=?", (label_id,))
    db.commit()


def get_net_labels_for_sheet(sheet_id: int) -> list[NetLabelData]:
    # Sheet ports share the net_labels table (prefixed "PORT:"); they are
    # not net labels and must not be loaded, drawn or matched as one.
    rows = db.fetchall(
        "SELECT * FROM net_labels WHERE sheet_id=? AND net_name NOT LIKE ?",
        (sheet_id, f"{_PORT_PREFIX}%"),
    )
    return [
        NetLabelData(
            id=r["id"],
            sheet_id=r["sheet_id"],
            net_name=r["net_name"],
            x=r["x_mm"],
            y=r["y_mm"],
            rotation=r["rotation"],
            text_scale=r["text_scale"],
            show_info=bool(r["show_info"]),
        )
        for r in rows
    ]


def set_annotation_text_scale(ids: list[int], scale: float | None) -> None:
    """Own text size factor for net labels / sheet ports (None: back to the sheet's)."""
    if scale is not None and not 0.1 <= scale <= 20:
        raise ValueError("A text size must be between 10 % and 2000 %.")
    marks = ",".join("?" * len(ids))
    if ids:
        db.execute(f"UPDATE net_labels SET text_scale = ? WHERE id IN ({marks})", (scale, *ids))
        db.commit()


# ═══════════════════════════════════════════════════════════════════
# SHEET PORTS  (stored in net_labels with type prefix "PORT:")
# ═══════════════════════════════════════════════════════════════════
# Sheet ports reuse the net_labels table with net_name = "PORT:<direction>:<portname>"

_PORT_PREFIX = "PORT:"


def create_sheet_port(port: SheetPortData) -> int:
    encoded = f"{_PORT_PREFIX}{port.direction}:{port.port_name}:{port.net_name}"
    lid = db.lastrowid(
        "INSERT INTO net_labels (sheet_id, net_name, x_mm, y_mm, rotation, port_shows) VALUES (?,?,?,?,?,?)",
        (port.sheet_id, encoded, port.x, port.y, port.rotation, port.shows),
    )
    port.id = lid
    return lid


def update_sheet_port(port: SheetPortData) -> None:
    encoded = f"{_PORT_PREFIX}{port.direction}:{port.port_name}:{port.net_name}"
    db.execute(
        "UPDATE net_labels SET net_name=?, x_mm=?, y_mm=?, rotation=?, port_shows=? WHERE id=?",
        (encoded, port.x, port.y, port.rotation, port.shows, port.id),
    )
    db.commit()


def delete_sheet_port(port_id: int) -> None:
    db.execute("DELETE FROM net_labels WHERE id=?", (port_id,))
    db.commit()


def matching_ports(port: SheetPortData) -> list[tuple[SheetPortData, str]]:
    """Ports with the same port name on other sheets: [(port, sheet name)], in sheet order."""
    out = []
    for r in db.fetchall("SELECT id, name FROM sheets WHERE id != ? ORDER BY order_index, id",
                         (port.sheet_id,)):
        for other in get_sheet_ports_for_sheet(r["id"]):
            if other.port_name == port.port_name:
                out.append((other, r["name"]))
    return out


def matching_ports_net(port: SheetPortData) -> str:
    """The net the matching ports on other sheets carry, if they agree on one."""
    nets = {other.net_name.strip() for other, _s in matching_ports(port)} - {""}
    return nets.pop() if len(nets) == 1 else ""


def is_automatic_net_name(name: str) -> bool:
    """Net1, Net2 …: a name the program gave, which yields to a real one (§118)."""
    return re.fullmatch(r"Net\d+", name.strip()) is not None


def carry_net_to_matching_ports(port: SheetPortData) -> list[str]:
    """
    A port has just taken a net (design log §118): matching ports on other
    sheets that carry none take it too — and, when it is a real name, those
    carrying only an automatic one (Net12). One on a wire renames that wire's
    net there (rename_net), unless the wire's net has a real name of its own:
    it keeps it (PORT_NET says the two sides differ). Returns problems.
    """
    net = port.net_name.strip()
    problems: list[str] = []
    if not net:
        return problems
    for other, sheet_name in matching_ports(port):
        theirs = other.net_name.strip()
        if theirs == net or (theirs and (is_automatic_net_name(net) or not is_automatic_net_name(theirs))):
            continue
        seg = next((sg for sg in get_wire_segments_for_sheet(other.sheet_id)
                    if _on_polyline(sg.points, other.x, other.y)), None)
        if seg is not None and not (seg.connection_id and seg.net_id):
            # A wire on no pin, with no net yet: the port names it there, as deriving
            # that sheet would (it may not be open).
            from app.database import wire_type_queries as wtq
            conn = wtq.ensure_segment_connection(seg.id)
            net_id = get_or_create_net(net, other.sheet_id)
            db.execute("UPDATE wire_connections SET net_id=? WHERE id=?", (net_id, conn.id))
            db.execute("UPDATE nets SET name_source='label' WHERE id=?", (net_id,))
            db.execute("DELETE FROM nets WHERE id=? AND NOT EXISTS "
                       "(SELECT 1 FROM wire_connections WHERE net_id=?)", (conn.net_id, conn.net_id))
            db.commit()
        elif seg is not None:
            row = db.fetchone("SELECT name_source FROM nets WHERE id = ?", (seg.net_id,))
            if row is not None and row["name_source"] != "auto" and not is_automatic_net_name(seg.net_name):
                continue
            try:
                rename_net(seg.net_id, net, join=True)   # also the ports carrying the old automatic name
            except ValueError as exc:
                problems.append(f"{sheet_name}: {exc}")
                continue
        other.net_name = net
        update_sheet_port(other)
    return problems


def get_sheet_ports_for_sheet(sheet_id: int) -> list[SheetPortData]:
    rows = db.fetchall(
        "SELECT * FROM net_labels WHERE sheet_id=? AND net_name LIKE ?",
        (sheet_id, f"{_PORT_PREFIX}%"),
    )
    result = []
    for r in rows:
        parts = r["net_name"][len(_PORT_PREFIX):].split(":", 2)
        if len(parts) < 3:
            continue
        direction, port_name, net_name = parts
        result.append(SheetPortData(
            id=r["id"],
            sheet_id=r["sheet_id"],
            port_name=port_name,
            net_name=net_name,
            direction=direction,
            x=r["x_mm"], y=r["y_mm"], rotation=r["rotation"],
            text_scale=r["text_scale"], shows=r["port_shows"] or "name",
        ))
    return result


def port_references(port: SheetPortData) -> list[tuple[str, str]]:
    """
    Where a port's matching ports are (design log §121): [("3.F8", "Power &
    Signals / F8")] — sheet number (its name if it has none) and the zone of
    the sheet frame, in the Sheet tree's order.
    """
    sheets = {r["id"]: r for r in db.fetchall(
        "SELECT id, name, number, page_width_mm, page_height_mm FROM sheets")}
    out = []
    for other, _name in matching_ports(port):
        s = sheets.get(other.sheet_id)
        if s is None:
            continue
        from app.database import company_frames as _cf
        zone = _cf.frame_of(s["page_width_mm"], s["page_height_mm"]).zone_of(other.x, other.y)
        number = (s["number"] or "").strip()
        out.append((f"{number or s['name']}.{zone}", f"{s['name']} / {zone}"))
    return out


# ═══════════════════════════════════════════════════════════════════
# SNAP HELPERS
# ═══════════════════════════════════════════════════════════════════

def find_snap_point(
    x: float,
    y: float,
    sheet_id: int,
    snap_grid: float,
    wire_snap_radius: float = 2.0,
) -> tuple[float, float, str]:
    """
    Find the best snap position for a point near (x, y).
    Returns (snapped_x, snapped_y, snap_type) where snap_type is
    'wire_endpoint', 'wire_mid', or 'grid'.
    Priority: wire endpoint > wire midpoint > grid.
    """
    best_dist = wire_snap_radius
    best_pt: tuple[float, float] | None = None
    best_type = "grid"

    segs = get_wire_segments_for_sheet(sheet_id)
    for seg in segs:
        if not seg.points:
            continue
        # Snap to endpoints
        for pt in (seg.points[0], seg.points[-1]):
            d = math.hypot(pt.x - x, pt.y - y)
            if d < best_dist:
                best_dist = d
                best_pt   = (pt.x, pt.y)
                best_type = "wire_endpoint"

    if best_pt:
        return best_pt[0], best_pt[1], best_type

    # Grid snap
    gx = round(x / snap_grid) * snap_grid
    gy = round(y / snap_grid) * snap_grid
    return gx, gy, "grid"


# ═══════════════════════════════════════════════════════════════════
# BASIC DRC
# ═══════════════════════════════════════════════════════════════════

def _on_polyline(points: list[Point], x: float, y: float, tol: float = 0.01) -> bool:
    for a, b in zip(points, points[1:]):
        dx, dy = b.x - a.x, b.y - a.y
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((x - a.x) * dx + (y - a.y) * dy) / length2))
        if math.hypot(a.x + t * dx - x, a.y + t * dy - y) <= tol:
            return True
    return False


# ═══════════════════════════════════════════════════════════════════
# WIRES JOINED THROUGH SHEET PORTS
# ═══════════════════════════════════════════════════════════════════
# A wire that continues on another sheet through matching sheet ports is
# physically the same wire, so the wires on both sides have one wire type.

def port_joined_groups() -> list[set[int]]:
    """
    Sets of wire_connection ids joined through sheet ports of the same name
    (on any sheets): the wires whose path passes through those ports'
    connection points. Only sets of two or more wires.
    """
    if db.fetchone("SELECT 1 FROM net_labels WHERE net_name LIKE ? LIMIT 1",
                   (f"{_PORT_PREFIX}%",)) is None:
        return []                      # no ports: nothing is joined (common, and cheap)
    by_name: dict[str, set[int]] = {}
    wires_by_sheet: dict[int, list[WireSegmentData]] = {}
    for r in db.fetchall("SELECT sheet_id, net_name, x_mm, y_mm FROM net_labels WHERE net_name LIKE ?",
                         (f"{_PORT_PREFIX}%",)):
        parts = r["net_name"][len(_PORT_PREFIX):].split(":", 2)
        if len(parts) < 3:
            continue
        if r["sheet_id"] not in wires_by_sheet:
            wires_by_sheet[r["sheet_id"]] = get_wire_segments_for_sheet(r["sheet_id"])
        for seg in wires_by_sheet[r["sheet_id"]]:
            if seg.connection_id and _on_polyline(seg.points, r["x_mm"], r["y_mm"]):
                by_name.setdefault(parts[1], set()).add(seg.connection_id)
    # Chain groups that share a wire (a wire between two differently named ports).
    groups: list[set[int]] = []
    for conns in by_name.values():
        merged = set(conns)
        for g in [g for g in groups if g & merged]:
            merged |= g
            groups.remove(g)
        groups.append(merged)
    return [g for g in groups if len(g) >= 2]


def _port_partners(connection_id: int) -> set[int]:
    for g in port_joined_groups():
        if connection_id in g:
            return g - {connection_id}
    return set()


def propagate_wire_type(connection_id: int) -> tuple[list[int], list[str]]:
    """
    Give the wires joined to this one through sheet ports its wire type.
    Under Strict enforcement a partner the type would put in violation is
    left as it is. Returns (changed connection ids, messages for the skipped).
    """
    from app.database import wire_type_queries as wtq
    conn = wtq.get_wire_connection(connection_id)
    if conn is None:
        return [], []
    changed, skipped = [], []
    for pid in sorted(_port_partners(connection_id)):
        partner = wtq.get_wire_connection(pid)
        if partner is None or partner.wire_type_id == conn.wire_type_id:
            continue
        violations, blocked = wtq.check_wire_type_change(partner, conn.wire_type_id)
        if blocked:
            skipped.append("; ".join(violations))
            continue
        wtq.set_wire_type(pid, conn.wire_type_id)
        changed.append(pid)
    return changed, skipped


def reconcile_port_wire_types() -> int:
    """
    Wires newly joined through ports: when exactly one wire type is used in
    a joined group, its untyped wires take it (Strict permitting). Different
    types in one group are left for DRC (PORT_WIRE_TYPE). Returns how many
    wires got a type.
    """
    from app.database import wire_type_queries as wtq
    count = 0
    for group in port_joined_groups():
        conns = [c for c in (wtq.get_wire_connection(i) for i in group) if c is not None]
        types = {c.wire_type_id for c in conns if c.wire_type_id is not None}
        if len(types) != 1:
            continue
        (type_id,) = types
        for c in conns:
            if c.wire_type_id is None and not wtq.check_wire_type_change(c, type_id)[1]:
                wtq.set_wire_type(c.id, type_id)
                count += 1
    return count


def _port_drc(sheet_id: int) -> list[DrcViolation]:
    """
    Sheet ports join nets across sheets by name. Flags a port that sits on
    no wire, one with no port of the same name on another sheet, and
    same-named ports that name different nets.
    """
    out: list[DrcViolation] = []
    ports = get_sheet_ports_for_sheet(sheet_id)
    if not ports:
        return out
    wires = [seg.points for seg in get_wire_segments_for_sheet(sheet_id) if seg.points]
    groups = port_joined_groups()
    wire_types = {r["id"]: r["wire_type_id"] for r in db.fetchall("SELECT id, wire_type_id FROM wire_connections")}
    type_names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM components WHERE component_type='wire'")}
    others: dict[str, list[tuple[str, str]]] = {}   # port name → [(sheet name, net name)]
    for r in db.fetchall(
        "SELECT nl.net_name, s.name AS sheet_name FROM net_labels nl JOIN sheets s ON s.id = nl.sheet_id "
        "WHERE nl.sheet_id != ? AND nl.net_name LIKE ?", (sheet_id, f"{_PORT_PREFIX}%"),
    ):
        parts = r["net_name"][len(_PORT_PREFIX):].split(":", 2)
        if len(parts) == 3:
            others.setdefault(parts[1], []).append((r["sheet_name"], parts[2].strip()))
    for p in ports:

        def flag(rule: str, severity: str, message: str, p=p) -> None:
            out.append(DrcViolation(rule=rule, severity=severity, message=message,
                                    sheet_id=sheet_id, x=p.x, y=p.y))
        net = p.net_name.strip()
        if not any(_on_polyline(pts, p.x, p.y) for pts in wires):
            flag("PORT_OPEN", "warning", f"Sheet port {p.port_name} is not on a wire.")
        matches = others.get(p.port_name, [])
        if not matches:
            flag("PORT_UNMATCHED", "warning",
                 f"Sheet port {p.port_name} has no port of the same name on another sheet.")
        for sheet_name, other_net in matches:
            if net and other_net and other_net != net:   # a port on no wire may carry none yet
                flag("PORT_NET", "error",
                     f"Sheet port {p.port_name} names net {net} here but {other_net} on "
                     f"{sheet_name}; matching ports must name the same net.")
        here = {seg.connection_id for seg in get_wire_segments_for_sheet(sheet_id)
                if seg.connection_id and _on_polyline(seg.points, p.x, p.y)}
        for group in groups:
            if group & here:
                names = sorted({type_names.get(t, "?") for t in
                                (wire_types.get(c) for c in group) if t is not None})
                if len(names) > 1:
                    flag("PORT_WIRE_TYPE", "warning",
                         f"Sheet port {p.port_name}: the wires it joins across sheets are one wire "
                         f"but have different wire types ({', '.join(names)}).")
    return out


def _tee_drc(sheet_id: int) -> list[DrcViolation]:
    """
    T-junctions join wires in the schematic only (a junction dot is not a
    splice): one warning per junction, pointing to Replace with Splice. A
    loose wire end lying on the middle of another wire WITHOUT a junction is
    not connected to it — also a warning, as that is usually a mistake.
    """
    out: list[DrcViolation] = []
    for _jid, x, y in get_junctions(sheet_id):
        out.append(DrcViolation(
            rule="TEE", severity="warning",
            message=f"T-junction at ({x:g}, {y:g}) joins the wires in the schematic only — the "
                    "harness needs a splice there (right-click the dot → Replace with Splice).",
            sheet_id=sheet_id, x=x, y=y))
    junctions = [(x, y) for _jid, x, y in get_junctions(sheet_id)]
    segs = [sg for sg in get_wire_segments_for_sheet(sheet_id) if len(sg.points) >= 2]
    on_pin: dict[int, tuple[bool, bool]] = {}
    for sg in segs:
        row = db.fetchone("SELECT from_pin_id, to_pin_id FROM wire_connections WHERE id = ?",
                          (sg.connection_id,)) if sg.connection_id else None
        on_pin[sg.id] = ((row["from_pin_id"] is not None, row["to_pin_id"] is not None)
                         if row else (False, False))
    for sg in segs:
        for end, pinned in ((sg.points[0], on_pin[sg.id][0]), (sg.points[-1], on_pin[sg.id][1])):
            if pinned or any(math.hypot(jx - end.x, jy - end.y) <= 0.01 for jx, jy in junctions):
                continue
            for other in segs:
                if other.id == sg.id or any(
                        math.hypot(e.x - end.x, e.y - end.y) <= 0.01
                        for e in (other.points[0], other.points[-1])):
                    continue
                if _on_polyline(other.points, end.x, end.y):
                    out.append(DrcViolation(
                        rule="WIRE_ON_WIRE", severity="warning",
                        message=f"Net {sg.net_name or '?'}: a wire end at ({end.x:g}, {end.y:g}) lies on "
                                "another wire without a junction — they are not connected.",
                        sheet_id=sheet_id, x=end.x, y=end.y))
                    break
    return out


def _duplicate_id_drc(sheet_id: int) -> list[DrcViolation]:
    """
    Two wires (or cables) of one harness with the same ID (WIRE_ID_DUPLICATE /
    CABLE_ID_DUPLICATE, design log §111) — e.g. a wire moved into a harness
    that already uses its ID. Reported on the sheets those wires are on.
    """
    from app.database import cable_queries as cabq
    from app.database.wire_type_queries import _end_labels
    from app.database.wires import duplicate_ids
    here = {r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE sheet_id = ?", (sheet_id,))}
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    ends = _end_labels()
    by_number: dict[int, list] = {}
    for r in db.fetchall("SELECT * FROM wire_connections"):
        by_number.setdefault(r["wire_number"], []).append(r)
    out = []
    for (hid, label), wire_numbers in duplicate_ids().items():
        rows = [r for n in wire_numbers for r in by_number.get(n, [])[:1]]
        if not any(r["id"] in here for n in wire_numbers for r in by_number.get(n, [])):
            continue
        where = names.get(hid, "?") if hid is not None else "no harness"
        which = "; ".join(f"{ends.get((r['from_instance_id'], r['from_pin_id']), '—')} → "
                          f"{ends.get((r['to_instance_id'], r['to_pin_id']), '—')}" for r in rows)
        out.append(DrcViolation(
            rule="WIRE_ID_DUPLICATE", severity="warning",
            message=f"{len(wire_numbers)} wires in {where} are called {label} ({which}) — "
                    "rename one (Wire Properties, or Device Tree → Rename Wires…).", sheet_id=sheet_id))
    cables = {c.id: c for c in cabq.get_cables()}
    for (hid, label), cable_ids in cabq.duplicate_cable_ids().items():
        if not any(cid in here for c in cable_ids for ids in cables[c].assigned.values() for cid in ids):
            continue
        where = names.get(hid, "?") if hid is not None else "no harness"
        out.append(DrcViolation(
            rule="CABLE_ID_DUPLICATE", severity="warning",
            message=f"{len(cable_ids)} cables in {where} are called {label} — rename one "
                    "(Device Tree → Rename Cables…).", sheet_id=sheet_id))
    return out


def _cable_drc(sheet_id: int) -> list[DrcViolation]:
    """A cable's conductors on this sheet in more than one harness (CABLE_HARNESS): it is one part."""
    from app.database import cable_queries as cabq
    out = []
    here = {r["id"] for r in db.fetchall("SELECT id FROM wire_connections WHERE sheet_id = ?", (sheet_id,))}
    names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM harnesses")}
    for cable in cabq.get_cables():
        if not any(cid in here for ids in cable.assigned.values() for cid in ids):
            continue
        harnesses = cabq.cable_harnesses(cable)
        if len(harnesses) > 1:
            out.append(DrcViolation(
                rule="CABLE_HARNESS", severity="warning",
                message=f"Cable {cable.label} ({cable.type_name}) has conductors in "
                        + " and ".join(sorted(names.get(h, "?") for h in harnesses))
                        + " — a cable belongs to one harness.", sheet_id=sheet_id))
    return out


def _not_in_harness_drc(sheet_id: int) -> list[DrcViolation]:
    """
    Wires and connectors / splices on this logical sheet in no harness (design
    log §105): one warning listing them, so nothing is missing from the
    harness BOMs. A wire whose ends are in different harnesses is reported by
    the HARNESS rule instead.
    """
    from app.database import wire_type_queries as wtq
    from app.database.wires import ensure_wire_numbers, qualified_label
    numbers = ensure_wire_numbers()
    wires: list[str] = []
    first: tuple[float, float] | None = None
    for r in db.fetchall(
        "SELECT wc.id, (SELECT points_json FROM wire_segments ws WHERE ws.connection_id = wc.id "
        "ORDER BY ws.id LIMIT 1) AS points_json FROM wire_connections wc WHERE wc.sheet_id = ? ORDER BY wc.id",
        (sheet_id,)):
        conn = wtq.get_wire_connection(r["id"])
        if conn is None or wtq.effective_harness(conn) is not None:
            continue
        if len(wtq.auto_harness(conn)[1]) > 1:
            continue                     # ends in different harnesses: the HARNESS rule
        label = qualified_label(numbers.get(conn.id)) or f"wire {conn.id}"
        if label not in wires:
            wires.append(label)
        if first is None:
            try:
                first = tuple(json.loads(r["points_json"])[0])  # type: ignore[assignment]
            except (TypeError, ValueError, IndexError):
                pass
    parts = [r for r in db.fetchall(
        "SELECT ci.designation, p.x_mm, p.y_mm FROM placements p "
        "JOIN component_instances ci ON ci.id = p.instance_id JOIN components c ON c.id = ci.component_id "
        "WHERE p.sheet_id = ? AND ci.harness_id IS NULL AND c.component_type IN ('connector', 'splice') "
        "AND ci.parent_instance_id IS NULL "        # a device's own connectors belong to it (§176, MCP 12c)
        "ORDER BY ci.designation", (sheet_id,))]
    if not wires and not parts:
        return []
    said = []
    if wires:
        shown = ", ".join(sorted(wires)[:8]) + (", …" if len(wires) > 8 else "")
        said.append(f"{len(wires)} wire{'s' if len(wires) != 1 else ''} ({shown})")
    if parts:
        names = [r["designation"] or "?" for r in parts]
        shown = ", ".join(names[:8]) + (", …" if len(names) > 8 else "")
        said.append(f"{len(names)} connector{'s' if len(names) != 1 else ''} / splice{'s' if len(names) != 1 else ''} ({shown})")
    x, y = first if first is not None else ((parts[0]["x_mm"], parts[0]["y_mm"]) if parts else (None, None))
    return [DrcViolation(
        rule="NOT_IN_HARNESS", severity="warning",
        message=" and ".join(said) + " in no harness — not counted in any harness BOM. Assign a harness "
                "(Properties, or Wire Properties → Harness).",
        sheet_id=sheet_id, x=x, y=y)]


def run_basic_drc(sheet_id: int) -> list[DrcViolation]:
    """
    Run a fast set of basic design rule checks for a sheet.
    Returns a list of DrcViolation objects.
    Checks:
      - Duplicate sheet port names
      - Wire violations (Phase 5): terminal / Terminal Group / current
        capacity problems, as warnings in 'warn' enforcement mode and errors
        in 'strict' mode; skipped when enforcement is 'off'
    """
    from app.database import wire_type_queries as wtq

    sheet = db.fetchone("SELECT sheet_type FROM sheets WHERE id = ?", (sheet_id,))
    if sheet and sheet["sheet_type"] == "harness":
        from app.database.harness_queries import harness_drc
        return harness_drc(sheet_id) + _sheet_number_drc(sheet_id)

    violations: list[DrcViolation] = []

    mode = wtq.get_wire_enforcement_mode()
    if mode != "off":
        rows = db.fetchall(
            """
            SELECT wc.id, n.name AS net_name,
                   (SELECT points_json FROM wire_segments ws
                    WHERE ws.connection_id = wc.id ORDER BY ws.id LIMIT 1) AS points_json
            FROM wire_connections wc JOIN nets n ON n.id = wc.net_id
            WHERE wc.sheet_id = ?
            ORDER BY n.name, wc.id
            """,
            (sheet_id,),
        )
        for r in rows:
            conn = wtq.get_wire_connection(r["id"])
            if conn is None:
                continue
            x = y = None
            try:
                x, y = json.loads(r["points_json"])[0]
            except (TypeError, ValueError, IndexError):
                pass
            for msg in wtq.get_connection_violations(conn):
                violations.append(DrcViolation(
                    rule="WIRE",
                    severity="error" if mode == "strict" else "warning",
                    message=f"Net {r['net_name']}: {msg}.",
                    sheet_id=sheet_id, x=x, y=y,
                ))
    # One wire, one harness — independent of the enforcement mode.
    for r in db.fetchall(
        """
        SELECT wc.id, n.name AS net_name,
               (SELECT points_json FROM wire_segments ws
                WHERE ws.connection_id = wc.id ORDER BY ws.id LIMIT 1) AS points_json
        FROM wire_connections wc JOIN nets n ON n.id = wc.net_id
        WHERE wc.sheet_id = ?
        ORDER BY n.name, wc.id
        """,
        (sheet_id,),
    ):
        conn = wtq.get_wire_connection(r["id"])
        msg = wtq.harness_conflict_message(conn) if conn is not None else ""
        if msg:
            x = y = None
            try:
                x, y = json.loads(r["points_json"])[0]
            except (TypeError, ValueError, IndexError):
                pass
            violations.append(DrcViolation(
                rule="HARNESS", severity="warning",
                message=f"Net {r['net_name']}: wire {msg}.",
                sheet_id=sheet_id, x=x, y=y,
            ))

    violations.extend(_not_in_harness_drc(sheet_id))
    violations.extend(_cable_drc(sheet_id))
    violations.extend(_duplicate_id_drc(sheet_id))

    # Splices: rating exceeded (errors), BOM class not determinable (warning).
    from app.database.splice_queries import splice_drc
    violations.extend(splice_drc(sheet_id))
    # HV and LV wires on the wrong kind of connector; HV connectors without a table (§131).
    from app.database.hv_assembly import hv_drc
    violations.extend(hv_drc(sheet_id))
    # Busbars: current per hole, ring terminals and their size (§136–137).
    from app.database.busbars import busbar_drc
    violations.extend(busbar_drc(sheet_id))
    # Connectors snapped together that the library does not list for each other (§137).
    from app.database.matings import device_pin_wired_drc, mating_drc
    violations.extend(mating_drc(sheet_id))
    violations.extend(device_pin_wired_drc(sheet_id))   # a wire into a device's own connector (§146)
    from app.database.contacts import loose_contact_drc
    violations.extend(loose_contact_drc(sheet_id))       # a test contact on no pin (§169)
    from app.database.lead_fitting import not_in_library_drc
    violations.extend(not_in_library_drc(sheet_id))     # assembly made on the sheet, extension lengths (§145)

    violations.extend(_port_drc(sheet_id))
    violations.extend(_tee_drc(sheet_id))
    # Wires on top of each other against the rule; wires between the same two pins.
    from app.database.wire_rule_queries import overlap_drc
    violations.extend(overlap_drc(sheet_id))

    # Check for duplicate sheet port names
    ports = get_sheet_ports_for_sheet(sheet_id)
    seen_ports: dict[str, int] = {}
    for p in ports:
        key = p.port_name.upper()
        if key in seen_ports:
            violations.append(DrcViolation(
                rule="DUP_PORT",
                severity="error",
                message=f"Duplicate sheet port name '{p.port_name}' on this sheet.",
                sheet_id=sheet_id,
                x=p.x, y=p.y,
            ))
        else:
            seen_ports[key] = p.id

    return violations + _sheet_number_drc(sheet_id)


def _sheet_number_drc(sheet_id: int) -> list[DrcViolation]:
    """
    SHEET_NUMBER_DUPLICATE (§120): another sheet has this sheet's number
    (typing one is refused; this catches files put together otherwise).
    Ports' zone references would be ambiguous. Also TITLE_BLOCK (§159), for
    every kind of sheet: something lies under the sheet's title block.
    """
    return _title_block_drc(sheet_id) + _sheet_number_duplicates(sheet_id)


def _title_block_drc(sheet_id: int) -> list[DrcViolation]:
    from app.database.title_block import under_block
    under = under_block(sheet_id)
    if not under:
        return []
    return [DrcViolation(
        rule="TITLE_BLOCK", severity="warning", sheet_id=sheet_id,
        message=f"{', '.join(under[:6])}{' …' if len(under) > 6 else ''} "
                f"lie{'s' if len(under) == 1 else ''} under the title block — move "
                f"{'it' if len(under) == 1 else 'them'} clear of it, or switch the title block off "
                "(Sheet → Title Block…).")]


def _sheet_number_duplicates(sheet_id: int) -> list[DrcViolation]:
    from app.database.sheet_numbers import duplicate_sheet_numbers, sheet_numbers
    numbers = sheet_numbers()
    mine = numbers.get(sheet_id, "")
    for sids in duplicate_sheet_numbers().values():
        if sheet_id in sids:
            names = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM sheets")}
            others = ", ".join(f"'{names.get(s, '?')}'" for s in sids if s != sheet_id)
            return [DrcViolation(
                rule="SHEET_NUMBER_DUPLICATE", severity="warning", sheet_id=sheet_id,
                message=f"Sheet number {mine} is also used by {others} — port zone references "
                        "would be ambiguous. Give each sheet its own number (Sheet tree → right-click).")]
    return []
