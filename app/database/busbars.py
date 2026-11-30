# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — busbars (Phase 8c-1, design log §136).

A busbar is fixed vehicle infrastructure: a library type (prefix BB) whose
holes are its pins, each with a stud size (pins.stud_size), with a current
rating, material and cross-section. It belongs to a vehicle section, never
to a harness, and is listed under Infrastructure in the Device Tree and in
the Infrastructure BOM. One delivered with a harness can also be listed in
that harness's BOM (component_instances.bom_harness_id). Wires end on its
holes with ring terminals.

§137 (spec §4.2): each hole has a position from the bar's end and a
purpose; the current rating is calculated from the cross-section when no
datasheet rating is entered (rating_of); a ring terminal must fit its stud.
"""

from __future__ import annotations

import json

from app.database.connection import db

CTYPE_BUSBAR = "busbar"

# One bare copper bar in open air, 35 °C ambient, the bar at 65 °C (30 K
# rise): cross-section mm² → current A. Typical values after DIN 43671, by
# cross-section only (a thin wide bar carries a little more than a thick
# narrow one of the same area) — an engineering default, like wire_calc.
_CU_OPEN_AIR_A: dict[float, float] = {
    24: 108, 30: 128, 45: 162, 60: 204, 75: 245, 100: 274, 125: 327, 150: 379,
    200: 482, 250: 583, 300: 688, 400: 800, 500: 950, 600: 985, 800: 1240, 1000: 1490,
}
_REFERENCE_RISE_K = 30.0
_ALUMINIUM_FACTOR = 0.78       # DIN 43670 aluminium bars against copper of the same size
MOUNTINGS = {"open_air": "open air", "enclosed": "enclosed"}


def _table_a(cross_section_mm2: float) -> float:
    sizes = sorted(_CU_OPEN_AIR_A)
    if cross_section_mm2 <= 0:
        return 0.0
    if cross_section_mm2 <= sizes[0]:
        return _CU_OPEN_AIR_A[sizes[0]] * (cross_section_mm2 / sizes[0]) ** 0.6
    if cross_section_mm2 >= sizes[-1]:
        return _CU_OPEN_AIR_A[sizes[-1]] * (cross_section_mm2 / sizes[-1]) ** 0.6
    hi = next(i for i, x in enumerate(sizes) if x >= cross_section_mm2)
    a, b = sizes[hi - 1], sizes[hi]
    return _CU_OPEN_AIR_A[a] + (cross_section_mm2 - a) / (b - a) * (_CU_OPEN_AIR_A[b] - _CU_OPEN_AIR_A[a])


def is_aluminium(material: str) -> bool:
    m = (material or "").lower()
    return ("al" in m.replace("tinned", "")) and "cu" not in m


def calculated_rating(attrs: dict, ambient_c: float) -> float:
    """
    The current a busbar carries by its cross-section and material, open air
    or enclosed (× its factor), at this ambient temperature with the bar no
    hotter than its max. temperature: the table's 30 K rise scaled by
    (rise / 30 K)^0.61, the temperature factor of DIN 43671. 0 when the
    ambient is at or above the max. temperature, or there is no cross-section.
    """
    def num(key: str, default: float) -> float:
        try:
            return float(attrs.get(key, default) if attrs.get(key, default) not in (None, "") else default)
        except (TypeError, ValueError):
            return default
    rise = num("max_temperature_c", 105.0) - ambient_c
    base = _table_a(num("cross_section_mm2", 0.0))
    if rise <= 0 or base <= 0:
        return 0.0
    amps = base * (rise / _REFERENCE_RISE_K) ** 0.61
    if is_aluminium(str(attrs.get("material", ""))):
        amps *= _ALUMINIUM_FACTOR
    if attrs.get("mounting") == "enclosed":
        amps *= num("enclosed_factor", 0.8)
    return round(amps)


def rating_of(attrs: dict, ambient_c: float | None = None) -> tuple[float, bool]:
    """The rating the checks use: the datasheet's when entered, else the calculated one (A, calculated?)."""
    try:
        sheet = float(attrs.get("current_rating_a") or 0)
    except (TypeError, ValueError):
        sheet = 0.0
    if sheet > 0:
        return sheet, False
    if ambient_c is None:
        from app.database.wire_type_queries import get_ambient_temp_c
        ambient_c = get_ambient_temp_c()
    return calculated_rating(attrs, ambient_c), True


def calculated_text(attrs: dict, ambient_c: float) -> str:
    """'Calculated: 310 A (enclosed, 85 °C)'."""
    amps = calculated_rating(attrs, ambient_c)
    where = MOUNTINGS.get(str(attrs.get("mounting") or "open_air"), "open air")
    if amps <= 0:
        return f"Calculated: — (needs a cross-section, and a max. temperature above {ambient_c:g} °C)"
    return f"Calculated: {amps:g} A ({where}, {ambient_c:g} °C)"


def stud_diameter(stud_size: str) -> float | None:
    """'M8' → 8.0; None when it is not a metric stud size."""
    s = (stud_size or "").strip().upper()
    try:
        return float(s[1:]) if s.startswith("M") else None
    except ValueError:
        return None


RING_PLAY_MM = 1.0     # a ring's hole may be this much larger than its stud


def ring_fit_problem(inner_diameter_mm: float, stud_size: str) -> str:
    """'' when a ring terminal with this hole fits the stud, else 'too small' / 'too large'."""
    d = stud_diameter(stud_size)
    if d is None or not inner_diameter_mm:
        return ""
    if inner_diameter_mm < d:
        return "too small"
    if inner_diameter_mm > d + RING_PLAY_MM:
        return "too large"
    return ""


def is_busbar(instance_id: int) -> bool:
    r = db.fetchone("SELECT c.component_type FROM component_instances ci JOIN components c "
                    "ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    return r is not None and r["component_type"] == CTYPE_BUSBAR


def bom_harness(instance_id: int) -> int | None:
    r = db.fetchone("SELECT bom_harness_id FROM component_instances WHERE id = ?", (instance_id,))
    return r["bom_harness_id"] if r else None


def set_bom_harness(instance_id: int, harness_id: int | None) -> None:
    """Also list this busbar in a harness's BOM (delivered with it), or not (None)."""
    if not is_busbar(instance_id):
        raise ValueError("Only a busbar can be listed in a harness BOM this way.")
    db.execute("UPDATE component_instances SET bom_harness_id = ? WHERE id = ?", (harness_id, instance_id))
    db.commit()


def busbar_drc(sheet_id: int) -> list:
    """
    For each busbar placed on the sheet:
    BUSBAR_CURRENT: the wires on a hole carry more current, together, than the busbar is rated for.
    BUSBAR_TERMINAL: a wire end on a hole without a ring terminal.
    BUSBAR_RING_SIZE: its ring terminal's hole does not fit the stud (§137).
    The rating is the datasheet's, else the calculated one (rating_of).
    """
    from app.database.wires import ensure_wire_numbers, wire_label
    from app.models.net import DrcViolation
    busbars = db.fetchall(
        "SELECT DISTINCT ci.id, ci.designation, c.id AS component_id, c.name, c.attributes_json "
        "FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
        "JOIN components c ON c.id = ci.component_id WHERE p.sheet_id = ? AND c.component_type = ? "
        "ORDER BY ci.designation", (sheet_id, CTYPE_BUSBAR))
    if not busbars:
        return []
    terminals = {}
    for r in db.fetchall("SELECT id, name, sub_type, attributes_json FROM components "
                         "WHERE component_type = 'terminal'"):
        try:
            inner = float(json.loads(r["attributes_json"] or "{}").get("inner_diameter_mm") or 0)
        except (TypeError, ValueError):
            inner = 0.0
        terminals[r["id"]] = (r["sub_type"], r["name"], inner)
    numbers = ensure_wire_numbers()
    from app.database.wire_type_queries import get_ambient_temp_c
    ambient = get_ambient_temp_c()
    out = []
    for bb in busbars:
        try:
            attrs = json.loads(bb["attributes_json"] or "{}")
        except (TypeError, ValueError):
            attrs = {}
        rating, calculated = rating_of(attrs, ambient)
        desig = bb["designation"] or "?"
        for hole in db.fetchall("SELECT id, pin_number, stud_size FROM pins WHERE component_id = ? "
                                "AND instance_id IS NULL ORDER BY CAST(pin_number AS INTEGER)",
                                (bb["component_id"],)):
            ends = db.fetchall(
                "SELECT id, expected_current_a, from_terminal_id AS terminal FROM wire_connections "
                "WHERE from_instance_id = ? AND from_pin_id = ? "
                "UNION ALL SELECT id, expected_current_a, to_terminal_id FROM wire_connections "
                "WHERE to_instance_id = ? AND to_pin_id = ?", (bb["id"], hole["id"], bb["id"], hole["id"]))
            total = sum(float(e["expected_current_a"] or 0) for e in ends)
            if rating and total > rating:
                out.append(DrcViolation(
                    rule="BUSBAR_CURRENT", severity="warning", sheet_id=sheet_id,
                    message=f"Busbar {desig} hole {hole['pin_number']}: {total:g} A in its wires, more than "
                            f"the {rating:g} A it is rated for ({bb['name']}"
                            f"{', calculated' if calculated else ''})."))
            for e in ends:
                sub, ring_name, inner = terminals.get(e["terminal"], (None, "", 0.0))
                label = wire_label(numbers.get(e["id"])) or "a wire"
                if sub != "ring":
                    out.append(DrcViolation(
                        rule="BUSBAR_TERMINAL", severity="warning", sheet_id=sheet_id,
                        message=f"{label} on busbar {desig} hole {hole['pin_number']} has no ring terminal — "
                                "choose one in Wire Properties (Terminal)."))
                elif problem := ring_fit_problem(inner, hole["stud_size"]):
                    out.append(DrcViolation(
                        rule="BUSBAR_RING_SIZE", severity="warning", sheet_id=sheet_id,
                        message=f"{label} on busbar {desig} hole {hole['pin_number']}: its ring terminal "
                                f"{ring_name} ({inner:g} mm) is {problem} for the {hole['stud_size']} stud."))
    return out
