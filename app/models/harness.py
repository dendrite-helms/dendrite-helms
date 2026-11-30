# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness topology model (harness sheets, Phase 6).

A harness sheet draws one harness as a graph:
  nodes    — connectors (instances from the logical sheets), device /
             busbar reference endpoints (infrastructure a wire lands on
             directly; not part of the harness, no harness BOM entry) and
             breakout points (pure geometry, where the bundle splits)
  segments — bundle sections between two nodes, each with a length the
             engineer types (None until then)
Wires are not drawn here: each wire of the harness is routed automatically
along the segments between the connectors at its ends, and its length is the
sum of those segments' lengths.
"""

from __future__ import annotations

from dataclasses import dataclass, field

NODE_CONNECTOR = "connector"
NODE_BREAKOUT = "breakout"
NODE_DEVICE = "device"     # device / busbar reference endpoint (stays in its section)
NODE_SPLICE = "splice"     # sits on a segment, splitting it into sub-segments
REFERENCE_TYPES = ("device", "busbar")

# WireRoute.status
ROUTE_OK = "ok"                   # routed, every segment has a length
ROUTE_INCOMPLETE = "incomplete"   # routed, some segment has no length yet
ROUTE_UNROUTED = "unrouted"       # an end is loose / not on the sheet / no path
ROUTE_JUMPER = "jumper"           # both ends on the same connector
ROUTE_BLOCKED = "blocked"         # Strict enforcement: untyped wires in the harness
ROUTE_NO_SHEET = "no_sheet"       # the wire's harness has no harness sheet

# WireRoute.length_source: where a length comes from
LENGTH_SEGMENTS = "segments"   # the sum of the segments on the route
LENGTH_DEFAULT = "default"     # a jumper's project default, flagged "Default — verify"
LENGTH_MANUAL = "manual"       # typed by the engineer (jumpers)


@dataclass
class HarnessNodeData:
    id: int = 0
    harness_id: int = 0
    sheet_id: int = 0
    node_type: str = NODE_BREAKOUT
    instance_id: int | None = None
    label: str = ""            # BP1… for breakouts; connectors show their designation
    x: float = 0.0
    y: float = 0.0
    designation: str = ""      # denormalised, connectors only
    component_name: str = ""   # denormalised, connectors only
    position: float | None = None   # splices: 0…1 along the top-level segment they sit on
    hv: bool = False                # an HV connector: drawn with an orange outline (§131)
    component_id: int | None = None  # its part (its views, §163)
    view_flip: bool = False          # its top view seen from the other face (§163)
    hand_angle: float | None = None  # turned by hand (§177): degrees its cable side faces; None = never

    @property
    def display_name(self) -> str:
        return self.designation or self.label or "?"


@dataclass
class HarnessSegmentData:
    id: int = 0
    harness_id: int = 0
    sheet_id: int = 0
    from_node_id: int = 0
    to_node_id: int = 0
    label: str = ""                 # S1, S2… (sub-segments S1a, S1b, S1b-1…)
    length_mm: float | None = None  # None = not set yet
    parent_id: int | None = None    # the segment a splice split this one out of


@dataclass
class WireRoute:
    """How one wire runs through its harness."""
    status: str
    length_mm: float | None = None
    segment_ids: list[int] = field(default_factory=list)
    message: str = ""
    # All wire_connections of the physical wire (several when joined through
    # sheet ports); the route is the same object for each of them.
    connection_ids: list[int] = field(default_factory=list)
    length_source: str = ""
    # Jumpers: the instance both ends are on (set whatever the status, so a
    # jumper withheld by Strict still shows its loop).
    jumper_instance_id: int | None = None

    @property
    def is_jumper(self) -> bool:
        return self.jumper_instance_id is not None

    @property
    def needs_verify(self) -> bool:
        """A default jumper length nobody has confirmed yet."""
        return self.length_mm is not None and self.length_source == LENGTH_DEFAULT

    @property
    def text(self) -> str:
        """Short form for tables: '1250 mm', '200 mm (verify)', or why there is no length."""
        if self.length_mm is not None:
            return f"{self.length_mm:g} mm" + ("  (verify)" if self.needs_verify else "")
        return {
            ROUTE_INCOMPLETE: "length incomplete",
            ROUTE_UNROUTED: "not routed",
            ROUTE_JUMPER: "jumper",
            ROUTE_BLOCKED: "blocked (Strict)",
            ROUTE_NO_SHEET: "no harness sheet",
        }.get(self.status, "")


@dataclass
class WiringTableData:
    """A connector wiring table placed on a harness sheet (Phase 6c)."""
    id: int = 0
    sheet_id: int = 0
    node_id: int = 0
    x: float = 0.0          # top-left corner, mm
    y: float = 0.0
    scale: float = 1.0      # the whole table, text included
    columns: list[str] = field(default_factory=list)   # visible column keys, in order


@dataclass
class WiringRow:
    """One line of a wiring table: a cavity and one wire on it (or none)."""
    cavity: str
    pin_name: str = ""
    cells: dict[str, str] = field(default_factory=dict)   # column key → text
    used: bool = False        # a wire ends on this cavity
    first: bool = True        # first line of its cavity (a cavity with two wires has two)
    hv: bool = False          # HV cavity: highlighted
    verify: bool = False      # its length is a jumper default ("Default — verify")
