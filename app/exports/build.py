# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The exported workbooks (design log §105), built from the reports:

BOM             Components (the harness BOM, wire totals per type) · Wire List
Manufacturing   Wire List · Connector Pin Table · Unconnected Pins · Unassigned ·
                Connections · Design Rules · Segments
Infrastructure  All Devices · one worksheet per section that has devices
"""

from __future__ import annotations

from app.database import manufacturing_queries as mq
from app.database import report_queries as rq
from app.database.connection import db
from app.exports.tables import HEADING, LINE, PIECE, Row, Table, Workbook

BOM_COLUMNS = ["Part number", "Name", "Internal P/N", "Description", "Qty", "Unit", "Note"]   # §140
VALUE_COLUMNS = ["Part number", "Name", "Value", "Rating", "Internal P/N", "Description", "Qty", "Unit", "Note"]


def bom_columns(values: bool) -> tuple[list[str], int]:
    """The BOM's columns and the Qty column: with Value and Rating after Name when a line has one (§175)."""
    return (VALUE_COLUMNS, 6) if values else (BOM_COLUMNS, 4)


def line_cells(line: rq.BomLine, values: bool) -> list[object]:
    middle = [line.value, line.rating] if values else []
    return [line.part_number, line.name, *middle, line.internal_part_number, line.description,
            line.quantity, line.unit, line.note]


def piece_cells(piece: rq.BomPiece, unit: str, values: bool) -> list[object]:
    return ["", piece.text, *(["", ""] if values else []), "", "", piece.quantity,
            unit if piece.quantity is not None else "", ""]


def _harness_name(harness_id: int) -> str:
    row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (harness_id,))
    return row["name"] if row else "?"


def components_table(bom: rq.Bom, name: str = "Components", pieces: bool = True) -> Table:
    """A BOM as a worksheet: category headings, lines, and (pieces) what each line counts."""
    values = bom.has_values
    columns, qty = bom_columns(values)
    table = Table(name, bom.title, columns, numeric={qty}, group_column="Category",
                  empty_text="No components.")
    for category in bom.categories():
        table.rows.append(Row([category, *[""] * (len(columns) - 1)], HEADING))
        for line in bom.in_category(category):
            table.rows.append(Row(line_cells(line, values), LINE, line.warn))
            if pieces:
                for p in line.pieces:
                    table.rows.append(Row(piece_cells(p, line.unit, values), PIECE, p.warn))
    return table


def wire_list_table(harness_id: int) -> Table:
    table = Table("Wire List", f"Wire List — {_harness_name(harness_id)}",
                  ["Wire", "Net", "From", "To", "Kind", "Cable", "Conductor", "Wire type", "mm²", "Colour",
                   "Length (mm)", "Length source", "Capacity (A)", "Current (A)", "Voltage drop (V)"],
                  numeric={8, 10, 12, 13, 14}, empty_text="No wires in this harness.")
    for w in sorted(rq.wire_list(harness_id), key=lambda r: r.wire_id):
        table.rows.append(Row([w.wire_id, w.net, w.from_end, w.to_end, "Jumper" if w.jumper else "",
                               w.cable, w.conductor,
                               w.wire_type or "(no wire type)", w.cross_section, w.colour, w.length_mm,
                               w.length_source, w.capacity_a, w.current_a, w.voltage_drop_v], LINE, w.warn))
    return table


def bom_workbook(harness_id: int, pieces: bool = True) -> Workbook:
    name = _harness_name(harness_id)
    bom = rq.harness_bom(harness_id)
    return Workbook("BOM", name, f"Harness BOM — {name}",
                    [components_table(bom, pieces=pieces), wire_list_table(harness_id)])


def _number(text: str) -> object:
    """A number as a number (Excel can sum it), else the text as it is ("200  (verify)", "—")."""
    try:
        return float(text) if "." in text else int(text)
    except ValueError:
        return text


def _pin_rows(rows: list[mq.PinRow], with_wires: bool) -> list[Row]:
    out = []
    for r in rows:
        if with_wires:
            out.append(Row([r.connector, r.part, r.cavity, r.pin_name, r.wire, r.cable, r.net,
                            _number(r.cross_section),
                            r.colour, r.terminal, r.seal, r.to, _number(r.length), r.note], LINE, r.warn))
        else:
            out.append(Row([r.connector, r.part, r.cavity, r.pin_name, r.note]))
    return out


def manufacturing_workbook(harness_id: int) -> Workbook:
    name = _harness_name(harness_id)
    pins = mq.pin_table(harness_id)
    pin_table = Table("Connector Pin Table", f"Connector Pin Table — {name}",
                      ["Connector", "Component", "Cavity", "Pin name", "Wire", "Cable", "Net", "mm²", "Colour",
                       "Terminal", "Seal", "To", "Length (mm)", "Note"], rows=_pin_rows(pins, True),
                      numeric={7, 12},
                      empty_text="No connectors in this harness.")
    unconnected = Table("Unconnected Pins", f"Unconnected Pins — {name}",
                        ["Connector", "Component", "Cavity", "Pin name", "Note"],
                        rows=_pin_rows([p for p in pins if not p.wire], False),
                        empty_text="Every cavity has a wire.")
    issues = Table("Unassigned", f"Unassigned — {name}", ["What", "Item", "Detail"],
                   rows=[Row([i.kind, i.item, i.detail], LINE, True) for i in mq.unassigned(harness_id)],
                   empty_text="Nothing unassigned.")
    nets = Table("Connections", f"Connections — {name}", ["Net", "Pins", "Wires", "Sheets"],
                 rows=[Row([c.net, ", ".join(c.pins), ", ".join(c.wires), ", ".join(c.sheets)])
                       for c in mq.connections(harness_id)],
                 empty_text="No nets.")
    rules = Table("Design Rules", f"Design Rules — {name}", ["Severity", "Rule", "Sheet", "Message"],
                  rows=[Row([f.severity, f.rule, f.sheet, f.message], LINE, True)
                        for f in mq.design_rules(harness_id)],
                  empty_text="No design rule findings for this harness.")
    segments = Table("Segments", f"Segments — {name}", ["Segment", "From", "To", "Length (mm)", "Wires",
                                                         "Wire IDs"], numeric={3, 4},
                     empty_text="This harness has no harness sheet.")
    for s in rq.segment_report(harness_id):
        segments.rows.append(Row([s.label, s.from_node, s.to_node,
                                  s.length_mm if s.length_mm is not None else "not set", len(s.wires),
                                  ", ".join(s.wires)], LINE, s.length_mm is None))
    from app.database.hv_assembly import harness_steps
    hv = Table("HV Assembly", f"HV Assembly — {name}",
               ["Connector", "Component", "Step", "Role", "Part number", "Description", "Qty", "Note"],
               rows=[Row([s.connector, s.component, s.step, s.role, s.part_number, s.description,
                          int(s.quantity) if s.quantity == int(s.quantity) else s.quantity, s.note])
                     for s in harness_steps(harness_id)],
               numeric={2, 6}, empty_text="No HV connectors in this harness.")
    return Workbook("Manufacturing", name, f"Manufacturing Specification — {name}",
                    [wire_list_table(harness_id), pin_table, unconnected, hv, issues, nets, rules, segments])


def infrastructure_workbook(pieces: bool = True) -> Workbook:
    """All devices, and one worksheet per vehicle section that has devices."""
    tables = [components_table(rq.infrastructure_bom(), "All Devices", pieces)]
    used: set[str] = {"All Devices"}
    test = rq.test_material_bom()
    if test.lines:                                   # test contacts in no harness (§169)
        tables.append(components_table(test, "Test Material", pieces))
        used.add("Test Material")
    assemblies = rq.device_assemblies()
    if assemblies:                                   # what goes into each device assembly (§141)
        values = any(ln.value or ln.rating for _title, lines in assemblies for ln in lines)
        columns, qty = bom_columns(values)
        table = Table("Device Assemblies", "Device assemblies — parts per assembly", columns, numeric={qty},
                      group_column="Assembly", empty_text="No device assemblies.")
        for title, lines in assemblies:
            table.rows.append(Row([title, *[""] * (len(columns) - 1)], HEADING))
            for line in lines:
                table.rows.append(Row(line_cells(line, values), LINE, line.warn))
        tables.append(table)
        used.add("Device Assemblies")
    for r in db.fetchall("SELECT id, name FROM vehicle_sections ORDER BY order_index, name"):
        bom = rq.section_bom(r["id"])
        if not bom.lines:
            continue
        name = _sheet_name(r["name"], used)
        tables.append(components_table(bom, name, pieces))
    return Workbook("Infrastructure", "Infrastructure", "Infrastructure BOM", tables)


def _sheet_name(name: str, used: set[str]) -> str:
    """An Excel worksheet name: at most 31 characters, none of []:*?/\\, unique."""
    clean = "".join("-" if ch in '[]:*?/\\' else ch for ch in name).strip() or "Section"
    clean = clean[:31]
    base, n = clean, 2
    while clean in used:
        suffix = f" ({n})"
        clean = base[:31 - len(suffix)] + suffix
        n += 1
    used.add(clean)
    return clean

