# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — connector wiring tables on harness sheets (Phase 6c, spec §19).

Right-click a connector on a harness sheet → Place Wiring Table. The table
lists every cavity of the connector with the wire on it: colour, cross
section, net, the device and pin at its other end, its length and the
terminal crimped on this end. Nothing is stored but the table's place,
size and visible columns: the rows are worked out from the project's
connections each time, so the table is always current.

A cavity with several wires gets a line per wire; a wire joined through
sheet ports to more than one other pin lists all of them. HV cavities (an
HV connector, or an HV wire type) are highlighted.

A splice gets the same table (§181): a line per port, by port number, the
port number in the Cavity column; Pin Name and Terminal stay empty.
"""

from __future__ import annotations

import json

from app.database.connection import db
from app.models.harness import NODE_CONNECTOR, NODE_SPLICE, WireRoute, WiringRow, WiringTableData
from app.models.net import WireConnectionData

# (key, header, shown by default). Order is the table's column order.
COLUMNS: list[tuple[str, str, bool]] = [
    ("cavity", "Cavity", True),
    ("pin_name", "Pin Name", True),
    ("wire", "Wire", False),
    ("colour", "Wire Colour", True),
    ("cross_section", "Cross Section (mm²)", True),
    ("net", "Net Name", True),
    ("target_device", "Target Device", True),
    ("target_pin", "Target Pin", True),
    ("length", "Wire Length (mm)", True),
    ("terminal", "Terminal", True),
]
COLUMN_KEYS = [k for k, _h, _d in COLUMNS]
HEADERS = {k: h for k, h, _d in COLUMNS}
DEFAULT_COLUMNS = [k for k, _h, shown in COLUMNS if shown]


class WiringTableError(ValueError):
    """A wiring table edit that is refused (shown to the user as is)."""


# ═══════════════════════════════════════════════════════════════════
# TABLES
# ═══════════════════════════════════════════════════════════════════

def _row_to_table(r) -> WiringTableData:
    keys = [k for k in (r["columns"] or "").split(",") if k in COLUMN_KEYS]
    return WiringTableData(id=r["id"], sheet_id=r["sheet_id"], node_id=r["node_id"],
                           x=r["x_mm"], y=r["y_mm"], scale=r["scale"] or 1.0,
                           columns=keys or list(DEFAULT_COLUMNS))


def get_tables(sheet_id: int) -> list[WiringTableData]:
    return [_row_to_table(r) for r in db.fetchall(
        "SELECT * FROM wiring_tables WHERE sheet_id = ? ORDER BY id", (sheet_id,))]


def get_table(table_id: int) -> WiringTableData | None:
    row = db.fetchone("SELECT * FROM wiring_tables WHERE id = ?", (table_id,))
    return _row_to_table(row) if row else None


def table_for_node(node_id: int) -> WiringTableData | None:
    row = db.fetchone("SELECT * FROM wiring_tables WHERE node_id = ?", (node_id,))
    return _row_to_table(row) if row else None


def place_table(node_id: int, x: float, y: float) -> WiringTableData:
    """One wiring table per connector or splice on the sheet (not device references, §181)."""
    node = db.fetchone("SELECT sheet_id, node_type FROM harness_nodes WHERE id = ?", (node_id,))
    if node is None:
        raise WiringTableError("That connector is no longer on the sheet.")
    if node["node_type"] not in (NODE_CONNECTOR, NODE_SPLICE):
        raise WiringTableError("Wiring tables are for connectors and splices.")
    if table_for_node(node_id) is not None:
        what = "splice" if node["node_type"] == NODE_SPLICE else "connector"
        raise WiringTableError(f"This {what} already has a wiring table.")
    tid = db.lastrowid("INSERT INTO wiring_tables (sheet_id, node_id, x_mm, y_mm) VALUES (?, ?, ?, ?)",
                       (node["sheet_id"], node_id, x, y))
    return get_table(tid)  # type: ignore[return-value]


def move_table(table_id: int, x: float, y: float) -> None:
    db.execute("UPDATE wiring_tables SET x_mm = ?, y_mm = ? WHERE id = ?", (x, y, table_id))
    db.commit()


def set_scale(table_id: int, scale: float) -> None:
    if not 0.1 <= scale <= 20:
        raise WiringTableError("The table size must be between 10 % and 2000 %.")
    db.execute("UPDATE wiring_tables SET scale = ? WHERE id = ?", (round(scale, 4), table_id))
    db.commit()


def set_columns(table_id: int, keys: list[str]) -> None:
    """Visible columns, kept in the table's column order. At least one."""
    shown = [k for k in COLUMN_KEYS if k in keys]
    if not shown:
        raise WiringTableError("A wiring table needs at least one column.")
    value = None if shown == DEFAULT_COLUMNS else ",".join(shown)
    db.execute("UPDATE wiring_tables SET columns = ? WHERE id = ?", (value, table_id))
    db.commit()


def delete_table(table_id: int) -> None:
    db.execute("DELETE FROM wiring_tables WHERE id = ?", (table_id,))
    db.commit()


# ═══════════════════════════════════════════════════════════════════
# ROWS
# ═══════════════════════════════════════════════════════════════════

def _is_hv_wire(name: str, attrs: dict) -> bool:
    """HV wire types: voltage class HV (part names end in '-HV', design log naming rules)."""
    return str(attrs.get("voltage_class", "")).upper() == "HV" or name.upper().endswith("-HV")


def _number(value) -> str:
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return str(value or "")


def connector_title(instance_id: int) -> str:
    row = db.fetchone(
        "SELECT ci.designation, c.name FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    return f"{row['designation'] or '?'}  {row['name']}" if row else "?"


def _contact_rows(instance_id: int, inst, routes: dict[int, WireRoute] | None) -> list[WiringRow]:
    """
    A test point's table (§176): one row per test point — a set placed on the
    harness sheet lists its test points that have no node of their own —
    "TP1.2" with what it sits on as the pin name, its wire, and its chosen pin
    as the terminal.
    """
    from app.database import contacts as tc
    from app.database import harness_queries as hq
    if inst["part_role"] == tc.ROLE_CONTACT:
        members = [instance_id]
    else:
        sheet_id = hq.harness_sheet_id(inst["harness_id"]) if inst["harness_id"] else None
        own = {n.instance_id for n in hq.get_nodes(sheet_id)} if sheet_id else set()
        members = [c["id"] for c in tc.contacts_of(instance_id) if c["id"] not in own]
    rows: list[WiringRow] = []
    for cid in members:
        desig = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (cid,))
        name = (desig["designation"] if desig else "") or "?"
        on = tc.where_on(cid)
        pin, _show = tc.pin_of(cid)
        for row in _pin_rows(cid, routes):
            row.cavity, row.pin_name = name, f"on {on}" if on else "on no pin"
            if row.first:                       # the drawn table reads its Cavity / Pin Name columns from the cells
                row.cells["cavity"], row.cells["pin_name"] = row.cavity, row.pin_name
            if row.used:
                row.cells["terminal"] = tc.pin_words(pin)
            rows.append(row)
    return rows


def _pin_rows(instance_id: int, routes: dict[int, WireRoute] | None) -> list[WiringRow]:
    """A test contact's own rows, as a one-cavity connector's."""
    return wiring_rows(instance_id, routes, as_connector=True)


def wiring_rows(instance_id: int, routes: dict[int, WireRoute] | None = None,
                as_connector: bool = False) -> list[WiringRow]:
    """
    The table's lines for one connector instance: each cavity in pin order,
    a line per wire on it (unused cavities get one empty line). `routes`
    (connection id → WireRoute, from compute_routes) gives the lengths.
    """
    from app.database import harness_queries as hq
    from app.database.component_queries import get_pins
    from app.database.wires import ensure_wire_numbers, physical_wire_groups, pin_ends, wire_label

    inst = db.fetchone(
        "SELECT ci.component_id, ci.harness_id, ci.part_role, c.sub_type, c.component_type "
        "FROM component_instances ci JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    if inst is None:
        return []
    if inst["component_type"] == "test_contact" and not as_connector:
        return _contact_rows(instance_id, inst, routes)
    splice = inst["component_type"] == "splice"
    hv_connector = (inst["sub_type"] or "").lower() == "hv_connector"
    if routes is None:
        routes = hq.compute_routes(inst["harness_id"]) if inst["harness_id"] else {}

    comps = {r["id"]: (r["name"], json.loads(r["attributes_json"] or "{}"))
             for r in db.fetchall("SELECT id, name, attributes_json FROM components")}
    nets = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM nets")}
    groups = physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    # (instance, pin) → (designation, pin number) for every wire end on a pin.
    end_names: dict[tuple[int, int], tuple[str, str]] = {}
    for r in db.fetchall(
        """
        SELECT DISTINCT ci.id AS iid, p.id AS pid, ci.designation, p.pin_number
        FROM wire_connections wc
        JOIN component_instances ci ON ci.id IN (wc.from_instance_id, wc.to_instance_id)
        JOIN pins p ON p.id IN (wc.from_pin_id, wc.to_pin_id)
        WHERE p.component_id = ci.component_id
        """
    ):
        end_names[(r["iid"], r["pid"])] = (r["designation"] or "?", r["pin_number"])

    # pin id → [(physical wire, the part ending here, which end)]
    on_pin: dict[int, list[tuple[list[WireConnectionData], WireConnectionData, str]]] = {}
    for g in groups:
        for c in g:
            for end, inst_id, pin_id in (("from", c.from_instance_id, c.from_pin_id),
                                         ("to", c.to_instance_id, c.to_pin_id)):
                if inst_id == instance_id and pin_id is not None:
                    on_pin.setdefault(pin_id, []).append((g, c, end))

    rows: list[WiringRow] = []
    if splice:                                   # its own ports, no names, no terminals (§181)
        from app.database.splice_queries import get_ports
        pins = get_ports(instance_id)
        for port in pins:
            port.pin_name = ""                   # "Port 1" says no more than the Cavity column
    else:
        pins = get_pins(inst["component_id"])
    for pin in pins:
        wires = on_pin.get(pin.id, [])
        if not wires:
            rows.append(WiringRow(cavity=pin.pin_number, pin_name=pin.pin_name, hv=hv_connector,
                                  cells={"cavity": pin.pin_number, "pin_name": pin.pin_name}))
            continue
        for i, (g, c, end) in enumerate(wires):
            typed = next((p for p in g if p.wire_type_id is not None), None)
            name, attrs = comps.get(typed.wire_type_id, ("", {})) if typed else ("", {})
            here = (instance_id, pin.id)
            others = [e for e in pin_ends(g) if e != here]
            if len(others) != len(pin_ends(g)) - 1:       # both ends on this cavity
                others = [here]
            targets = [end_names.get(e, ("?", "?")) for e in others]
            route = routes.get(c.id)
            if route is not None and route.length_mm is not None:
                length = f"{route.length_mm:g}" + ("  (verify)" if route.needs_verify else "")
            else:
                length = "—"
            terminal_id = c.from_terminal_id if end == "from" else c.to_terminal_id
            xs = attrs.get("cross_section_mm2")
            rows.append(WiringRow(
                cavity=pin.pin_number, pin_name=pin.pin_name, used=True, first=i == 0,
                hv=hv_connector or _is_hv_wire(name, attrs),
                verify=bool(route is not None and route.needs_verify),
                cells={
                    "cavity": pin.pin_number if i == 0 else "",
                    "pin_name": pin.pin_name if i == 0 else "",
                    "wire": wire_label(numbers.get(c.id)),
                    "colour": str(attrs.get("color") or attrs.get("colour") or ""),
                    "cross_section": _number(xs),
                    "net": nets.get(c.net_id, ""),
                    "target_device": ", ".join(t[0] for t in targets) or "—",
                    "target_pin": ", ".join(t[1] for t in targets) or "—",
                    "length": length,
                    "terminal": comps.get(terminal_id, ("", {}))[0] if terminal_id and not splice else "",
                    # Not shown in the table (no such column): for reports (Phase 7c).
                    "wire_type": name,
                    "_od": _number(attrs.get("outer_diameter_mm")),
                    "_connection": str(c.id),
                },
            ))
    return rows
