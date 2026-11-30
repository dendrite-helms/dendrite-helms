# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — splices (Phase 6b), logical side.

A splice has no fixed pins: each wire drawn onto it gets a port of its own
(SP1:1, SP1:2, …). Ports are stored as pins of the splice component that
belong to that one instance (pins.instance_id), so wire_connections,
terminals and labels treat them like any pin. A port with no wire left is
removed again. All ports of a splice are one net.

On the logical sheet a splice is drawn as a dot with up to len(PORT_SLOTS)
attach points around it; the library's max_port_count is a rating checked
by DRC, not a drawing limit.

BOM rule (design log section 22): total cross-section of the wires on a
splice strictly greater than the project's splice_bom_threshold_mm2 → BOM
item; otherwise a consumable. Unknown while any of its wires has no type.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.database.connection import db
from app.models.component import ComponentPin
from app.models.net import DrcViolation

# Attach points around the splice dot, in local mm (the dot is at 0, 0).
PORT_SLOTS: list[tuple[float, float]] = [
    (-3.0, 0.0), (3.0, 0.0), (0.0, -3.0), (0.0, 3.0),
    (-3.0, -3.0), (3.0, -3.0), (-3.0, 3.0), (3.0, 3.0),
]

CLASS_BOM = "bom"
CLASS_CONSUMABLE = "consumable"
CLASS_UNKNOWN = "unknown"


def is_splice(instance_id: int | None) -> bool:
    if instance_id is None:
        return False
    row = db.fetchone(
        "SELECT c.component_type FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    return bool(row) and row["component_type"] == "splice"


def splice_instance_ids() -> set[int]:
    return {r["id"] for r in db.fetchall(
        "SELECT ci.id FROM component_instances ci JOIN components c ON c.id = ci.component_id "
        "WHERE c.component_type = 'splice'")}


# ── Ports ─────────────────────────────────────────────────────────────────────

def get_ports(instance_id: int) -> list[ComponentPin]:
    rows = db.fetchall(
        "SELECT * FROM pins WHERE instance_id = ? ORDER BY CAST(pin_number AS INTEGER), pin_number",
        (instance_id,),
    )
    return [ComponentPin(id=r["id"], component_id=r["component_id"], pin_number=r["pin_number"],
                         pin_name=r["pin_name"] or "", gender="unspecified", pin_type="signal",
                         x_offset_mm=r["x_offset_mm"], y_offset_mm=r["y_offset_mm"],
                         instance_id=r["instance_id"]) for r in rows]


def create_port(instance_id: int, x_offset: float, y_offset: float) -> ComponentPin:
    """A new port on the splice at this attach point, numbered with the lowest free number."""
    row = db.fetchone("SELECT component_id FROM component_instances WHERE id = ?", (instance_id,))
    if row is None:
        raise ValueError(f"No component instance {instance_id}")
    used = {p.pin_number for p in get_ports(instance_id)}
    n = 1
    while str(n) in used:
        n += 1
    pid = db.lastrowid(
        "INSERT INTO pins (component_id, pin_number, pin_name, gender, pin_type, "
        "x_offset_mm, y_offset_mm, instance_id) VALUES (?, ?, ?, 'unspecified', 'signal', ?, ?, ?)",
        (row["component_id"], str(n), f"Port {n}", x_offset, y_offset, instance_id),
    )
    return next(p for p in get_ports(instance_id) if p.id == pid)


def move_port(pin_id: int, x_offset: float, y_offset: float) -> None:
    """A port to another attach point (its wire drawn again, §169 item 9c); its number and wire stay."""
    db.execute("UPDATE pins SET x_offset_mm = ?, y_offset_mm = ? WHERE id = ? AND instance_id IS NOT NULL",
               (x_offset, y_offset, pin_id))
    db.commit()


def remove_unused_ports(instance_ids: set[int]) -> int:
    """Delete ports of these splices that no wire ends on any more. Returns how many."""
    if not instance_ids:
        return 0
    marks = ",".join("?" * len(instance_ids))
    cur = db.execute(
        f"""
        DELETE FROM pins WHERE instance_id IN ({marks})
          AND NOT EXISTS (SELECT 1 FROM wire_connections wc
                          WHERE wc.from_pin_id = pins.id OR wc.to_pin_id = pins.id)
        """,
        tuple(instance_ids),
    )
    db.commit()
    return cur.rowcount


# ── BOM classification and checks ─────────────────────────────────────────────

@dataclass
class SpliceInfo:
    instance_id: int
    designation: str
    ports: int
    wire_ids: list[int] = field(default_factory=list)
    total_mm2: float | None = None        # None while any wire has no wire type
    untyped: int = 0
    classification: str = CLASS_UNKNOWN
    threshold_mm2: float = 10.0
    max_total_mm2: float | None = None    # library rating
    max_ports: int | None = None          # library rating

    @property
    def over_rating(self) -> bool:
        return (self.total_mm2 is not None and self.max_total_mm2 is not None
                and self.total_mm2 > self.max_total_mm2)

    @property
    def too_many_ports(self) -> bool:
        return self.max_ports is not None and self.ports > self.max_ports

    @property
    def text(self) -> str:
        """Short form for the Device Tree: '7.0 mm² — Consumable'."""
        if not self.wire_ids:
            return "no wires"
        if self.classification == CLASS_UNKNOWN:
            return f"{self.untyped} wire{'s' if self.untyped != 1 else ''} without type — BOM class unknown"
        label = "BOM item" if self.classification == CLASS_BOM else "Consumable"
        return f"{self.total_mm2:g} mm² — {label}"


def bom_threshold_mm2() -> float:
    try:
        return float(db.get_project_setting("splice_bom_threshold_mm2", 10.0))
    except (TypeError, ValueError):
        return 10.0


def splice_info(instance_id: int) -> SpliceInfo:
    import json
    row = db.fetchone(
        "SELECT ci.designation, c.attributes_json FROM component_instances ci "
        "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    attrs = {}
    try:
        attrs = json.loads(row["attributes_json"] or "{}") if row else {}
    except ValueError:
        pass
    wires = db.fetchall(
        """
        SELECT wc.id, c.attributes_json FROM wire_connections wc
        LEFT JOIN components c ON c.id = wc.wire_type_id
        WHERE wc.from_instance_id = ? OR wc.to_instance_id = ?
        ORDER BY wc.id
        """,
        (instance_id, instance_id),
    )
    total, untyped = 0.0, 0
    for w in wires:
        try:
            xs = json.loads(w["attributes_json"] or "{}").get("cross_section_mm2") if w["attributes_json"] else None
        except ValueError:
            xs = None
        if xs is None:
            untyped += 1
        else:
            total += float(xs)
    info = SpliceInfo(
        instance_id=instance_id, designation=(row["designation"] if row else "") or "?",
        ports=len(get_ports(instance_id)), wire_ids=[w["id"] for w in wires],
        untyped=untyped, threshold_mm2=bom_threshold_mm2(),
        max_total_mm2=attrs.get("max_total_cross_section_mm2"),
        max_ports=attrs.get("max_port_count"),
    )
    if wires and not untyped:
        info.total_mm2 = round(total, 3)
        # Strictly greater than the threshold is a BOM item.
        info.classification = CLASS_BOM if total > info.threshold_mm2 else CLASS_CONSUMABLE
    return info


def splice_drc(sheet_id: int) -> list[DrcViolation]:
    """
    Splices whose main placement is on this sheet: over their cross-section
    or port rating (errors, whatever the BOM class), or not classifiable
    yet because a wire has no type (warning).
    """
    out: list[DrcViolation] = []
    for r in db.fetchall(
        """
        SELECT DISTINCT p.instance_id, p.x_mm, p.y_mm FROM placements p
        JOIN component_instances ci ON ci.id = p.instance_id
        JOIN components c ON c.id = ci.component_id
        WHERE p.sheet_id = ? AND c.component_type = 'splice' AND p.is_main = 1
        """,
        (sheet_id,),
    ):
        info = splice_info(r["instance_id"])
        where = dict(sheet_id=sheet_id, x=r["x_mm"], y=r["y_mm"])
        if info.over_rating:
            out.append(DrcViolation(
                rule="SPLICE_RATING", severity="error",
                message=f"Splice {info.designation}: {info.total_mm2:g} mm² exceeds its rating "
                        f"of {info.max_total_mm2:g} mm².", **where))
        if info.too_many_ports:
            out.append(DrcViolation(
                rule="SPLICE_PORTS", severity="error",
                message=f"Splice {info.designation}: {info.ports} wires, rated for {info.max_ports}.",
                **where))
        if info.wire_ids and info.classification == CLASS_UNKNOWN:
            out.append(DrcViolation(
                rule="SPLICE_BOM", severity="warning",
                message=f"Splice {info.designation}: BOM classification cannot be determined — "
                        f"{info.untyped} wire(s) without a wire type.", **where))
    return out
