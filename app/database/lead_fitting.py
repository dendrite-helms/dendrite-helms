# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — connectors fitted to a device's flying leads on the sheet
(design log §145, §148).

A flying lead's loose end dropped onto a connector pin — or a wire drawn
from the loose end to one (an **extension**) — makes that connector a
**fitted part** of the device: nested under it, named with its prefix
(X16 → A10-X16), in no harness. What a device then is, is read from the
drawing (`actual_assembly`): which connector each lead goes into, directly
or through its extension. That is compared with the library:

- it matches the device assembly the device was placed as: nothing to do;
- it matches another device assembly of that device: the device is that one;
- it matches none: the device is the plain device again, and — while it has
  fitted connectors — a check says "assembly not in the library" until
  **Save as Device Assembly…** stores it.
"""

from __future__ import annotations

import json
import re

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.database.connection import db
from app.models import device_parts as dp
from app.models.component import Component


# ── Which connector may be fitted, and under which name ─────────────────────

def lead_owner(connection_id: int) -> int | None:
    """The device a pre-wired conductor belongs to (None: a wire drawn by hand, or an extension)."""
    r = db.fetchone("SELECT owner_instance_id FROM wire_connections WHERE id = ? AND extension = 0",
                    (connection_id,))
    return r["owner_instance_id"] if r else None


def has_open_leads(device_id: int) -> bool:
    """A device (not a cable assembly) with an attached cable that ends in flying leads."""
    inst = iq.get_instance(device_id)
    if inst is None or inst.component_type != "device":
        return False
    return any(c.open_end for c in dp.device_parts(inst.attributes).cables)


def fit_refusal(device_id: int, connector_id: int, pin_id: int | None = None, but: int = 0) -> str:
    """
    Why this connector cannot take a lead of the device ('' when it can).
    but: the wire connection being moved or drawn — it does not count as
    already in the cavity.
    """
    dev = iq.get_instance(device_id)
    conn = iq.get_instance(connector_id)
    if dev is None or conn is None:
        return "Not connected there."
    name, owner = conn.designation or "?", dev.designation or "?"
    if not has_open_leads(device_id):
        return ("Not connected there: only the flying leads of a device take a connector on the sheet "
                f"({owner} has none).")
    if conn.component_type != "connector":
        return (f"Not connected there: {name} is no connector. A flying lead of {owner} ends in a connector, "
                "which then becomes part of it.")
    mine = conn.parent_instance_id == device_id and conn.part_role == dp.ROLE_FITTED
    if conn.parent_instance_id is not None and not mine:
        parent = iq.get_instance(conn.parent_instance_id)
        return (f"Not connected there: {name} is part of {parent.designation if parent else '?'}. "
                f"A lead of {owner} goes into a connector of its own.")
    foreign = db.fetchone(
        "SELECT 1 FROM wire_connections WHERE (from_instance_id = ? OR to_instance_id = ?) "
        "AND (owner_instance_id IS NULL OR owner_instance_id != ?) LIMIT 1", (connector_id, connector_id, device_id))
    if foreign is not None:
        return (f"Not connected there: {name} has harness wires on its pins. A connector fitted to {owner}'s "
                f"leads becomes part of {owner} — remove those wires first, or use a free connector.")
    if pin_id is not None:
        used = db.fetchone(
            "SELECT 1 FROM wire_connections WHERE ((from_instance_id = ? AND from_pin_id = ?) "
            "OR (to_instance_id = ? AND to_pin_id = ?)) AND id != ? LIMIT 1",
            (connector_id, pin_id, connector_id, pin_id, but))
        if used is not None:
            return f"Not connected there: that cavity of {name} is taken already."
    return ""


def taken_slots(device_id: int) -> set[str]:
    """The part slots the device uses: its parts on the sheets, its library parts, its assemblies' connectors."""
    dev = iq.get_instance(device_id)
    if dev is None:
        return set()
    out = {r["part_slot"] for r in db.fetchall(
        "SELECT part_slot FROM component_instances WHERE parent_instance_id = ?", (device_id,))}
    parts = dp.device_parts(dev.attributes)
    out |= {b.slot for b in parts.builtin} | {c.end_slot for c in parts.cables if c.end_slot}
    out |= {c.slot for c in parts.cables}
    for asm in _assemblies_of(dev.component_id):
        out |= {f.slot for f in dp.device_assembly(asm.attributes).fitted}
    return {s for s in out if s}


def free_slot(device_id: int, wanted: str) -> str:
    """The connector's own number if the device does not use it yet, else the lowest free X number."""
    taken = taken_slots(device_id)
    if wanted and "-" not in wanted and wanted not in taken:
        return wanted
    n = 1
    while f"X{n}" in taken:
        n += 1
    return f"X{n}"


def fit_connector(device_id: int, connector_id: int) -> str:
    """
    Make the connector a fitted part of the device (if it is not one yet):
    renamed inside it, out of its harness, into the device's section.
    Returns its new designation.
    """
    dev = iq.get_instance(device_id)
    conn = iq.get_instance(connector_id)
    assert dev is not None and conn is not None
    if conn.parent_instance_id == device_id:
        return conn.designation
    slot = free_slot(device_id, conn.designation or "")
    conn.parent_instance_id = device_id
    conn.part_role = dp.ROLE_FITTED
    conn.part_slot = slot
    conn.designation = f"{dev.designation}-{slot}"
    conn.vehicle_section_id, conn.harness_id = dev.vehicle_section_id, dev.harness_id
    db.execute(
        "UPDATE component_instances SET parent_instance_id = ?, part_role = ?, part_slot = ?, designation = ?, "
        "section_id = ?, harness_id = ? WHERE id = ?",
        (device_id, dp.ROLE_FITTED, slot, conn.designation, dev.vehicle_section_id, dev.harness_id, connector_id))
    db.commit()
    return conn.designation


def joint_of_lead(splice_id: int) -> str:
    """
    A splice that one of a device's flying leads ends on (a junction at the
    lead's loose end replaced by a splice, §145) is the device's joint: a
    part of it, named inside it (A10-S1), in no harness. Returns its new
    designation, or '' when the splice joins no lead.
    """
    r = db.fetchone(
        "SELECT wc.owner_instance_id AS dev FROM wire_connections wc "
        "WHERE wc.owner_instance_id IS NOT NULL AND wc.extension = 0 "
        "AND (wc.from_instance_id = ? OR wc.to_instance_id = ?) LIMIT 1", (splice_id, splice_id))
    if r is None or not has_open_leads(r["dev"]):
        return ""
    dev = iq.get_instance(r["dev"])
    if dev is None:
        return ""
    taken = taken_slots(dev.id)
    n = 1
    while f"S{n}" in taken:
        n += 1
    name = f"{dev.designation}-S{n}"
    db.execute("UPDATE component_instances SET parent_instance_id = ?, part_role = ?, part_slot = ?, "
               "designation = ?, section_id = ?, harness_id = ? WHERE id = ?",
               (dev.id, dp.ROLE_JOINT, f"S{n}", name, dev.vehicle_section_id, dev.harness_id, splice_id))
    db.commit()
    return name


# ── What the device is made of, as drawn ─────────────────────────────────────

def _cable_slot(cable_name: str, designation: str) -> str:
    prefix = f"{designation}-"
    return cable_name[len(prefix):] if cable_name.startswith(prefix) else cable_name.rsplit("-", 1)[-1]


def actual_assembly(device_id: int) -> dp.DeviceAssembly:
    """
    The device with what is fitted to its leads now: per fitted connector and
    cable, the cavity each conductor goes into — directly, or through its
    extension (a wire of the device's on the lead's net that ends in the
    connector), which is then listed with its wire type and length.
    """
    dev = iq.get_instance(device_id)
    da = dp.DeviceAssembly(device_id=dev.component_id if dev else None)
    if dev is None:
        return da
    fitted = {r["id"]: r for r in db.fetchall(
        "SELECT id, part_slot, component_id FROM component_instances "
        "WHERE parent_instance_id = ? AND part_role = ? ORDER BY part_slot", (device_id, dp.ROLE_FITTED))}
    if not fitted:
        return da
    pin_no = {r["id"]: r["pin_number"] for r in db.fetchall(
        "SELECT p.id, p.pin_number FROM pins p JOIN component_instances ci ON ci.component_id = p.component_id "
        "WHERE ci.parent_instance_id = ? AND ci.part_role = ?", (device_id, dp.ROLE_FITTED))}
    extensions = db.fetchall(
        "SELECT net_id, from_instance_id, from_pin_id, to_instance_id, to_pin_id, wire_type_id, length_mm "
        "FROM wire_connections WHERE owner_instance_id = ? AND extension = 1", (device_id,))
    found: dict[tuple[int, str], dp.Fitted] = {}

    def entry(child: int, cable_slot: str) -> dp.Fitted:
        key = (child, cable_slot)
        if key not in found:
            found[key] = dp.Fitted(cable_slot, fitted[child]["component_id"], fitted[child]["part_slot"])
        return found[key]

    for lead in db.fetchall(
            "SELECT wc.net_id, wc.from_instance_id, wc.from_pin_id, wc.to_instance_id, wc.to_pin_id, "
            "cc.conductor_no, cab.name FROM wire_connections wc "
            "JOIN cable_conductors cc ON cc.connection_id = wc.id JOIN cables cab ON cab.id = cc.cable_id "
            "WHERE wc.owner_instance_id = ? AND wc.extension = 0 ORDER BY cab.name, cc.conductor_no", (device_id,)):
        slot = _cable_slot(lead["name"] or "", dev.designation or "")
        ends = [(lead["from_instance_id"], lead["from_pin_id"]), (lead["to_instance_id"], lead["to_pin_id"])]
        direct = next(((i, p) for i, p in ends if i in fitted and p in pin_no), None)
        if direct is not None:
            entry(direct[0], slot).cavities[lead["conductor_no"]] = pin_no[direct[1]]
            continue
        for e in extensions:
            if e["net_id"] != lead["net_id"]:
                continue
            e_ends = [(e["from_instance_id"], e["from_pin_id"]), (e["to_instance_id"], e["to_pin_id"])]
            hit = next(((i, p) for i, p in e_ends if i in fitted and p in pin_no), None)
            if hit is not None:
                f = entry(hit[0], slot)
                f.cavities[lead["conductor_no"]] = pin_no[hit[1]]
                f.extensions[lead["conductor_no"]] = dp.Extension(e["wire_type_id"], e["length_mm"])
                break
    # A fitted connector no lead goes into yet still belongs to the device.
    used = {child for child, _slot in found}
    da.fitted = sorted(found.values(), key=lambda f: (f.slot, f.cable_slot))
    for child, row in fitted.items():
        if child not in used:
            da.fitted.append(dp.Fitted("", row["component_id"], row["part_slot"]))
    return da


def _structure(da: dp.DeviceAssembly) -> list[tuple]:
    return sorted(f.structure() for f in da.fitted)


def _assemblies_of(device_component_id: int) -> list[Component]:
    return [c for c in cq.get_all_components(dp.CTYPE_DEVICE_ASSEMBLY)
            if dp.device_assembly(c.attributes).device_id == device_component_id]


def reconcile_assembly(device_id: int) -> str:
    """
    Keep "placed as the device assembly …" true to the drawing (see the
    module notes). Returns a note for the status bar when it changed.
    """
    dev = iq.get_instance(device_id)
    if dev is None or dev.component_type != "device":
        return ""
    actual = _structure(actual_assembly(device_id))
    current = cq.get_component(dev.assembly_component_id) if dev.assembly_component_id else None
    if current is not None and _structure(dp.device_assembly(current.attributes)) == actual:
        return ""
    match = next((c for c in _assemblies_of(dev.component_id)
                  if actual and _structure(dp.device_assembly(c.attributes)) == actual), None)
    new_id = match.id if match is not None else None
    if new_id == dev.assembly_component_id:
        return ""
    db.execute("UPDATE component_instances SET assembly_component_id = ? WHERE id = ?", (new_id, device_id))
    db.commit()
    name = dev.designation or "?"
    if match is not None:
        return f"{name} is now {match.name} (a device assembly in the library)."
    if current is None:
        return ""
    have = {(f[0], f[1]) for f in actual}
    gone = sorted({f.slot for f in dp.device_assembly(current.attributes).fitted
                   if (f.cable_slot, f.connector_id) not in have})
    why = (f"{current.name}'s {', '.join(gone)} was removed" if gone
           else f"it no longer matches {current.name}")
    return f"{name} is now {dev.component_name} — {why}."


def devices_with_leads(sheet_id: int) -> list[int]:
    """The devices drawn on this sheet whose library definition has flying leads."""
    out = []
    for r in db.fetchall(
            "SELECT DISTINCT ci.id, c.attributes_json FROM placements p "
            "JOIN component_instances ci ON ci.id = p.instance_id JOIN components c ON c.id = ci.component_id "
            "WHERE p.sheet_id = ? AND c.component_type = 'device' AND ci.parent_instance_id IS NULL", (sheet_id,)):
        try:
            attrs = json.loads(r["attributes_json"] or "{}")
        except (json.JSONDecodeError, TypeError):
            continue
        if any(c.open_end for c in dp.device_parts(attrs).cables):
            out.append(r["id"])
    return out


# ── Checks ───────────────────────────────────────────────────────────────────

def not_in_library_drc(sheet_id: int) -> list:
    """
    ASSEMBLY_NOT_IN_LIBRARY (§145): a device on this sheet with connectors
    fitted to its leads that is no device assembly of the library.
    EXTENSION_LENGTH: an extension wire whose length was not typed.
    """
    from app.database.wires import ensure_wire_numbers, wire_label
    from app.models.net import DrcViolation
    out = []
    numbers = None
    for r in db.fetchall(
            "SELECT DISTINCT ci.id, ci.designation, ci.assembly_component_id, c.name FROM placements p "
            "JOIN component_instances ci ON ci.id = p.instance_id JOIN components c ON c.id = ci.component_id "
            "WHERE p.sheet_id = ? AND c.component_type = 'device' AND ci.parent_instance_id IS NULL "
            "ORDER BY ci.designation", (sheet_id,)):
        fitted = [f["designation"] or "?" for f in db.fetchall(
            "SELECT designation FROM component_instances WHERE parent_instance_id = ? AND part_role = ? "
            "ORDER BY designation", (r["id"], dp.ROLE_FITTED))]
        if fitted and not r["assembly_component_id"]:
            out.append(DrcViolation(
                rule="ASSEMBLY_NOT_IN_LIBRARY", severity="warning", sheet_id=sheet_id,
                message=f"{r['designation'] or '?'} ({r['name']}) has {', '.join(fitted)} fitted to its leads, "
                        "but that assembly is not in the library: right-click "
                        f"{r['designation'] or '?'} → Save as Device Assembly…"))
        for e in db.fetchall("SELECT id FROM wire_connections WHERE owner_instance_id = ? AND extension = 1 "
                             "AND length_mm IS NULL AND sheet_id = ? ORDER BY id", (r["id"], sheet_id)):
            if numbers is None:
                numbers = ensure_wire_numbers()
            out.append(DrcViolation(
                rule="EXTENSION_LENGTH", severity="warning", sheet_id=sheet_id,
                message=f"{wire_label(numbers.get(e['id'])) or 'A wire'} extends a lead of "
                        f"{r['designation'] or '?'}, but its length is not typed (Wire Properties): "
                        "Default — verify."))
    return out


# ── Save as Device Assembly ──────────────────────────────────────────────────

class AssemblyError(ValueError):
    """Shown to the user."""


def suggested_assembly_name(device_id: int) -> str:
    dev = iq.get_instance(device_id)
    base = f"{dev.component_name}-KIT" if dev else "KIT"
    names = {c.name for c in cq.get_all_components()}
    if base not in names:
        return base
    n = 2
    while f"{base}-{n}" in names:
        n += 1
    return f"{base}-{n}"


def save_as_assembly(device_id: int, name: str, internal_part_number: str = "") -> int:
    """
    Store the device as it is drawn — its fitted connectors, the cavities
    its leads go into, their extensions — as a device assembly in the
    library; the device becomes that assembly. Returns the new component.
    """
    dev = iq.get_instance(device_id)
    if dev is None or dev.component_type != "device":
        raise AssemblyError("Only a device can be saved as a device assembly.")
    actual = actual_assembly(device_id)
    if not [f for f in actual.fitted if f.cavities]:
        raise AssemblyError(f"{dev.designation or '?'} has no connector fitted to its leads yet.")
    name = name.strip()
    if not name:
        raise AssemblyError("The assembly needs a name.")
    if any(c.name == name for c in cq.get_all_components()):
        raise AssemblyError(f"The library already has a component called {name}.")
    actual.fitted = [f for f in actual.fitted if f.cavities]
    prefix = dev.attributes.get("designation_prefix") or re.sub(r"\d+$", "", dev.designation or "") or "A"
    try:
        cid = cq.create_component(Component(
            name=name, component_type=dp.CTYPE_DEVICE_ASSEMBLY, internal_part_number=internal_part_number.strip(),
            description=f"{dev.component_name} with " + ", ".join(sorted({f.slot for f in actual.fitted})) + " fitted",
            attributes={"designation_prefix": prefix, **dp.device_assembly_attrs(actual)}))
    except cq.InternalPartNumberTaken as exc:
        raise AssemblyError(str(exc)) from exc
    db.execute("UPDATE component_instances SET assembly_component_id = ? WHERE id = ?", (cid, device_id))
    db.commit()
    return cid
