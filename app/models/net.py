# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — net model.
Dataclasses for nets, wire segments, net labels, and sheet ports.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class NetData:
    """Represents a named electrical net in the project."""
    id: int = 0
    name: str = ""
    sheet_id: int | None = None   # None = project-wide (power rail)
    color: str = ""               # optional per-net color override


@dataclass
class Point:
    x: float
    y: float

    def to_tuple(self) -> tuple[float, float]:
        return (self.x, self.y)

    @staticmethod
    def from_tuple(t: tuple[float, float]) -> "Point":
        return Point(t[0], t[1])


@dataclass
class WireSegmentData:
    """
    A drawn wire polyline on a logical sheet.
    points: ordered list of (x, y) mm coordinates.
    net_id: the net this wire belongs to (0 = unassigned).
    """
    id: int = 0
    sheet_id: int = 0
    connection_id: int = 0       # FK to wire_connections (0 = not yet linked to pins)
    net_id: int = 0
    net_name: str = ""           # denormalized for display
    points: list[Point] = field(default_factory=list)
    # Pre-wired (§141): a conductor of this item's attached cable / of this cable
    # assembly — locked: not deleted, cut or dragged on its own; drawn apart.
    owner_instance_id: int | None = None
    # An extension of a flying lead (§145): the device's too, but drawn by the user — not locked.
    extension: bool = False

    @property
    def locked(self) -> bool:
        return self.owner_instance_id is not None and not self.extension

    @property
    def start(self) -> Point | None:
        return self.points[0] if self.points else None

    @property
    def end(self) -> Point | None:
        return self.points[-1] if self.points else None


@dataclass
class NetLabelData:
    """A net label placed on a sheet — same name = same net."""
    id: int = 0
    sheet_id: int = 0
    net_name: str = ""
    x: float = 0.0
    y: float = 0.0
    rotation: float = 0.0        # degrees: 0 (along a horizontal wire) or 270 (vertical, reads upwards)
    text_scale: float | None = None   # own text size factor; None = the sheet's
    show_info: bool = True       # refined style: the wire's ID and type beside the name


# What a sheet port shows on its far side (design log §121).
PORT_SHOWS_ZONE, PORT_SHOWS_NAME = "zone", "name"


@dataclass
class SheetPortData:
    """
    A sheet connector / port (inter-sheet reference).
    Matching port_name on different sheets = electrically connected.
    direction: 'in' | 'out' | 'bidir'
    """
    id: int = 0
    sheet_id: int = 0
    port_name: str = ""
    net_name: str = ""
    direction: str = "bidir"
    x: float = 0.0
    y: float = 0.0
    rotation: float = 0.0
    text_scale: float | None = None   # own text size factor; None = the sheet's
    # The far side shows the matching ports' zones (default for new ports) or the
    # port name (design log §121; ports from older files: the name).
    shows: str = PORT_SHOWS_ZONE


@dataclass
class WireConnectionData:
    """
    An electrical wire linking two specific component pins on a net:
    what wire type carries it, what terminal each end resolves to
    (auto-assigned from the pin's Terminal Group, or manually overridden),
    and the design load current used for enforcement/capacity checks.
    """
    id: int = 0
    net_id: int = 0
    sheet_id: int = 0
    from_instance_id: int | None = None
    from_pin_id: int | None = None
    to_instance_id: int | None = None
    to_pin_id: int | None = None
    wire_type_id: int | None = None
    expected_current_a: float | None = None
    from_terminal_id: int | None = None
    from_terminal_source: str = "none"   # 'auto' | 'manual' | 'none'
    to_terminal_id: int | None = None
    to_terminal_source: str = "none"     # 'auto' | 'manual' | 'none'
    harness_id: int | None = None        # only meaningful when harness_source == 'manual'
    harness_source: str = "auto"         # 'auto' (from its connectors) | 'manual'
    length_mm: float | None = None       # typed jumper length (None = project default)


@dataclass
class DrcViolation:
    """A single design-rule-check violation."""
    rule: str           # short rule identifier
    severity: str       # 'error' | 'warning'
    message: str
    sheet_id: int | None = None
    x: float | None = None
    y: float | None = None
