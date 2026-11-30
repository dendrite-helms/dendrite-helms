# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — instance model.
Dataclasses for VehicleSections, Harnesses, ComponentInstances, and Placements.

Three-layer model:
  Layer 1 — Master Instance  (component_instances table)
             Lives in device tree. Owns designation, section/harness assignment,
             full pin list. Never directly "on" a sheet.
  Layer 2 — Placement        (placements table)
             Graphical view placed on a specific sheet, covering a symbol slot.
             Many placements can share one master instance (multi-part).
  Layer 3 — Sheet            (sheets table)
             Canvas hosting placements.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ── Vehicle Section ───────────────────────────────────────────────────────────

@dataclass
class VehicleSection:
    id: int = 0
    name: str = ""
    description: str = ""
    sort_order: int = 0


# ── Harness ───────────────────────────────────────────────────────────────────

@dataclass
class HarnessData:
    """
    A harness. It does not belong to a vehicle section: a harness typically
    runs through several sections, so there is deliberately no section link.
    """
    id: int = 0
    name: str = ""
    description: str = ""
    sort_order: int = 0


# ── Master Instance ───────────────────────────────────────────────────────────

# Instance color / status states
STATE_NORMAL    = "normal"      # placed and connected
STATE_UNPLACED  = "unplaced"    # master exists, no placements on any sheet
STATE_ORPHANED  = "orphaned"    # all placements deleted after being placed
STATE_WARNING   = "warning"     # DRC issue

@dataclass
class InstanceData:
    """
    Master instance — the authoritative record for one placed component.
    One master per logical component in the design.
    For multi-part components: still one master, multiple Placement rows.
    """
    id: int = 0
    component_id: int = 0
    component_name: str = ""        # denormalized for display
    component_type: str = ""        # denormalized
    sub_type: str | None = None     # denormalized
    designation: str = ""           # e.g. X1, K3, A12
    vehicle_section_id: int | None = None
    harness_id: int | None = None
    location_description: str = ""  # free text: "Engine bay, left side"
    state: str = STATE_UNPLACED
    attributes: dict = field(default_factory=dict)
    # A part of another item (§141): A1-X1 is the built-in connector X1 of A1.
    parent_instance_id: int | None = None
    part_slot: str = ""
    part_role: str = ""                 # builtin / cable_end / fitted / assembly_end (models/device_parts)
    assembly_component_id: int | None = None   # a device placed as this device assembly
    value: str = ""                     # a device's value: its own, else its part's (§175)

    @property
    def tree_label(self) -> str:
        parts = [self.designation or "—"]
        if self.component_name:
            parts.append(self.component_name)
        if self.value:
            parts.append(self.value)
        return "  ".join(parts)

    @property
    def icon_char(self) -> str:
        from app.models.component import icon_for
        return icon_for(self.component_type, self.sub_type)


# ── Placement ─────────────────────────────────────────────────────────────────

@dataclass
class PlacementData:
    """
    One graphical symbol placed on a specific sheet.
    Links to a master InstanceData and a specific symbol slot.
    """
    id: int = 0
    instance_id: int = 0
    sheet_id: int = 0
    slot_index: int = 0         # which symbol slot is shown (0 for first/only)
    x_mm: float = 0.0
    y_mm: float = 0.0
    rotation: float = 0.0       # degrees clockwise
    mirror_x: bool = False      # flipped across the Y axis (left/right mirror)
    mirror_y: bool = False      # flipped across the X axis (top/bottom mirror)
    is_main: bool = True        # True = the "home" placement (double-click target)
    # Denormalized for display, loaded alongside
    component_id: int = 0
    component_name: str = ""
    component_type: str = ""
    sub_type: str | None = None
    designation: str = ""
    symbol_width_mm: float = 10.0
    symbol_height_mm: float = 10.0
    width_override_mm: float | None = None   # per-instance resize, None = use symbol default
    height_override_mm: float | None = None
    dxf_data: str = ""
    pin_coverage: list[int] = field(default_factory=list)   # pin ids covered by this slot
    part_role: str = ""                 # the item is a part of another (§141): "fitted" is shown
    parent_instance_id: int | None = None
    part_slot: str = ""
    # A device's pin layout (§142): this drawing's ({"pins": {no: [side, mm]},
    # "parts": {slot: [side, mm]}}) and the library's pin sides ({no: side}).
    pin_layout: dict = field(default_factory=dict)
    pin_sides: dict = field(default_factory=dict)
    # A device's value as drawn ("" = none, or hidden on this item) and its rating (§175).
    value: str = ""
    rating: str = ""
    # A test contact's chosen pin as drawn under it (§176): its part number when shown, else "".
    pin_text: str = ""


# ── IEC 81346 designation helpers ─────────────────────────────────────────────

# Default prefix per component type (overridden by component.attributes.designation_prefix)
_DEFAULT_PREFIXES: dict[str, str] = {
    "device":     "A",
    "connector":  "X",
    "splice":     "SP",
    "terminal":   "T",
    "wire":       "W",
    "cable":      "W",
    "busbar":     "BB",
    "cable_assembly":  "W",
    "device_assembly": "A",
    "test_contact": "TC",        # test contact (§180; TP before): the set TC1, its contacts TC1.1 …
}


def default_prefix(component_type: str, component_attrs: dict) -> str:
    explicit = component_attrs.get("designation_prefix", "").strip()
    if explicit:
        return explicit
    return _DEFAULT_PREFIXES.get(component_type, "?")


def next_designation(prefix: str, used: set[str]) -> str:
    """Return next available designation for a prefix, e.g. X1, X2, X3..."""
    n = 1
    while True:
        candidate = f"{prefix}{n}"
        if candidate not in used:
            return candidate
        n += 1
