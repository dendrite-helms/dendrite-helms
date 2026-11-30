# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — editing nets from the Properties panel (design log §138).

The pins of selected items with their nets, and selected wires with
theirs, so nets can be renamed there (rename_net / rename_net_asking: a
name another net has asks "connect?" first, §126); and putting several
wires on one net at once (join_nets, "Same Net for All…").
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.database.connection import db


@dataclass
class PinNet:
    instance_id: int
    designation: str
    pin_id: int
    pin_number: str
    pin_name: str
    net_id: int | None = None
    net_name: str = ""
    wires: list[str] = field(default_factory=list)
    through: str = ""          # mated, no wire here: the counterpart pin it takes its net from ("X53:1")


@dataclass
class WireNet:
    segment_id: int
    connection_id: int | None
    wire: str
    net_id: int | None
    net_name: str
    from_text: str
    to_text: str


def _end_text(instance_id: int | None, pin_id: int | None) -> str:
    """'X10:1', or '—' for a loose end."""
    if instance_id is None or pin_id is None:
        return "—"
    row = db.fetchone("SELECT ci.designation, p.pin_number FROM component_instances ci, pins p "
                      "WHERE ci.id = ? AND p.id = ?", (instance_id, pin_id))
    return f"{row['designation'] or '?'}:{row['pin_number']}" if row else "—"


def _connections_at(instance_id: int, pin_id: int) -> list:
    return db.fetchall(
        """
        SELECT wc.id, wc.net_id, n.name, n.sheet_id FROM wire_connections wc
        LEFT JOIN nets n ON n.id = wc.net_id
        WHERE (wc.from_instance_id = ? AND wc.from_pin_id = ?) OR (wc.to_instance_id = ? AND wc.to_pin_id = ?)
        ORDER BY wc.id
        """, (instance_id, pin_id, instance_id, pin_id))


def _pins_of(instance_id: int) -> list:
    """The item's pins: a splice's own ports, else its component's pins, in pin order."""
    row = db.fetchone("SELECT ci.component_id, c.component_type FROM component_instances ci "
                      "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    if row is None:
        return []
    if row["component_type"] == "splice":
        from app.database.splice_queries import get_ports
        return get_ports(instance_id)
    from app.database.component_queries import get_pins
    return get_pins(row["component_id"])


def pin_nets(instance_ids: list[int], sheet_id: int | None = None) -> list[PinNet]:
    """
    Every pin of these items (by designation, X2 before X10) with its net — the net of its wires on this
    sheet when it has wires here, else on another sheet; a mated pin with no
    wire takes its counterpart's (§137), a pin with a test contact on it the
    contact's (§176). No wire, no net.
    """
    from app.database import matings as mq
    from app.database.wires import ensure_wire_numbers, wire_label
    import re
    numbers = ensure_wire_numbers()
    out: list[PinNet] = []
    from app.database.contacts import linked_pins
    contact_on = {(ti, tp): (ci, cp) for ci, cp, ti, tp in linked_pins()}   # a test contact on the pin (§169, §176)

    def natural(iid: int):
        r = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (iid,))
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", (r["designation"] if r else "") or "")]
    for iid in sorted(dict.fromkeys(instance_ids), key=natural):
        drow = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (iid,))
        if drow is None:
            continue
        partner = mq.counterpart(iid)
        partner_pins = {num: pb for num, _pa, pb in mq.pin_pairs(iid, partner)} if partner else {}
        for pin in _pins_of(iid):
            row = PinNet(iid, drow["designation"] or "?", pin.id, pin.pin_number, pin.pin_name)
            conns = _connections_at(iid, pin.id)
            if not conns and partner is not None and pin.pin_number in partner_pins:
                conns = _connections_at(partner, partner_pins[pin.pin_number])
                if conns:
                    pdes = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (partner,))
                    row.through = f"{pdes['designation'] if pdes else '?'}:{pin.pin_number}"
            if not conns and (iid, pin.id) in contact_on:      # its wires start at the test contact on it
                ci, cp = contact_on[(iid, pin.id)]
                conns = _connections_at(ci, cp)
                if conns:
                    cdes = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (ci,))
                    row.through = cdes["designation"] if cdes else "?"
            named = [c for c in conns if c["net_id"] is not None]
            here = [c for c in named if c["sheet_id"] == sheet_id] or named
            if here:
                row.net_id, row.net_name = here[0]["net_id"], here[0]["name"] or ""
            if not row.through:
                row.wires = list(dict.fromkeys(lbl for c in conns if (lbl := wire_label(numbers.get(c["id"])))))
            out.append(row)
    return out


def wire_nets(segment_ids: list[int]) -> list[WireNet]:
    """The selected wires (wire_segments ids) with their IDs, nets and ends, in wire ID order."""
    from app.database.wires import ensure_wire_numbers, wire_label
    numbers = ensure_wire_numbers()
    out = []
    for sid in segment_ids:
        r = db.fetchone(
            """
            SELECT ws.id, ws.connection_id, wc.net_id, n.name, wc.from_instance_id, wc.from_pin_id,
                   wc.to_instance_id, wc.to_pin_id
            FROM wire_segments ws LEFT JOIN wire_connections wc ON wc.id = ws.connection_id
            LEFT JOIN nets n ON n.id = wc.net_id WHERE ws.id = ?
            """, (sid,))
        if r is None:
            continue
        cid = r["connection_id"]
        out.append(WireNet(
            segment_id=sid, connection_id=cid, wire=wire_label(numbers.get(cid)) if cid else "",
            net_id=r["net_id"], net_name=r["name"] or "",
            from_text=_end_text(r["from_instance_id"], r["from_pin_id"]),
            to_text=_end_text(r["to_instance_id"], r["to_pin_id"])))
    return sorted(out, key=lambda w: (w.wire == "", w.wire, w.segment_id))


def join_nets(net_ids: list[int], name: str) -> None:
    """
    Same Net for All…: every one of these nets takes the name, so they are
    one net (joining any other net that has it). Asked about first by the caller.
    """
    from app.database import net_queries as nq
    name = name.strip()
    if not name:
        raise ValueError("The net name cannot be empty.")
    for nid in dict.fromkeys(net_ids):
        if db.fetchone("SELECT 1 FROM nets WHERE id = ?", (nid,)) is None:
            continue                       # joined already, with an earlier one
        nq.rename_net(nid, name, join=True)


def nets_to_join(net_ids: list[int], name: str) -> tuple[list[str], str]:
    """
    What join_nets would join: (the names of these nets that change, the
    sheets where another net already has the name — "sheets 2 and 5", or "").
    """
    from app.database import net_queries as nq
    ids = list(dict.fromkeys(net_ids))
    name = name.strip()
    names = [r["name"] for r in (db.fetchone("SELECT name FROM nets WHERE id = ?", (i,)) for i in ids) if r]
    changing = sorted({n for n in names if n != name})
    marks = ",".join("?" * len(ids)) or "NULL"
    others = db.fetchall(f"SELECT DISTINCT sheet_id FROM nets n WHERE name = ? AND id NOT IN ({marks}) AND EXISTS "
                         "(SELECT 1 FROM wire_connections wc WHERE wc.net_id = n.id)", (name, *ids))
    return changing, nq.sheets_text([r["sheet_id"] for r in others]) if others else ""


def separate_from_net(connection_id: int) -> tuple[str, str, int]:
    """
    Separate from Net (§126; shared by the wire's right-click menu and the
    AI's operation, §152): the wire's piece of a net that lies in several
    pieces — joined only by their name — gets a new automatic name of its
    own. Returns (old name, new name, wires in the piece). ValueError: the
    net is one piece, or the piece continues through a sheet port.
    """
    from app.database import net_queries as nq
    row = db.fetchone("SELECT wc.net_id, n.name, n.sheet_id FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
                      "WHERE wc.id = ?", (connection_id,))
    if row is None or row["sheet_id"] is None:
        raise ValueError("this wire has no net of its own sheet to separate from.")
    net_id, name, sheet_id = row["net_id"], row["name"], row["sheet_id"]
    pieces = nq.net_pieces(net_id)
    piece = next((p for p in pieces if connection_id in p), {connection_id})
    if len(pieces) < 2:
        raise ValueError(f"{name} is one piece: nothing to separate. To give it another name, rename the net.")
    marks = ",".join("?" * len(piece))
    sheets = {r["sheet_id"] for r in db.fetchall(
        f"SELECT DISTINCT n.sheet_id FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
        f"WHERE wc.id IN ({marks})", tuple(piece))}
    segments = nq.get_wire_segments_for_sheet(sheet_id)
    ports = [pt for pt in nq.get_sheet_ports_for_sheet(sheet_id)
             if pt.net_name.strip() == name and any(
                 sg.connection_id in piece and nq._on_polyline(sg.points, pt.x, pt.y) for sg in segments)]
    if len(sheets) > 1 or any(nq.matching_ports(pt) for pt in ports):
        raise ValueError(f"this piece of {name} continues through a sheet port: give the port another net "
                         "(Edit Port…), or separate it on the other sheet too.")
    for pt in ports:                  # a port of its own would name it back: it takes the new net
        pt.net_name = ""
        nq.update_sheet_port(pt)
    new = nq.give_new_automatic_net(sheet_id, piece)
    return name, new, len(piece)
