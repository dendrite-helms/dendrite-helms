# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — HV connectors: the Parts Assembly Table (Phase 8b, design
log §131).

An HV connector in the library lists the parts it is made of as rows: a
role (housing, HV terminal, shield ring, seals, CPA / TPA, HVIL …), part
number, description, quantity per connector or per used cavity, assembly
step and a note (torque, tool). The rows are not library components.

Connectors of one series share most parts: a connector can be **based on**
another HV connector. It then shows the base's rows ("from base") and its
own; an own row can replace a base row (replaces_row_id), and a base row can
be hidden. A change to the base reaches every connector based on it. Bases
can be chained. **Copy rows from…** copies another connector's rows once.

Every row is a BOM line of the harness BOM, the Manufacturing export lists
the steps (HV Assembly), and hv_drc() checks HV and LV wires against HV and
LV connectors (HVIL pins may take LV wires).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace

from app.database.connection import db

SUB_HV_CONNECTOR = "hv_connector"
PER_CONNECTOR, PER_CAVITY = "connector", "cavity"

ROLES: list[tuple[str, str]] = [
    ("housing", "Housing"), ("hv_terminal", "HV terminal"), ("shield_clamp", "Shield clamp"),
    ("shield_ring", "Shield ring"), ("rear_seal", "Rear seal / grommet"), ("primary_seal", "Primary seal"),
    ("cpa", "CPA"), ("tpa", "TPA"), ("hvil", "HVIL"), ("emc_shell", "EMC shell"),
    ("cover", "Cover / cap"), ("backshell", "Backshell"), ("bolts", "Assembly bolts"), ("other", "Other"),
]
ROLE_TITLES = dict(ROLES)
_ROLE_ORDER = {key: i for i, (key, _title) in enumerate(ROLES)}

# HV connector attributes (spec §18): (key, label, kind, default)
HV_FIELDS: list[tuple[str, str, object, object]] = [
    ("voltage_class", "Voltage class", ("B", "C"), "B"),
    ("shield_continuity", "Shield continuity", "bool", True),
    ("assembly_torque_nm", "Assembly torque", "nm", 0.0),
    ("assembly_tools", "Assembly tools", "text", ""),
    ("test_voltage_v", "Post-assembly test voltage", "v", 0.0),
    ("insulation_resistance_mohm", "Insulation resistance", "mohm", 0.0),
]


@dataclass
class AssemblyRow:
    id: int = 0
    component_id: int = 0
    role: str = "housing"
    part_number: str = ""
    description: str = ""
    quantity: float = 1.0
    per: str = PER_CONNECTOR
    step: int = 1
    note: str = ""
    replaces_row_id: int | None = None

    @property
    def role_title(self) -> str:
        return ROLE_TITLES.get(self.role, self.role)


@dataclass
class TableRow:
    """A row as a connector shows it: its own, or from its base (chain)."""
    row: AssemblyRow
    own: bool
    source: str               # the component the row belongs to
    replaces: str = ""        # an own row replacing a base row: that row's role and part number
    hidden: bool = False      # a base row this connector hides (listed only with hidden_too)


def is_hv_connector(component_type: str | None, sub_type: str | None) -> bool:
    return component_type == "connector" and sub_type == SUB_HV_CONNECTOR


def _row(r) -> AssemblyRow:
    return AssemblyRow(id=r["id"], component_id=r["component_id"], role=r["role"],
                       part_number=r["part_number"] or "", description=r["description"] or "",
                       quantity=float(r["quantity"]), per=r["per"], step=int(r["step"]),
                       note=r["note"] or "", replaces_row_id=r["replaces_row_id"])


def _name(component_id: int) -> str:
    r = db.fetchone("SELECT name FROM components WHERE id = ?", (component_id,))
    return r["name"] if r else "?"


def _is_hv(component_id: int) -> bool:
    r = db.fetchone("SELECT component_type, sub_type FROM components WHERE id = ?", (component_id,))
    return r is not None and is_hv_connector(r["component_type"], r["sub_type"])


# ── Reading ──────────────────────────────────────────────────────────────────

def own_rows(component_id: int) -> list[AssemblyRow]:
    return [_row(r) for r in db.fetchall(
        "SELECT * FROM hv_assembly_rows WHERE component_id = ? ORDER BY step, id", (component_id,))]


def base_of(component_id: int) -> int | None:
    r = db.fetchone("SELECT base_component_id FROM components WHERE id = ?", (component_id,))
    return r["base_component_id"] if r else None


def based_on(component_id: int) -> list[str]:
    """Names of the connectors based on this one."""
    return [r["name"] for r in db.fetchall(
        "SELECT name FROM components WHERE base_component_id = ? ORDER BY name", (component_id,))]


def hidden_rows(component_id: int) -> set[int]:
    return {r["row_id"] for r in db.fetchall(
        "SELECT row_id FROM hv_assembly_hidden WHERE component_id = ?", (component_id,))}


def table(component_id: int, hidden_too: bool = False, _seen: frozenset = frozenset()) -> list[TableRow]:
    """
    The connector's Parts Assembly Table: its base's rows (less those it
    replaces or hides) and its own, by assembly step. hidden_too also lists
    the hidden base rows (marked), so they can be shown again.
    """
    base = base_of(component_id)
    inherited = table(base, False, _seen | {component_id}) if base and base not in _seen else []
    own = own_rows(component_id)
    replaced = {r.replaces_row_id for r in own if r.replaces_row_id}
    hidden = hidden_rows(component_id)
    by_id = {t.row.id: t for t in inherited}
    out: list[TableRow] = []
    for t in inherited:
        if t.row.id in replaced:
            continue
        if t.row.id in hidden:
            if hidden_too:
                out.append(replace(t, own=False, hidden=True))
            continue
        out.append(replace(t, own=False, replaces="", hidden=False))
    name = _name(component_id)
    for r in own:
        gone = by_id.get(r.replaces_row_id) if r.replaces_row_id else None
        out.append(TableRow(r, True, name, replaces=(f"{gone.row.role_title} {gone.row.part_number}".strip()
                                                     if gone else "")))
    return sorted(out, key=lambda t: (t.row.step, _ROLE_ORDER.get(t.row.role, 99), t.row.part_number))


def used_cavities(instance_id: int) -> int:
    """
    How many of a placed connector's HV cavities have a wire: HVIL pins do
    not count, they take an ordinary LV terminal (their Terminal Group), not
    the HV terminal and seal a per-cavity row stands for.
    """
    pins = {(r["pin"]) for r in db.fetchall(
        "SELECT from_pin_id AS pin FROM wire_connections WHERE from_instance_id = ? AND from_pin_id IS NOT NULL "
        "UNION SELECT to_pin_id FROM wire_connections WHERE to_instance_id = ? AND to_pin_id IS NOT NULL",
        (instance_id, instance_id))}
    hvil = {r["id"] for r in db.fetchall("SELECT id FROM pins WHERE pin_type = 'hvil'")}
    return len(pins - hvil)


def quantity(row: AssemblyRow, cavities: int) -> float:
    """A row's quantity for one connector: per connector, or per used cavity."""
    return round(row.quantity * (cavities if row.per == PER_CAVITY else 1), 3)


# ── Writing ──────────────────────────────────────────────────────────────────

def _check_hv(component_id: int) -> None:
    if not _is_hv(component_id):
        raise ValueError("Only an HV connector has a Parts Assembly Table.")


def _clean(row: AssemblyRow) -> AssemblyRow:
    if row.role not in ROLE_TITLES:
        raise ValueError(f"Unknown role {row.role!r}.")
    if row.per not in (PER_CONNECTOR, PER_CAVITY):
        raise ValueError(f"Unknown quantity basis {row.per!r}.")
    if row.quantity <= 0:
        raise ValueError("The quantity must be more than 0.")
    return replace(row, part_number=row.part_number.strip(), description=row.description.strip(),
                   note=row.note.strip(), step=max(1, int(row.step)))


def add_row(component_id: int, row: AssemblyRow) -> int:
    _check_hv(component_id)
    row = _clean(row)
    rid = db.lastrowid(
        "INSERT INTO hv_assembly_rows (component_id, role, part_number, description, quantity, per, step, "
        "note, replaces_row_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (component_id, row.role, row.part_number, row.description, row.quantity, row.per, row.step,
         row.note, row.replaces_row_id))
    db.commit()
    return rid


def update_row(row: AssemblyRow) -> None:
    row = _clean(row)
    db.execute("UPDATE hv_assembly_rows SET role = ?, part_number = ?, description = ?, quantity = ?, "
               "per = ?, step = ?, note = ? WHERE id = ?",
               (row.role, row.part_number, row.description, row.quantity, row.per, row.step, row.note, row.id))
    db.commit()


def delete_row(row_id: int) -> None:
    db.execute("DELETE FROM hv_assembly_rows WHERE id = ?", (row_id,))
    db.commit()


def hide_row(component_id: int, row_id: int, hidden: bool = True) -> None:
    """Hide (or show again) a base row in this connector's table."""
    if hidden:
        db.execute("INSERT OR IGNORE INTO hv_assembly_hidden (component_id, row_id) VALUES (?, ?)",
                   (component_id, row_id))
    else:
        db.execute("DELETE FROM hv_assembly_hidden WHERE component_id = ? AND row_id = ?", (component_id, row_id))
    db.commit()


def replace_row(component_id: int, base_row_id: int, row: AssemblyRow) -> int:
    """An own row in place of a base row (e.g. another housing)."""
    return add_row(component_id, replace(row, replaces_row_id=base_row_id))


def set_base(component_id: int, base_id: int | None) -> None:
    """Base this HV connector on another one (None: on none). No loops."""
    _check_hv(component_id)
    if base_id is not None:
        if base_id == component_id:
            raise ValueError("A connector cannot be based on itself.")
        if not _is_hv(base_id):
            raise ValueError("A base must be an HV connector too.")
        seen, cur = {component_id}, base_id
        while cur is not None:
            if cur in seen:
                raise ValueError(f"{_name(base_id)} is already based on {_name(component_id)}: "
                                 "that would go round in a circle.")
            seen.add(cur)
            cur = base_of(cur)
    db.execute("UPDATE components SET base_component_id = ? WHERE id = ?", (base_id, component_id))
    db.commit()


def copy_rows_from(component_id: int, source_id: int) -> int:
    """Copy another connector's table (as it shows it) into this one's own rows, once. Returns how many."""
    _check_hv(component_id)
    if source_id == component_id:
        raise ValueError("Choose another connector to copy from.")
    rows = table(source_id)
    for t in rows:
        add_row(component_id, replace(t.row, id=0, component_id=component_id, replaces_row_id=None))
    return len(rows)


def check_delete(component_id: int) -> None:
    """A base cannot be deleted while connectors are based on it."""
    children = based_on(component_id)
    if children:
        more = f" and {len(children) - 3} more" if len(children) > 3 else ""
        raise ValueError(f"{', '.join(children[:3])}{more} {'is' if len(children) == 1 else 'are'} based on "
                         f"{_name(component_id)}: choose another base for them first.")


# ── Exports ──────────────────────────────────────────────────────────────────

@dataclass
class AssemblyStep:
    connector: str
    component: str
    step: int
    role: str
    part_number: str
    description: str
    quantity: float
    note: str


def harness_hv_connectors(harness_id: int) -> list:
    return db.fetchall(
        "SELECT ci.id, ci.designation, ci.component_id, c.name FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.harness_id = ? AND c.component_type = 'connector' "
        "AND c.sub_type = ? ORDER BY ci.designation", (harness_id, SUB_HV_CONNECTOR))


def harness_steps(harness_id: int) -> list[AssemblyStep]:
    """The HV Assembly sheet: each HV connector of the harness, its steps in order."""
    out = []
    for r in harness_hv_connectors(harness_id):
        cavities = used_cavities(r["id"])
        for t in table(r["component_id"]):
            out.append(AssemblyStep(r["designation"] or "?", r["name"], t.row.step, t.row.role_title,
                                    t.row.part_number, t.row.description, quantity(t.row, cavities), t.row.note))
    return out


# ── Checks (DRC) ─────────────────────────────────────────────────────────────

def hv_drc(sheet_id: int) -> list:
    """
    HV_ON_LV: an HV wire on a cavity of an LV connector (error).
    LV_ON_HV: an LV wire on a cavity of an HV connector, not an HVIL pin (error).
    HV_NO_ASSEMBLY: an HV connector on this sheet without a Parts Assembly Table (warning).
    A wire without a wire type is not judged.
    """
    from app.database.cable_queries import hv_connections
    from app.database.wires import ensure_wire_numbers, wire_label
    from app.database.wiring_table_queries import _is_hv_wire
    from app.models.net import DrcViolation
    comps = {r["id"]: r for r in db.fetchall(
        "SELECT id, name, component_type, sub_type, attributes_json FROM components")}
    insts = {r["id"]: r for r in db.fetchall("SELECT id, designation, component_id FROM component_instances")}
    pins = {r["id"]: r for r in db.fetchall("SELECT id, pin_number, pin_type FROM pins")}
    hv_conductors = hv_connections()
    numbers = ensure_wire_numbers()
    out = []
    for wc in db.fetchall("SELECT * FROM wire_connections WHERE sheet_id = ?", (sheet_id,)):
        if wc["id"] in hv_conductors:
            wire_hv: bool | None = True
        elif wc["wire_type_id"] in comps:
            wt = comps[wc["wire_type_id"]]
            try:
                attrs = json.loads(wt["attributes_json"] or "{}")
            except ValueError:
                attrs = {}
            wire_hv = _is_hv_wire(wt["name"], attrs)
        else:
            continue                                    # no wire type: not judged
        label = wire_label(numbers.get(wc["id"])) or "a wire"
        for inst_id, pin_id in ((wc["from_instance_id"], wc["from_pin_id"]), (wc["to_instance_id"], wc["to_pin_id"])):
            inst = insts.get(inst_id)
            comp = comps.get(inst["component_id"]) if inst else None
            if inst is None or comp is None or comp["component_type"] != "connector":
                continue
            pin = pins.get(pin_id)
            where = f"{inst['designation'] or '?'}:{pin['pin_number'] if pin else '?'}"
            hv_connector = comp["sub_type"] == SUB_HV_CONNECTOR
            if wire_hv and not hv_connector:
                out.append(DrcViolation(rule="HV_ON_LV", severity="error", sheet_id=sheet_id,
                                        message=f"HV wire {label} on LV connector {where} ({comp['name']})."))
            elif not wire_hv and hv_connector and (pin is None or (pin["pin_type"] or "") != "hvil"):
                out.append(DrcViolation(rule="LV_ON_HV", severity="error", sheet_id=sheet_id,
                                        message=f"LV wire {label} on HV connector {where} ({comp['name']}) — "
                                                "only HVIL pins take LV wires (Pin Table → Type: hvil)."))
    for r in db.fetchall(
            "SELECT DISTINCT ci.designation, c.id, c.name FROM placements p "
            "JOIN component_instances ci ON ci.id = p.instance_id JOIN components c ON c.id = ci.component_id "
            "WHERE p.sheet_id = ? AND c.component_type = 'connector' AND c.sub_type = ? ORDER BY ci.designation",
            (sheet_id, SUB_HV_CONNECTOR)):
        if not table(r["id"]):
            out.append(DrcViolation(rule="HV_NO_ASSEMBLY", severity="warning", sheet_id=sheet_id,
                                    message=f"HV connector {r['designation'] or '?'} ({r['name']}) has no Parts "
                                            "Assembly Table — Database Editor → its page → Assembly."))
    return out
