# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — test contacts (design log §169, part 2).

A test contact is a library part (component_type "test_contact": a Molex
test pin, a Faston, an alligator clip, a banana jack) with one pin and no
length. It is placed as a set: the set is an item of its own (TP1, no symbol
of its own, like a cable assembly) whose contacts are its parts TP1.1 …
TP1.n (part_role "contact", part_slot "1" … "n"), each drawn on its own.

A contact's tip snaps onto any pin of any connector — any gender, any number,
nothing checked: for testing everything is allowed. Which pin it sits on is
worked out from the drawing (canvas/contact_links.py) and kept in
test_contact_links; net derivation joins the contact's pin to that pin
(matings.pin_aliases), so its wire is on that pin's net.

A set is assigned to a harness like any item; its contacts are then listed in
that harness's BOM under "Test contacts" and drawn on its harness sheet. Sets
in no harness are the project's test material. No Qt here.
"""

from __future__ import annotations

from app.database.connection import db
from app.models.instance import InstanceData

ROLE_CONTACT = "contact"
MAX_CONTACTS = 99


def is_test_contact(component_id: int | None) -> bool:
    if not component_id:
        return False
    r = db.fetchone("SELECT component_type FROM components WHERE id = ?", (component_id,))
    return r is not None and r["component_type"] == "test_contact"


def contact_designation(set_designation: str, n: int) -> str:
    return f"{set_designation}.{n}"


def make_contacts(parent: InstanceData, count: int) -> list[InstanceData]:
    """The set's contacts TP1.1 … TP1.count (the ones missing), in its section or harness."""
    from app.database import instance_queries as iq
    if not 1 <= count <= MAX_CONTACTS:
        raise ValueError(f"A set has 1 to {MAX_CONTACTS} contacts.")
    have = {r["part_slot"] for r in db.fetchall(
        "SELECT part_slot FROM component_instances WHERE parent_instance_id = ? AND part_role = ?",
        (parent.id, ROLE_CONTACT))}
    out = []
    for n in range(1, count + 1):
        if str(n) in have:
            continue
        child = InstanceData(component_id=parent.component_id,
                             designation=contact_designation(parent.designation, n),
                             vehicle_section_id=parent.vehicle_section_id, harness_id=parent.harness_id,
                             parent_instance_id=parent.id, part_slot=str(n), part_role=ROLE_CONTACT)
        iq.create_instance(child)
        out.append(child)
    return out


def contacts_of(parent_id: int) -> list[dict]:
    """[{id, designation, slot}] of a set, in order."""
    rows = db.fetchall("SELECT id, designation, part_slot FROM component_instances WHERE parent_instance_id = ? "
                       "AND part_role = ?", (parent_id, ROLE_CONTACT))
    return sorted(({"id": r["id"], "designation": r["designation"], "slot": r["part_slot"]} for r in rows),
                  key=lambda d: int(d["slot"]) if str(d["slot"]).isdigit() else 0)


def contact_pin(component_id: int) -> int | None:
    r = db.fetchone("SELECT id FROM pins WHERE component_id = ? AND instance_id IS NULL ORDER BY id LIMIT 1",
                    (component_id,))
    return r["id"] if r else None


# ── Where the contacts sit (from the drawing) ───────────────────────────────

def sheet_links(sheet_id: int) -> dict[int, tuple[int, int]]:
    """contact placement → (target placement, target pin id) on this sheet."""
    return {r["contact_placement"]: (r["target_placement"], r["target_pin"]) for r in db.fetchall(
        "SELECT contact_placement, target_placement, target_pin FROM test_contact_links WHERE sheet_id = ?",
        (sheet_id,))}


def set_sheet_links(sheet_id: int, links: dict[int, tuple[int, int]]) -> tuple[set[int], set[int]]:
    """Store the sheet's links; returns (contact placements now on a pin, those that came off)."""
    old = sheet_links(sheet_id)
    if old == links:
        return set(), set()
    db.execute("DELETE FROM test_contact_links WHERE sheet_id = ?", (sheet_id,))
    for contact, (target, pin) in links.items():
        db.execute("INSERT INTO test_contact_links (sheet_id, contact_placement, target_placement, target_pin) "
                   "VALUES (?, ?, ?, ?)", (sheet_id, contact, target, pin))
    db.commit()
    on = {c for c, t in links.items() if old.get(c) != t}
    off = {c for c in old if c not in links}
    return on, off


def linked_pins() -> list[tuple[int, int, int, int]]:
    """(contact instance, contact pin id, target instance, target pin id) for every contact on a pin."""
    out = []
    for r in db.fetchall(
            "SELECT pc.instance_id AS ci, c.component_id AS cc, pt.instance_id AS ti, l.target_pin AS tp "
            "FROM test_contact_links l JOIN placements pc ON pc.id = l.contact_placement "
            "JOIN component_instances c ON c.id = pc.instance_id "
            "JOIN placements pt ON pt.id = l.target_placement"):
        pin = contact_pin(r["cc"])
        if pin is not None:
            out.append((r["ci"], pin, r["ti"], r["tp"]))
    return out


def where_on(contact_instance: int) -> str:
    """ "A2-C1:7" — the pin the contact sits on (its first, if drawn on several sheets), or ""."""
    r = db.fetchone(
        "SELECT ti.designation, pn.pin_number FROM test_contact_links l "
        "JOIN placements pc ON pc.id = l.contact_placement JOIN placements pt ON pt.id = l.target_placement "
        "JOIN component_instances ti ON ti.id = pt.instance_id JOIN pins pn ON pn.id = l.target_pin "
        "WHERE pc.instance_id = ? ORDER BY l.sheet_id LIMIT 1", (contact_instance,))
    return f"{r['designation']}:{r['pin_number']}" if r else ""


def loose_contacts() -> list[tuple[str, str]]:
    """(contact designation, sheet name) for every drawn contact whose tip is on no pin."""
    return [(r["designation"], r["name"]) for r in db.fetchall(
        "SELECT ci.designation, s.name FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
        "JOIN components c ON c.id = ci.component_id JOIN sheets s ON s.id = p.sheet_id "
        "WHERE c.component_type = 'test_contact' AND ci.part_role = ? "
        "AND NOT EXISTS (SELECT 1 FROM test_contact_links l WHERE l.contact_placement = p.id) "
        "ORDER BY s.name, ci.designation", (ROLE_CONTACT,))]


def test_material() -> list[dict]:
    """Contacts in no harness, per library part: [{name, part_number, description, contacts: [desig…]}]."""
    by: dict[int, dict] = {}
    for r in db.fetchall(
            "SELECT ci.designation, c.id, c.name, c.part_number, c.description FROM component_instances ci "
            "JOIN components c ON c.id = ci.component_id WHERE c.component_type = 'test_contact' "
            "AND ci.part_role = ? AND ci.harness_id IS NULL ORDER BY ci.designation", (ROLE_CONTACT,)):
        line = by.setdefault(r["id"], {"name": r["name"], "part_number": r["part_number"] or "",
                                       "description": r["description"] or "", "contacts": []})
        line["contacts"].append(r["designation"])
    return list(by.values())


def loose_contact_drc(sheet_id: int) -> list:
    """TEST_CONTACT_LOOSE (warning): a test contact drawn on this sheet whose tip is on no pin."""
    from app.models.net import DrcViolation
    rows = db.fetchall(
        "SELECT ci.designation FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
        "JOIN components c ON c.id = ci.component_id WHERE p.sheet_id = ? AND c.component_type = 'test_contact' "
        "AND ci.part_role = ? AND NOT EXISTS (SELECT 1 FROM test_contact_links l WHERE l.contact_placement = p.id) "
        "ORDER BY ci.designation", (sheet_id, ROLE_CONTACT))
    return [DrcViolation(rule="TEST_CONTACT_LOOSE", severity="warning", sheet_id=sheet_id,
                         message=f"{r['designation']} is on no pin: drag its tip onto the pin it goes on.")
            for r in rows]


# ── The pin chosen for a contact (§176) ─────────────────────────────────────

KEEP = object()          # set_pin: leave this one as it is


def pin_of(contact_instance: int) -> tuple[int | None, bool]:
    """(the chosen pin's terminal component id or None, whether its part number is shown)."""
    r = db.fetchone("SELECT pin_terminal_id, show_pin FROM component_instances WHERE id = ?", (contact_instance,))
    return (r["pin_terminal_id"], bool(r["show_pin"])) if r else (None, False)


def pin_words(terminal_id: int | None) -> str:
    """What is drawn for a chosen pin: its part number, else its name; "" for none."""
    if not terminal_id:
        return ""
    r = db.fetchone("SELECT name, part_number FROM components WHERE id = ?", (terminal_id,))
    return ((r["part_number"] or "").strip() or r["name"] or "") if r else ""


def shown_pin(contact_instance: int) -> str:
    """The text under a contact on the sheet: its chosen pin when shown, else ""."""
    pin, show = pin_of(contact_instance)
    return pin_words(pin) if show else ""


def set_pin(contact_instances: list[int], pin=KEEP, show=KEEP) -> None:
    """
    Give contacts a pin (a terminal component id; None = no pin) and / or the
    Show pin tick, all at once. Refused (ValueError) for anything that is not
    a test contact, or a pin that is not a terminal.
    """
    for iid in contact_instances:
        r = db.fetchone("SELECT ci.designation, ci.part_role, c.component_type FROM component_instances ci "
                        "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (iid,))
        if r is None or r["component_type"] != "test_contact" or r["part_role"] != ROLE_CONTACT:
            raise ValueError(f"{r['designation'] if r else 'That item'} is not a test contact (TP1.1 …).")
    if pin is not KEEP and pin is not None:
        t = db.fetchone("SELECT component_type FROM components WHERE id = ?", (pin,))
        if t is None or t["component_type"] != "terminal":
            raise ValueError("The pin is a terminal from the library.")
    for iid in contact_instances:
        if pin is not KEEP:
            db.execute("UPDATE component_instances SET pin_terminal_id = ? WHERE id = ?", (pin, iid))
        if show is not KEEP:
            db.execute("UPDATE component_instances SET show_pin = ? WHERE id = ?", (1 if show else 0, iid))
    db.commit()


def pin_fit(contact_instance: int, cross_section_mm2: float | None) -> str:
    """Why the contact's chosen pin does not take its wire ("" = it does, or no pin / no wire size)."""
    pin, _show = pin_of(contact_instance)
    if not pin or cross_section_mm2 is None:
        return ""
    r = db.fetchone("SELECT name, attributes_json FROM components WHERE id = ?", (pin,))
    if r is None:
        return ""
    import json
    try:
        attrs = json.loads(r["attributes_json"] or "{}")
    except ValueError:
        attrs = {}
    lo, hi = attrs.get("min_cross_section_mm2"), attrs.get("max_cross_section_mm2")
    try:
        lo_f = float(lo) if lo not in (None, "") else None
        hi_f = float(hi) if hi not in (None, "") else None
    except (TypeError, ValueError):
        return ""
    if (lo_f is not None and cross_section_mm2 < lo_f - 1e-9) or (hi_f is not None and cross_section_mm2 > hi_f + 1e-9):
        rng = f"{lo_f:g}–{hi_f:g} mm²" if lo_f is not None and hi_f is not None else \
            (f"at least {lo_f:g} mm²" if lo_f is not None else f"at most {hi_f:g} mm²")
        return f"its pin {r['name']} takes {rng}, not {cross_section_mm2:g} mm²"
    return ""
