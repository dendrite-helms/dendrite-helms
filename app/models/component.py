# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — component model.
Dataclasses for every component type handled in Phase 2.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


# ── Component type constants ──────────────────────────────────────────────────

CTYPE_DEVICE        = "device"
CTYPE_CONNECTOR     = "connector"
CTYPE_WIRE          = "wire"
CTYPE_SPLICE        = "splice"
CTYPE_TERMINAL      = "terminal"
CTYPE_CABLE         = "cable"          # Phase 8
CTYPE_CABLE_ASSEMBLY = "cable_assembly" # Phase 8
CTYPE_BUSBAR        = "busbar"         # Phase 8
CTYPE_DEVICE_ASSEMBLY = "device_assembly"   # Phase 8c-3: a device with connectors fitted (§139)
CTYPE_TEST_CONTACT  = "test_contact"   # §169: a test pin, Faston, clip or jack; placed as a set TP1.1 …

# Sub-types
SUB_HV_CONNECTOR    = "hv_connector"  # Phase 8
SUB_HV_CABLE        = "hv_cable"      # Phase 8
SUB_CABLE_CONDUCTOR = "cable_conductor"
SUB_TERMINAL_SIGNAL = "signal"
SUB_TERMINAL_POWER  = "power"
SUB_TERMINAL_FERRULE = "ferrule"
SUB_TERMINAL_RING   = "ring"
SUB_TERMINAL_FORK   = "fork"

# ── Display metadata ──────────────────────────────────────────────────────────

COMPONENT_TYPES: list[dict] = [
    {"type": CTYPE_DEVICE,      "sub_type": None,                 "label": "Device",          "icon": "📦", "phase": 2},
    {"type": CTYPE_CONNECTOR,   "sub_type": None,                 "label": "Connector (LV)",  "icon": "🔌", "phase": 2},
    {"type": CTYPE_WIRE,        "sub_type": None,                 "label": "Wire",            "icon": "〰", "phase": 2},
    {"type": CTYPE_SPLICE,      "sub_type": None,                 "label": "Splice",          "icon": "◆", "phase": 2},
    {"type": CTYPE_TERMINAL,    "sub_type": SUB_TERMINAL_SIGNAL,  "label": "Signal Terminal", "icon": "⊕", "phase": 2},
    {"type": CTYPE_TERMINAL,    "sub_type": SUB_TERMINAL_POWER,   "label": "Power Terminal",  "icon": "⊕", "phase": 2},
    {"type": CTYPE_TERMINAL,    "sub_type": SUB_TERMINAL_FERRULE, "label": "Ferrule",         "icon": "⊕", "phase": 2},
    {"type": CTYPE_TERMINAL,    "sub_type": SUB_TERMINAL_RING,    "label": "Ring Terminal",   "icon": "⊕", "phase": 2},
    {"type": CTYPE_TERMINAL,    "sub_type": SUB_TERMINAL_FORK,    "label": "Fork Terminal",   "icon": "⊕", "phase": 2},
    {"type": CTYPE_CONNECTOR,   "sub_type": SUB_HV_CONNECTOR,     "label": "Connector (HV)",  "icon": "🔌", "phase": 8},   # no thunder symbol: HV is orange (design log §107)
    {"type": CTYPE_CABLE,       "sub_type": None,                 "label": "Multi-Core Cable", "icon": "📡", "phase": 8},
    {"type": CTYPE_CABLE,       "sub_type": SUB_HV_CABLE,         "label": "HV Cable",        "icon": "📡", "phase": 8},
    # A cable's core: made when a wire is assigned to a conductor (cable_queries.core_type_id).
    {"type": CTYPE_WIRE,        "sub_type": SUB_CABLE_CONDUCTOR,  "label": "Cable Conductor (core)", "icon": "〰", "phase": 8},
    {"type": CTYPE_CABLE_ASSEMBLY, "sub_type": None,              "label": "Cable Assembly",  "icon": "🔗", "phase": 8},
    {"type": CTYPE_DEVICE_ASSEMBLY, "sub_type": None,             "label": "Device Assembly", "icon": "📦", "phase": 8},
    {"type": CTYPE_BUSBAR,      "sub_type": None,                 "label": "Busbar",          "icon": "▬", "phase": 8},
    {"type": CTYPE_TEST_CONTACT, "sub_type": None,                "label": "Test Contact",    "icon": "⊸", "phase": 11},
]

# Harness accessories (Phase 7, app/models/accessory.py)
COMPONENT_TYPES += [
    {"type": "accessory", "sub_type": "conduit",        "label": "Conduit",             "icon": "▭", "phase": 7},
    {"type": "accessory", "sub_type": "sleeve",         "label": "Corrugated Sleeve",   "icon": "▭", "phase": 7},
    {"type": "accessory", "sub_type": "tape",           "label": "Tape",                "icon": "▭", "phase": 7},
    {"type": "accessory", "sub_type": "clamp",          "label": "Clamp",               "icon": "▫", "phase": 7},
    {"type": "accessory", "sub_type": "grommet",        "label": "Grommet",             "icon": "▫", "phase": 7},
    {"type": "accessory", "sub_type": "label",          "label": "ID Tag",              "icon": "▫", "phase": 7},
    {"type": "accessory", "sub_type": "splitter_y",     "label": "TPU Splitter Y",      "icon": "⋎", "phase": 7},
    {"type": "accessory", "sub_type": "splitter_t",     "label": "TPU Splitter T",      "icon": "⊤", "phase": 7},
    {"type": "accessory", "sub_type": "splitter_3axis", "label": "TPU Splitter 3-Axis", "icon": "✳", "phase": 7},
]

PHASE_2_TYPES = [t for t in COMPONENT_TYPES if t["phase"] == 2]
# What the Database Editor offers today: the Phase 2 types, the accessories,
# (8a) the cables and (8b) the HV connector. Cores are made by the program,
# not offered for creating.
LIBRARY_TYPES = [t for t in COMPONENT_TYPES if t["phase"] in (2, 7)
                 or t["type"] in (CTYPE_CABLE, CTYPE_BUSBAR, CTYPE_CABLE_ASSEMBLY, CTYPE_DEVICE_ASSEMBLY,
                                  CTYPE_TEST_CONTACT)
                 or t["sub_type"] == SUB_HV_CONNECTOR]
STUD_SIZES = ["M4", "M5", "M6", "M8", "M10", "M12", "M16"]   # a busbar hole's stud (§136)
# Shown in the component browser (and editable): also the cores the program made.
BROWSER_TYPES = LIBRARY_TYPES + [t for t in COMPONENT_TYPES if t["sub_type"] == SUB_CABLE_CONDUCTOR]


def label_for(component_type: str, sub_type: str | None = None) -> str:
    for ct in COMPONENT_TYPES:
        if ct["type"] == component_type and ct["sub_type"] == sub_type:
            return ct["label"]
    return component_type.capitalize()


def icon_for(component_type: str, sub_type: str | None = None) -> str:
    for ct in COMPONENT_TYPES:
        if ct["type"] == component_type and ct["sub_type"] == sub_type:
            return ct["icon"]
    return "•"


# ── Dataclasses ───────────────────────────────────────────────────────────────

@dataclass
class ComponentPin:
    id: int = 0
    component_id: int = 0
    pin_number: str = ""
    pin_name: str = ""
    gender: str = "unspecified"
    pin_type: str = "signal"
    x_offset_mm: float = 0.0
    y_offset_mm: float = 0.0
    terminal_group_id: int | None = None
    instance_id: int | None = None   # set: a splice port of that instance, not a library pin
    stud_size: str = ""              # busbars (§136): the hole's stud size, M6, M8 …
    position_mm: float | None = None  # busbars (§137): the hole's position from the bar's end
    purpose: str = ""                # busbars (§137): what the hole is for


@dataclass
class ComponentSymbol:
    id: int = 0
    component_id: int = 0
    slot_index: int = 0
    slot_name: str = ""
    dxf_data: str = ""
    pin_coverage: list[int] = field(default_factory=list)
    width_mm: float = 10.0
    height_mm: float = 10.0


@dataclass
class Component:
    id: int = 0
    name: str = ""
    component_type: str = CTYPE_DEVICE
    sub_type: str | None = None
    manufacturer: str = ""
    part_number: str = ""
    description: str = ""
    internal_part_number: str = ""   # the company's own (§140); '' = none, unique when given
    attributes: dict = field(default_factory=dict)
    pins: list[ComponentPin] = field(default_factory=list)
    symbols: list[ComponentSymbol] = field(default_factory=list)

    # ── Attribute helpers ─────────────────────────────────────────────────────

    def get_attr(self, key: str, default: Any = None) -> Any:
        return self.attributes.get(key, default)

    def set_attr(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def attributes_json(self) -> str:
        return json.dumps(self.attributes, ensure_ascii=False)

    @property
    def label(self) -> str:
        return label_for(self.component_type, self.sub_type)

    @property
    def icon(self) -> str:
        return icon_for(self.component_type, self.sub_type)

    @property
    def display_name(self) -> str:
        """Name shown in trees and lists."""
        parts = [self.name]
        if self.manufacturer:
            parts.append(f"[{self.manufacturer}]")
        if self.part_number:
            parts.append(self.part_number)
        return "  ".join(parts)


# ── Default attribute templates ───────────────────────────────────────────────

def default_attributes(component_type: str, sub_type: str | None = None) -> dict:
    """Return a default attribute dict for a new component of the given type."""

    if component_type == CTYPE_CABLE_ASSEMBLY:       # §139: what it is made of in "Parts"
        return {"designation_prefix": "W", "cable_id": None, "length_mm": 1000.0,
                "end_a_id": None, "end_b_id": None, "leads": []}

    if component_type == CTYPE_DEVICE_ASSEMBLY:      # §139: the device and its fitted connectors in "Parts"
        return {"designation_prefix": "", "device_id": None, "fitted": []}

    if component_type == CTYPE_BUSBAR:
        return {
            "designation_prefix": "",
            "num_holes": 4,
            "stud_size": "M8",              # for new holes; each hole has its own (Pin Table)
            "current_rating_a": 0.0,        # from the datasheet; 0 = use the calculated rating (§137)
            "material": "Cu, tinned",
            "cross_section_mm2": 100.0,
            "mounting": "open_air",         # open_air / enclosed (§137)
            "enclosed_factor": 0.8,
            "max_temperature_c": 105.0,     # the bar's highest allowed temperature
        }

    if component_type == CTYPE_DEVICE:
        return {
            "designation_prefix": "",
            "device_config": 1,
            "voltage_rating_v": 12,
            "current_rating_a": 0.0,
            "ip_rating": "",
        }

    if component_type == CTYPE_CONNECTOR:
        return {
            "num_cavities": 1,
            "pitch_mm": 0.0,
            "ip_rating": "",
            "gender": "female",
            "mating_system": "",
        }

    if component_type == CTYPE_WIRE:
        return {
            "cross_section_mm2": 1.5,
            "insulation_material": "PVC",
            "voltage_rating_v": 60,
            "temperature_rating_c": 85,
            "outer_diameter_mm": 0.0,
            "color": "",
        }

    if component_type == CTYPE_SPLICE:
        return {
            "max_total_cross_section_mm2": 25.0,
            "max_port_count": 5,
            "waterproof": False,
        }

    if component_type == "accessory":
        from app.models.accessory import default_attributes as accessory_defaults
        return accessory_defaults(sub_type)

    if component_type == CTYPE_CABLE:
        from app.models.cable import default_attributes as cable_defaults
        return cable_defaults(sub_type)

    if component_type == CTYPE_TERMINAL:
        base = {
            "crimp_tool_ref": "",
            "crimp_height_mm": 0.0,
            "seal_required": False,
            "extraction_tool_ref": "",
            "min_cross_section_mm2": 0.35,
            "max_cross_section_mm2": 1.5,
        }
        if sub_type == SUB_TERMINAL_RING:
            base["inner_diameter_mm"] = 4.0
        return base

    return {}


# ── Terminal Group dataclasses ────────────────────────────────────────────────

@dataclass
class TerminalGroupEntry:
    id: int = 0
    group_id: int = 0
    terminal_component_id: int = 0
    terminal_name: str = ""   # denormalized for display
    min_cross_section_mm2: float = 0.35
    max_cross_section_mm2: float = 1.5


@dataclass
class TerminalGroupSeal:
    id: int = 0
    group_id: int = 0
    min_wire_diameter_mm: float = 0.0
    max_wire_diameter_mm: float = 0.0
    seal_part_number: str = ""


@dataclass
class TerminalGroup:
    id: int = 0
    name: str = ""
    description: str = ""
    connector_family_ref: str = ""
    cavity_plug_part_num: str = ""
    entries: list[TerminalGroupEntry] = field(default_factory=list)
    seals: list[TerminalGroupSeal] = field(default_factory=list)
