# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — mating connectors (Phase 8c-2, design log §137).

Two parts, as the user decided:

- The library decides which connectors may mate: a connector's "Mates with"
  list (component_mates, one row per pair, both ways). Only connectors with
  the same pin numbers can be listed for each other; gender is not checked
  (hybrid housings). A connector with an empty list mates with nothing.
- Connectors are mated while they are drawn snapped together on a logical
  sheet, and only then. connector_matings holds those pairs; it is worked out
  from the drawing whenever the drawing changes (canvas/matings.py), never set
  by hand. Nets pass through a mated pair pin by pin, as if joined by a wire
  (pin_aliases, used by net derivation).
"""

from __future__ import annotations

from app.database.connection import db


# ── The library's Mates with lists ──────────────────────────────────────────

def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def pin_numbers(component_id: int) -> frozenset[str]:
    return frozenset(r["pin_number"] for r in db.fetchall(
        "SELECT pin_number FROM pins WHERE component_id = ? AND instance_id IS NULL", (component_id,)))


def _is_connector(component_id: int) -> bool:
    r = db.fetchone("SELECT component_type FROM components WHERE id = ?", (component_id,))
    return r is not None and r["component_type"] == "connector"


def mates_of(component_id: int) -> list[int]:
    """The components listed under this one's Mates with, by name."""
    return [r["id"] for r in db.fetchall(
        """
        SELECT c.id FROM component_mates m JOIN components c
          ON c.id = CASE WHEN m.component_a = ? THEN m.component_b ELSE m.component_a END
        WHERE m.component_a = ? OR m.component_b = ?
        ORDER BY c.name
        """, (component_id, component_id, component_id))]


def allowed(component_a: int | None, component_b: int | None) -> bool:
    """May these two components mate (each is in the other's Mates with list)?"""
    if not component_a or not component_b:
        return False
    return db.fetchone("SELECT 1 FROM component_mates WHERE component_a = ? AND component_b = ?",
                       _pair(component_a, component_b)) is not None


def candidates(component_id: int) -> list[tuple[int, str]]:
    """Connectors that can be added to this one's list: the same pin numbers, not listed yet."""
    mine = pin_numbers(component_id)
    listed = set(mates_of(component_id))
    out = []
    for r in db.fetchall("SELECT id, name FROM components WHERE component_type = 'connector' "
                         "AND id <> ? ORDER BY name", (component_id,)):
        if r["id"] not in listed and mine and pin_numbers(r["id"]) == mine:
            out.append((r["id"], r["name"]))
    return out


def add_mate(component_a: int, component_b: int) -> None:
    """List the two for each other. Raises ValueError for anything but two connectors with the same pins."""
    if component_a == component_b:
        raise ValueError("A connector cannot be listed as its own counterpart.")
    if not (_is_connector(component_a) and _is_connector(component_b)):
        raise ValueError("Only connectors are listed under Mates with.")
    if pin_numbers(component_a) != pin_numbers(component_b):
        raise ValueError("Only connectors with the same pin numbers can mate.")
    db.execute("INSERT OR IGNORE INTO component_mates (component_a, component_b) VALUES (?, ?)",
               _pair(component_a, component_b))
    db.commit()


def remove_mate(component_a: int, component_b: int) -> None:
    db.execute("DELETE FROM component_mates WHERE component_a = ? AND component_b = ?",
               _pair(component_a, component_b))
    db.commit()


# ── Pairs drawn snapped together (logical sheets) ───────────────────────────

def sheet_pairs(sheet_id: int) -> set[tuple[int, int]]:
    """The placement pairs stored as snapped together on this sheet."""
    return {(r["placement_a"], r["placement_b"]) for r in db.fetchall(
        "SELECT placement_a, placement_b FROM connector_matings WHERE sheet_id = ?", (sheet_id,))}


def set_sheet_pairs(sheet_id: int, pairs) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
    """Store the sheet's snapped pairs (placement ids); returns (added, removed)."""
    new = {_pair(a, b) for a, b in pairs}
    old = sheet_pairs(sheet_id)
    for a, b in old - new:
        db.execute("DELETE FROM connector_matings WHERE placement_a = ? AND placement_b = ?", (a, b))
    for a, b in new - old:
        db.execute("INSERT OR REPLACE INTO connector_matings (sheet_id, placement_a, placement_b) VALUES (?, ?, ?)",
                   (sheet_id, a, b))
    if new != old:
        db.commit()
    return new - old, old - new


def mated_instances() -> list[tuple[int, int]]:
    """Every mated pair of items (instance ids), wherever they are drawn snapped together."""
    return sorted({_pair(r["a"], r["b"]) for r in db.fetchall(
        """
        SELECT pa.instance_id AS a, pb.instance_id AS b FROM connector_matings m
        JOIN placements pa ON pa.id = m.placement_a JOIN placements pb ON pb.id = m.placement_b
        """) if r["a"] != r["b"]})


def counterpart(instance_id: int) -> int | None:
    for a, b in mated_instances():
        if instance_id in (a, b):
            return b if a == instance_id else a
    return None


def _instance_pins(instance_id: int) -> dict[str, int]:
    return {r["pin_number"]: r["id"] for r in db.fetchall(
        "SELECT p.id, p.pin_number FROM pins p JOIN component_instances ci ON ci.component_id = p.component_id "
        "WHERE ci.id = ? AND p.instance_id IS NULL", (instance_id,))}


def pin_pairs(instance_a: int, instance_b: int) -> list[tuple[str, int, int]]:
    """(pin number, pin id on a, pin id on b) for the pins that meet."""
    pa, pb = _instance_pins(instance_a), _instance_pins(instance_b)
    return [(num, pa[num], pb[num]) for num in sorted(pa, key=_pin_sort) if num in pb]


def _pin_sort(num: str):
    return (0, int(num), "") if num.isdigit() else (1, 0, num)


def pin_aliases() -> dict[tuple, tuple]:
    """
    Net derivation's join keys through mated pairs: each pin key ("pin",
    instance, pin id) of a mated pin → one key shared by the pins that meet
    (X1:1 and X2:1), so the wires on either are one net.
    """
    parent: dict[tuple, tuple] = {}

    def find(k: tuple) -> tuple:
        while parent.get(k, k) != k:
            k = parent[k]
        return k
    def join(ka: tuple, kb: tuple) -> None:
        ka, kb = find(ka), find(kb)
        if ka != kb:
            parent[max(ka, kb)] = min(ka, kb)
    for a, b in mated_instances():
        for _num, pin_a, pin_b in pin_pairs(a, b):
            join(("pin", a, pin_a), ("pin", b, pin_b))
    from app.database.contacts import linked_pins       # a test contact on a pin (§169)
    for ci, cp, ti, tp in linked_pins():
        join(("pin", ci, cp), ("pin", ti, tp))
    return {k: find(k) for k in parent} | {find(k): find(k) for k in parent}


# ── Nets meeting at a pair ───────────────────────────────────────────────────

def _given_net(sheet_id: int, instance_id: int, pin_id: int):
    """The net (id, name) given by the user on the wires at this pin on this sheet, else None."""
    return db.fetchone(
        """
        SELECT n.id, n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id
        WHERE n.sheet_id = ? AND n.name_source <> 'auto'
          AND ((wc.from_instance_id = ? AND wc.from_pin_id = ?) OR (wc.to_instance_id = ? AND wc.to_pin_id = ?))
        ORDER BY wc.id LIMIT 1
        """, (sheet_id, instance_id, pin_id, instance_id, pin_id))


def name_conflicts(sheet_id: int, instance_a: int, instance_b: int) -> list[tuple[str, int, str, int, str]]:
    """
    Pins where both sides have nets with names given by the user that differ:
    (pin number, net id on a, its name, net id on b, its name). Mating them
    asks "connect?" first (design log §137, as joining by name, §126).
    """
    out = []
    for num, pin_a, pin_b in pin_pairs(instance_a, instance_b):
        na, nb = _given_net(sheet_id, instance_a, pin_a), _given_net(sheet_id, instance_b, pin_b)
        if na is not None and nb is not None and na["name"] != nb["name"]:
            out.append((num, na["id"], na["name"], nb["id"], nb["name"]))
    return out


def shared_names(sheet_id: int, instance_a: int, instance_b: int) -> list[str]:
    """Names the user gave that the two sides still share (after unmating: still one net by name)."""
    out = []
    for _num, pin_a, pin_b in pin_pairs(instance_a, instance_b):
        na, nb = _given_net(sheet_id, instance_a, pin_a), _given_net(sheet_id, instance_b, pin_b)
        if na is not None and nb is not None and na["name"] == nb["name"] and na["name"] not in out:
            out.append(na["name"])
    return out


# ── Check ───────────────────────────────────────────────────────────────────

def mating_drc(sheet_id: int) -> list:
    """MATING_NOT_ALLOWED: connectors snapped together whose components do not list each other."""
    from app.models.net import DrcViolation
    out = []
    for r in db.fetchall(
            """
            SELECT ia.designation AS da, ib.designation AS db_, ca.id AS ca, cb.id AS cb,
                   ca.name AS na, cb.name AS nb
            FROM connector_matings m
            JOIN placements pa ON pa.id = m.placement_a JOIN placements pb ON pb.id = m.placement_b
            JOIN component_instances ia ON ia.id = pa.instance_id
            JOIN component_instances ib ON ib.id = pb.instance_id
            JOIN components ca ON ca.id = ia.component_id JOIN components cb ON cb.id = ib.component_id
            WHERE m.sheet_id = ? ORDER BY ia.designation
            """, (sheet_id,)):
        if not allowed(r["ca"], r["cb"]):
            out.append(DrcViolation(
                rule="MATING_NOT_ALLOWED", severity="warning", sheet_id=sheet_id,
                message=f"{r['da'] or '?'} and {r['db_'] or '?'} are snapped together, but {r['na']} and "
                        f"{r['nb']} do not list each other under Mates with (library)."))
    return out


PART_CONNECTOR_ROLES = ("builtin", "cable_end", "fitted", "assembly_end")
_ROLE_TEXT = {"builtin": "built-in connector", "cable_end": "cable end connector",
              "fitted": "fitted connector", "assembly_end": "end connector"}


def part_connector(instance_id: int):
    """
    The row (designation, part_role, parent, parent_id) of a connector that is
    part of a device or a cable assembly, else None. No wire may be drawn
    into such a connector (§146): only its item's own conductors end there.
    """
    marks = ",".join("?" * len(PART_CONNECTOR_ROLES))
    return db.fetchone(
        f"""
        SELECT ci.designation, ci.part_role, par.designation AS parent, par.id AS parent_id
        FROM component_instances ci JOIN component_instances par ON par.id = ci.parent_instance_id
        WHERE ci.id = ? AND ci.part_role IN ({marks})
        """, (instance_id, *PART_CONNECTOR_ROLES))


def part_connector_refusal(instance_id: int) -> str:
    """Why a wire may not be drawn to this item's pins, or "" if it may (§146)."""
    r = part_connector(instance_id)
    if r is None:
        return ""
    return (f"Not drawn there: {r['designation'] or '?'} is the {_ROLE_TEXT[r['part_role']]} of "
            f"{r['parent'] or '?'} — a wire cannot go into it. Snap a mating connector onto it and "
            "draw the wire to that one.")


def device_pin_wired_drc(sheet_id: int) -> list:
    """
    DEVICE_PIN_WIRED (§146): a connector that is part of a device or a cable
    assembly (built-in, its cable's end, fitted, an assembly's end) on this
    sheet with a wire drawn into it that is not its item's own conductor.
    Drawing one is refused; this finds those of older drawings and those
    that got there when something was moved.
    """
    from app.database.wires import ensure_wire_numbers, wire_label
    from app.models.net import DrcViolation
    out = []
    numbers = None
    marks = ",".join("?" * len(PART_CONNECTOR_ROLES))
    for r in db.fetchall(
            f"""
            SELECT DISTINCT ci.id, ci.designation, ci.part_role, par.designation AS parent, par.id AS parent_id
            FROM placements p JOIN component_instances ci ON ci.id = p.instance_id
            JOIN component_instances par ON par.id = ci.parent_instance_id
            WHERE p.sheet_id = ? AND ci.part_role IN ({marks})
            ORDER BY ci.designation
            """, (sheet_id, *PART_CONNECTOR_ROLES)):
        wired = db.fetchall(
            "SELECT id FROM wire_connections WHERE (from_instance_id = ? OR to_instance_id = ?) "
            "AND (owner_instance_id IS NULL OR owner_instance_id != ?) ORDER BY id",
            (r["id"], r["id"], r["parent_id"]))
        if not wired:
            continue
        if numbers is None:
            numbers = ensure_wire_numbers()
        names = sorted({wire_label(numbers.get(w["id"])) or "a wire" for w in wired})
        out.append(DrcViolation(
            rule="DEVICE_PIN_WIRED", severity="error", sheet_id=sheet_id,
            message=f"{r['designation'] or '?'} ({_ROLE_TEXT[r['part_role']]} of {r['parent'] or '?'}) has "
                    f"{', '.join(names)} drawn into it: a wire cannot go into a connector that is part of "
                    f"{r['parent'] or '?'} — snap a mating connector onto it and move the wire to that one."))
    return out
