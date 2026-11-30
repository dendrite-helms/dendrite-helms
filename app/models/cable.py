# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — multi-core and HV cables (Phase 8a, design log §107 and
spec §18 / Appendix A).

A cable type in the library lists its conductors (number, colour, cross
section). A cable in the project (C001 …) is an instance of a cable type;
wires drawn on logical sheets are assigned to its conductors and keep their
wire IDs. A conductor's wire type is the cable's core for it: a library wire
of sub-type "cable_conductor" (spec: Wire / Cable Conductor, "via parent
cable"), named CORE-{mm²}mm²-{colour} and made the first time it is needed —
so terminals, current capacity, mm² and colour work as for any wire.

HV cables are a cable sub-type with the extra shield, jacket, electrical and
safety attributes of spec §18. They are drawn orange; no symbol (§107).
"""

from __future__ import annotations

from typing import Any

CTYPE_CABLE = "cable"
SUB_HV_CABLE = "hv_cable"
SUB_CABLE_CONDUCTOR = "cable_conductor"

SHIELDS = ("none", "foil", "braid", "foil+braid")
HV_CLASSES = ("B", "C")

# (key, label, kind, default). Kinds: "mm", "mm2", "c" (°C), "v", "a", "ka",
# "pct", "mohm" (mΩ/m), "pf" (pF/m), "uh" (µH/m), "text", "bool", or a tuple of choices.
FIELDS_CABLE: list[tuple[str, str, Any, Any]] = [
    ("outer_diameter_mm", "Outer diameter", "mm", 0.0),
    ("core_outer_diameter_mm", "Core outer diameter", "mm", 0.0),
    ("core_insulation", "Core insulation", "text", "PVC"),
    ("temperature_rating_c", "Temperature rating", "c", 105.0),
    ("voltage_rating_v", "Voltage rating", "v", 60.0),
    ("twisted_pairs", "Conductors twisted in pairs (1+2, 3+4 …)", "bool", False),
    ("shield", "Shield", SHIELDS, "none"),
    ("drain_wire", "Drain wire", "bool", False),
    ("jacket_material", "Jacket material", "text", "PVC"),
    ("jacket_colour", "Jacket colour", "text", "BK"),
    ("jacket_thickness_mm", "Jacket thickness", "mm", 0.0),
]

FIELDS_HV: list[tuple[str, str, Any, Any]] = [
    ("inner_shield", "Inner shield", SHIELDS, "none"),
    ("inner_shield_material", "Inner shield material", "text", ""),
    ("inner_shield_coverage_pct", "Inner shield coverage", "pct", 0.0),
    ("inner_shield_drain", "Inner shield drain wire", "bool", False),
    ("inner_jacket_material", "Inner jacket material", "text", ""),
    ("inner_jacket_thickness_mm", "Inner jacket thickness", "mm", 0.0),
    ("inner_jacket_colour", "Inner jacket colour", "text", ""),
    ("outer_shield", "Outer shield", SHIELDS, "braid"),
    ("outer_shield_material", "Outer shield material", "text", "Cu tinned"),
    ("outer_shield_coverage_pct", "Outer shield coverage", "pct", 85.0),
    ("outer_shield_drain", "Outer shield drain wire", "bool", False),
    ("outer_shield_current_a", "Outer shield current capacity (fault return)", "a", 0.0),
    ("orange_mandatory", "Orange outer jacket mandatory (ISO 6469-3)", "bool", True),
    ("flame_class", "Flame class", "text", ""),
    ("nominal_voltage_v", "Nominal voltage", "v", 0.0),
    ("test_voltage_v", "Test voltage", "v", 0.0),
    ("dc_resistance_mohm_m", "DC resistance", "mohm", 0.0),
    ("capacitance_pf_m", "Capacitance", "pf", 0.0),
    ("inductance_uh_m", "Inductance", "uh", 0.0),
    ("continuous_current_a", "Continuous current", "a", 0.0),
    ("peak_current_a", "Peak current", "a", 0.0),
    ("short_circuit_current_ka", "Short-circuit current", "ka", 0.0),
    ("hv_safety_class", "HV safety class (ISO 6469)", HV_CLASSES, "B"),
    ("standard", "Standard compliance", "text", ""),
    ("oem_spec", "OEM spec reference", "text", ""),
]

# The usual core colours, in order (DIN 47100-like; demo default).
DEFAULT_COLOURS = ["BN", "BU", "BK", "GY", "WH", "GN", "YE", "RD", "VT", "PK", "OG", "TQ"]


def is_cable_type(component_type: str | None) -> bool:
    return component_type == CTYPE_CABLE


def is_hv(sub_type: str | None) -> bool:
    return sub_type == SUB_HV_CABLE


def fields(sub_type: str | None) -> list[tuple[str, str, Any, Any]]:
    return FIELDS_CABLE + (FIELDS_HV if is_hv(sub_type) else [])


def default_conductors(count: int, cross_section_mm2: float = 0.5) -> list[dict]:
    return [{"no": i + 1, "colour": DEFAULT_COLOURS[i % len(DEFAULT_COLOURS)],
             "cross_section_mm2": cross_section_mm2} for i in range(count)]


def default_attributes(sub_type: str | None = None) -> dict:
    attrs = {key: default for key, _label, _kind, default in fields(sub_type)}
    if is_hv(sub_type):
        attrs.update(jacket_colour="OG", voltage_rating_v=1000.0, shield="none")
        attrs["conductors"] = default_conductors(1, 16.0)
    else:
        attrs["conductors"] = default_conductors(2, 0.5)
    return attrs


def conductors(attrs: dict) -> list[dict]:
    """A cable type's conductors as [{"no", "colour", "cross_section_mm2"}], numbered from 1."""
    out = []
    for i, c in enumerate(attrs.get("conductors") or []):
        try:
            xs = float(c.get("cross_section_mm2") or 0)
        except (TypeError, ValueError, AttributeError):
            xs = 0.0
        no = c.get("no", i + 1) if isinstance(c, dict) else i + 1
        colour = str(c.get("colour", "") if isinstance(c, dict) else "").strip()
        out.append({"no": int(no), "colour": colour, "cross_section_mm2": xs})
    return out


def conductor_text(c: dict) -> str:
    """'2  BU  0.5 mm²'"""
    return f"{c['no']}  {c['colour'] or '—'}  {c['cross_section_mm2']:g} mm²"


def core_name(cross_section_mm2: float, colour: str) -> str:
    return f"CORE-{cross_section_mm2:g}mm²-{(colour or 'NC').strip()}"


def cable_label(number: int | None) -> str:
    return f"C{number:03d}" if number else ""
