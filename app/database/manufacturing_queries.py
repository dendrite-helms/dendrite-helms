# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a harness's manufacturing data (Phase 7c, design log §105):
the worksheets of its Manufacturing workbook besides the Wire List and the
Segment report (report_queries).

Connector pin table   every cavity of the harness's connectors: wire, net,
                      mm², colour, terminal, seal, far end; empty cavities
                      with their cavity plug.
Unconnected pins      cavities without a wire.
Unassigned            what still has to be decided: wires without a type,
                      wire ends without a terminal, seals that cannot be
                      chosen, connectors not on the harness sheet or not
                      placed at all.
Connections           the harness's nets and every pin on them (any sheet).
Design rules          the design rule findings concerning the harness.

Everything covers only the given harness. No Qt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.database.connection import db


@dataclass
class PinRow:
    connector: str
    part: str
    cavity: str
    pin_name: str
    wire: str = ""
    cable: str = ""           # "C001 / 2 BU" for a cable's conductor
    net: str = ""
    cross_section: str = ""
    colour: str = ""
    wire_type: str = ""
    terminal: str = ""
    seal: str = ""
    to: str = ""
    length: str = ""
    note: str = ""
    warn: bool = False
    contact: bool = False     # a test contact's row (§176): its terminal is the pin chosen for it, if any


@dataclass
class IssueRow:
    kind: str
    item: str
    detail: str = ""


@dataclass
class ConnectionRow:
    net: str
    pins: list[str] = field(default_factory=list)
    wires: list[str] = field(default_factory=list)
    sheets: list[str] = field(default_factory=list)


@dataclass
class FindingRow:
    severity: str
    rule: str
    sheet: str
    message: str


def _connectors(harness_id: int) -> list[dict]:
    """
    The harness's connectors (not splices, not devices), by designation — and its
    test contacts (§176: a special kind of connector), each with "contact": True.
    """
    return [dict(r) | {"contact": r["component_type"] == "test_contact"} for r in db.fetchall(
        "SELECT ci.id, ci.designation, ci.component_id, c.name, c.part_number, c.component_type "
        "FROM component_instances ci JOIN components c ON c.id = ci.component_id WHERE ci.harness_id = ? "
        "AND (c.component_type = 'connector' OR (c.component_type = 'test_contact' AND ci.part_role = 'contact')) "
        "ORDER BY ci.designation", (harness_id,))]


def _groups() -> tuple[dict[int, list[tuple[float, float, str]]], dict[int, str]]:
    """terminal group id → seals [(min Ø, max Ø, part)], and → cavity plug part."""
    seals: dict[int, list[tuple[float, float, str]]] = {}
    for r in db.fetchall("SELECT group_id, min_wire_diameter_mm, max_wire_diameter_mm, seal_part_number "
                         "FROM terminal_group_seals ORDER BY min_wire_diameter_mm"):
        seals.setdefault(r["group_id"], []).append(
            (r["min_wire_diameter_mm"], r["max_wire_diameter_mm"], r["seal_part_number"]))
    plugs = {r["id"]: r["cavity_plug_part_num"] for r in db.fetchall(
        "SELECT id, cavity_plug_part_num FROM terminal_groups") if r["cavity_plug_part_num"]}
    return seals, plugs


def pin_table(harness_id: int) -> list[PinRow]:
    """Every cavity of the harness's connectors, a row per wire on it (like the wiring tables)."""
    from app.database import harness_queries as hq
    from app.database.wiring_table_queries import wiring_rows
    routes = hq.compute_routes(harness_id)
    seals, plugs = _groups()
    from app.database import cable_queries as cabq
    in_cable = cabq.conductor_map()
    cables = {c.id: c for c in cabq.get_cables()}
    group_of = {(r["component_id"], r["pin_number"]): r["terminal_group_id"] for r in db.fetchall(
        "SELECT component_id, pin_number, terminal_group_id FROM pins WHERE instance_id IS NULL")}
    out: list[PinRow] = []
    from app.database import contacts as tc
    for c in _connectors(harness_id):
        part = c["part_number"] or c["name"]
        cavity = ""
        for w in wiring_rows(c["id"], routes):
            cavity = w.cavity or cavity
            group = group_of.get((c["component_id"], cavity))
            row = PinRow(connector=c["designation"] or "?", part=part, cavity=cavity, pin_name=w.pin_name,
                         contact=c["contact"])
            if c["contact"]:                 # a test contact (§176): where it sits, its chosen pin as terminal
                on = tc.where_on(c["id"])
                row.pin_name = f"on {on}" if on else "on no pin"
                pin, _show = tc.pin_of(c["id"])
                row.terminal = tc.pin_words(pin)
                if not w.used:
                    row.note = "no wire"
                    out.append(row)
                    continue
                cells = w.cells
                row.wire, row.net = cells.get("wire", ""), cells.get("net", "")
                row.cross_section, row.colour = cells.get("cross_section", ""), cells.get("colour", "")
                row.wire_type = cells.get("wire_type", "")
                device, pin_no = cells.get("target_device", "—"), cells.get("target_pin", "—")
                row.to = "not connected" if device in ("", "—") else f"{device}:{pin_no}"
                row.length = cells.get("length", "")
                notes = ["no wire type"] if not row.wire_type else []
                if w.verify:
                    notes.append("length: default — verify")
                row.note, row.warn = "; ".join(notes), bool(notes)
                out.append(row)
                continue
            if not w.used:
                plug = plugs.get(group) if group else None
                row.note = f"empty — cavity plug {plug}" if plug else "empty"
                out.append(row)
                continue
            cells = w.cells
            row.wire, row.net = cells.get("wire", ""), cells.get("net", "")
            found = in_cable.get(int(cells.get("_connection") or 0))
            cable = cables.get(found[0]) if found else None
            if cable is not None and found is not None:
                row.cable = f"{cable.label} / {cabq.conductor_label(cable, found[1])}"
            row.cross_section, row.colour = cells.get("cross_section", ""), cells.get("colour", "")
            row.wire_type, row.terminal = cells.get("wire_type", ""), cells.get("terminal", "")
            device, pin_no = cells.get("target_device", "—"), cells.get("target_pin", "—")
            row.to = "not connected" if device in ("", "—") else f"{device}:{pin_no}"
            row.length = cells.get("length", "")
            notes = []
            if not row.wire_type:
                notes.append("no wire type")
            if not row.terminal:
                notes.append("no terminal")
            if group in seals:
                try:
                    od = float(cells.get("_od") or 0)
                except ValueError:
                    od = 0.0
                fit = next((pn for lo, hi, pn in seals[group] if lo <= od <= hi), None) if od > 0 else None
                row.seal = fit or ""
                if od <= 0:
                    notes.append("seal: wire diameter missing")
                elif fit is None:
                    notes.append(f"no seal for Ø {od:g} mm")
            if w.verify:
                notes.append("length: default — verify")
            row.note = "; ".join(notes)
            row.warn = bool(notes)
            out.append(row)
    return out


def unconnected_pins(harness_id: int) -> list[PinRow]:
    return [r for r in pin_table(harness_id) if not r.wire]


def unassigned(harness_id: int) -> list[IssueRow]:
    """What is still to be decided for this harness."""
    from app.database import harness_queries as hq
    from app.database import report_queries as rq
    out: list[IssueRow] = []
    for w in rq.wire_list(harness_id):
        if not w.wire_type:
            out.append(IssueRow("Wire without a wire type", w.wire_id, f"{w.from_end} → {w.to_end}, net {w.net}"))
    for r in pin_table(harness_id):
        if r.wire and not r.terminal and not r.contact:     # a test contact needs no pin (§176)
            out.append(IssueRow("Wire end without a terminal", f"{r.connector}:{r.cavity}", f"{r.wire}, net {r.net}"))
        if r.wire and "seal" in r.note:
            out.append(IssueRow("Seal cannot be chosen", f"{r.connector}:{r.cavity}",
                                next(n for n in r.note.split("; ") if "seal" in n)))
    sheet_id = hq.harness_sheet_id(harness_id)
    on_sheet = {n.instance_id for n in hq.get_nodes(sheet_id) if n.instance_id} if sheet_id else set()
    for r in db.fetchall(
        "SELECT ci.id, ci.designation, c.component_type, "
        "(SELECT COUNT(*) FROM placements p WHERE p.instance_id = ci.id) AS placed "
        "FROM component_instances ci JOIN components c ON c.id = ci.component_id "
        "WHERE ci.harness_id = ? AND c.component_type IN ('connector', 'splice') ORDER BY ci.designation",
        (harness_id,)):
        if not r["placed"] and r["id"] not in on_sheet:
            out.append(IssueRow("Not placed on any sheet", r["designation"] or "?", r["component_type"]))
        elif r["component_type"] == "connector" and sheet_id and r["id"] not in on_sheet:
            out.append(IssueRow("Not on the harness sheet", r["designation"] or "?", "no route lengths for its wires"))
    return out


def connections(harness_id: int) -> list[ConnectionRow]:
    """The nets of the harness's wires, each with every pin on it on any sheet."""
    from app.database import report_queries as rq
    from app.database.wire_type_queries import get_net_wire_list
    names_by_sheet = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM sheets")}
    ours = {w.connection_id: w.wire_id for w in rq.wire_list(harness_id)}
    from app.database.wires import physical_wire_of
    part_of: dict[int, str] = {}
    for cid, label in ours.items():
        for c in physical_wire_of(cid) or []:
            part_of[c.id] = label
        part_of[cid] = label
    merged: dict[object, ConnectionRow] = {}
    for net in get_net_wire_list():
        key: object = net["net_name"] if net.get("name_source") != "auto" else ("auto", net["net_id"])
        row = merged.setdefault(key, ConnectionRow(net["net_name"]))
        for w in net["wires"]:
            for end in (w["from_label"], w["to_label"]):
                if end and end != "—" and end not in row.pins:
                    row.pins.append(end)
            label = part_of.get(w["connection"].id)
            if label and label not in row.wires:
                row.wires.append(label)
        sheet = names_by_sheet.get(net["sheet_id"], "")
        if sheet and sheet not in row.sheets:
            row.sheets.append(sheet)
    out = [r for r in merged.values() if r.wires]
    for r in out:
        r.pins.sort()
        r.wires.sort()
    return sorted(out, key=lambda r: r.net)


def design_rules(harness_id: int) -> list[FindingRow]:
    """
    The design rule findings concerning the harness: all of its harness sheet,
    and those on logical sheets naming one of its nets or connectors.
    """
    from app.database import harness_queries as hq
    from app.database.net_queries import run_basic_drc
    from app.models.project import project
    sheet_id = hq.harness_sheet_id(harness_id)
    nets = {r.net for r in connections(harness_id)}
    designations = {c["designation"] for c in _connectors(harness_id) if c["designation"]}
    designations |= {r["designation"] for r in db.fetchall(
        "SELECT designation FROM component_instances WHERE harness_id = ? AND designation <> ''", (harness_id,))}
    words = re.compile(r"\b(" + "|".join(re.escape(d) for d in sorted(designations, key=len, reverse=True))
                       + r")\b") if designations else None
    out: list[FindingRow] = []
    for sheet in project.get_sheets():
        harness_sheet = sheet["sheet_type"] == "harness"
        if harness_sheet and sheet["id"] != sheet_id:
            continue
        for v in run_basic_drc(sheet["id"]):
            concerns = (harness_sheet
                        or any(f"Net {n}:" in v.message or f"net {n}" in v.message for n in nets)
                        or (words is not None and words.search(v.message) is not None))
            if concerns:
                out.append(FindingRow(v.severity, v.rule, sheet["name"], v.message))
    order = {"error": 0, "warning": 1}
    return sorted(out, key=lambda f: (order.get(f.severity, 2), f.sheet, f.rule))

