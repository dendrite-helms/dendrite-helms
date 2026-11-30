# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness accessories (Phase 7a, spec §6 / §11 / §16).

Library parts (components of type "accessory") that protect or identify a
harness, placed on harness sheets:
  span      conduit, corrugated sleeve, tape — start and end point, along
            one segment or across several segments and breakout points;
  point     clamp, grommet, label — one position on a segment, measured
            from the nearer node;
  splitter  3D-printed TPU splitters (Y, T, 3-axis) — at a breakout point,
            joining conduit pieces; one part per configuration (the part
            number encodes it, e.g. SPL-Y-16-16-20).
All appear in the harness BOM (Phase 7b).
"""

from __future__ import annotations

from dataclasses import dataclass, field

CTYPE_ACCESSORY = "accessory"

ACC_CONDUIT = "conduit"
ACC_SLEEVE = "sleeve"
ACC_TAPE = "tape"
ACC_CLAMP = "clamp"
ACC_GROMMET = "grommet"
ACC_LABEL = "label"
ACC_SPLITTER_Y = "splitter_y"
ACC_SPLITTER_T = "splitter_t"
ACC_SPLITTER_3 = "splitter_3axis"

SPAN_TYPES = (ACC_CONDUIT, ACC_SLEEVE, ACC_TAPE)
POINT_TYPES = (ACC_CLAMP, ACC_GROMMET, ACC_LABEL)
SPLITTER_TYPES = (ACC_SPLITTER_Y, ACC_SPLITTER_T, ACC_SPLITTER_3)

KIND_SPAN, KIND_POINT, KIND_SPLITTER = "span", "point", "splitter"

LABELS = {
    ACC_CONDUIT: "Conduit", ACC_SLEEVE: "Corrugated Sleeve", ACC_TAPE: "Tape",
    ACC_CLAMP: "Clamp", ACC_GROMMET: "Grommet", ACC_LABEL: "ID Tag",
    ACC_SPLITTER_Y: "TPU Splitter Y", ACC_SPLITTER_T: "TPU Splitter T",
    ACC_SPLITTER_3: "TPU Splitter 3-Axis",
}


def kind_of(sub_type: str | None) -> str:
    if sub_type in SPAN_TYPES:
        return KIND_SPAN
    if sub_type in SPLITTER_TYPES:
        return KIND_SPLITTER
    return KIND_POINT


# Attribute fields per sub-type for the Database Editor:
# (key, label, kind, default). kind: "mm", "pct", "deg", "text", or a tuple of choices.
_SPLITTER_FIELDS = [
    ("port_a_id_mm", "Port A inner diameter", "mm", 16.0),
    ("port_b_id_mm", "Port B inner diameter", "mm", 16.0),
    ("port_c_id_mm", "Port C inner diameter", "mm", 16.0),
    ("port_a_insert_mm", "Port A insertion length", "mm", 15.0),
    ("port_b_insert_mm", "Port B insertion length", "mm", 15.0),
    ("port_c_insert_mm", "Port C insertion length", "mm", 15.0),
    ("wall_mm", "Wall thickness", "mm", 2.0),
    ("shore", "TPU Shore hardness", "text", "95A"),
    ("color", "Colour", "text", "BK"),
    ("print_ref", "Print specification (STL / document)", "text", ""),
]

FIELDS: dict[str, list[tuple]] = {
    ACC_CONDUIT: [
        ("inner_diameter_mm", "Inner diameter", "mm", 13.0),
        ("outer_diameter_mm", "Outer diameter", "mm", 16.0),
        ("catalog_length_mm", "Catalogue length", "mm", 0.0),
        ("bend_radius_mm", "Bend radius", "mm", 0.0),
        ("conduit_type", "Type", ("corrugated", "flexible", "rigid", "braided"), "corrugated"),
    ],
    ACC_SLEEVE: [
        ("inner_diameter_mm", "Inner diameter", "mm", 13.0),
        ("outer_diameter_mm", "Outer diameter", "mm", 16.0),
        ("sleeve_type", "Type", ("split", "unsplit"), "split"),
    ],
    ACC_TAPE: [
        ("width_mm", "Width", "mm", 19.0),
        ("thickness_mm", "Thickness", "mm", 0.13),
        ("overlap_pct", "Overlap", "pct", 50.0),
        ("tape_type", "Type", ("PVC", "fabric", "self-amalgamating", "foil"), "PVC"),
    ],
    ACC_CLAMP: [
        ("bundle_min_mm", "Bundle diameter from", "mm", 8.0),
        ("bundle_max_mm", "Bundle diameter to", "mm", 13.0),
        ("hole_diameter_mm", "Mounting hole diameter", "mm", 5.3),
        ("material", "Material", "text", ""),
        ("fixing_type", "Fixing type", ("screw", "push-fit", "adhesive"), "screw"),
    ],
    ACC_GROMMET: [
        ("inner_diameter_mm", "Inner diameter", "mm", 10.0),
        ("outer_diameter_mm", "Outer diameter", "mm", 20.0),
        ("panel_min_mm", "Panel thickness from", "mm", 1.0),
        ("panel_max_mm", "Panel thickness to", "mm", 2.0),
        ("material", "Material", ("rubber", "silicone", "EPDM"), "EPDM"),
    ],
    ACC_LABEL: [
        ("width_mm", "Width", "mm", 9.0),
        ("height_mm", "Height", "mm", 25.0),
        ("print_type", "Print type", ("heat-shrink", "adhesive", "cable tie tag"), "heat-shrink"),
    ],
    ACC_SPLITTER_Y: _SPLITTER_FIELDS[:7] + [("divergence_deg", "Divergence angle", "deg", 30.0)]
                    + _SPLITTER_FIELDS[7:],
    ACC_SPLITTER_T: list(_SPLITTER_FIELDS),
    ACC_SPLITTER_3: list(_SPLITTER_FIELDS),
}


def default_attributes(sub_type: str | None) -> dict:
    return {key: default for key, _label, _kind, default in FIELDS.get(sub_type or "", [])}


def port_diameters(attrs: dict) -> list[float]:
    """A splitter's port inner diameters (A, B, C), those that are set."""
    out = []
    for key in ("port_a_id_mm", "port_b_id_mm", "port_c_id_mm"):
        try:
            value = float(attrs.get(key) or 0)
        except (TypeError, ValueError):
            value = 0.0
        if value > 0:
            out.append(value)
    return out


def number(attrs: dict, key: str) -> float | None:
    try:
        value = float(attrs.get(key) or 0)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def short_label(sub_type: str | None, name: str, attrs: dict) -> str:
    """Short text shown on the sheet: 'Conduit Ø13', 'Tape 19', 'Clamp', 'Y'…"""
    if sub_type in (ACC_CONDUIT, ACC_SLEEVE):
        d = number(attrs, "inner_diameter_mm")
        word = "Conduit" if sub_type == ACC_CONDUIT else "Sleeve"
        return f"{word} Ø{d:g}" if d else word
    if sub_type == ACC_TAPE:
        w = number(attrs, "width_mm")
        return f"Tape {w:g}" if w else "Tape"
    if sub_type in SPLITTER_TYPES:
        return {ACC_SPLITTER_Y: "Y", ACC_SPLITTER_T: "T", ACC_SPLITTER_3: "3D"}[sub_type]
    return LABELS.get(sub_type or "", name)


@dataclass
class AccessoryPlacement:
    """One accessory on a harness sheet."""
    id: int = 0
    sheet_id: int = 0
    harness_id: int = 0
    component_id: int = 0
    kind: str = KIND_SPAN
    # span: the top-level segments it runs along, in order from start_node_id
    path: list[int] = field(default_factory=list)
    start_node_id: int | None = None
    # span: where it starts / ends — distance from the path's start node along
    # the first segment, and from the path's end node back along the last.
    # mm when known (typed, or clicked on a segment with a length), else the
    # fraction of that segment as clicked.
    start_offset_mm: float | None = None
    start_frac: float = 0.0
    end_offset_mm: float | None = None
    end_frac: float = 0.0
    # point: the segment and the node its position is measured from;
    # splitter: node_id is its breakout point
    segment_id: int | None = None
    node_id: int | None = None
    offset_mm: float | None = None
    offset_frac: float = 0.0
    layers: int = 1        # tape: layers on this stretch
    text: str = ""         # label: the printed text
    # denormalised from the component
    sub_type: str = ""
    component_name: str = ""
    part_number: str = ""
    attributes: dict = field(default_factory=dict)

    @property
    def short_label(self) -> str:
        return short_label(self.sub_type, self.component_name, self.attributes)
