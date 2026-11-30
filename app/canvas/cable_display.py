# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — cables shown on a logical sheet (Phase 8a, design log §107):
which wire is which conductor (tooltip), HV conductors in orange, and the
cable markers fitted to their wires. Called after a sheet is loaded and after
every wire sync.
"""

from __future__ import annotations

from app.canvas.sheet_scene import SheetScene


def refresh(scene: SheetScene) -> None:
    from app.canvas.items.cable_marker_item import CableMarkerItem
    from app.canvas.items.wire_item import WireItem
    from app.database import cable_queries as cq
    cables = {c.id: c for c in cq.get_cables()}
    conductors = cq.conductor_map()
    wires = [it for it in scene.items() if isinstance(it, WireItem)]
    by_cable: dict[int, list] = {}
    for w in wires:
        found = conductors.get(w.segment.connection_id)
        cable = cables.get(found[0]) if found else None
        if cable is None or found is None:
            w.set_cable("", False)
            continue
        w.set_cable(f"{cable.label} / {cq.conductor_label(cable, found[1])}  ({cable.type_name})", cable.hv)
        by_cable.setdefault(cable.id, []).append(list(w.segment.points))
    for item in [it for it in scene.items() if isinstance(it, CableMarkerItem)]:
        cable = cables.get(item.cable_id)
        if cable is None:                       # the cable is gone (its wires deleted or taken out)
            scene.removeItem(item)
            continue
        item.text = f"{cable.label}  {cable.type_name}"
        item.hv = cable.hv
        item.set_conductor_paths(by_cable.get(cable.id, []))
