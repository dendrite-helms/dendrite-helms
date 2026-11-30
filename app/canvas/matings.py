# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — which connectors are drawn snapped together (Phase 8c-2,
design log §137).

Connectors are mated while they are snapped together on a logical sheet:
their mating faces meet pin for pin, male on female. The pairs are worked
out from the drawing whenever it changes (refresh_matings, run before nets
are derived) and stored per sheet (database/matings.py), where net
derivation and the checks find them.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF

from app.database import matings as mq

UNMATE_DISTANCE_MM = 10.0     # Unmate: the connector moves this far straight back


def snapped_pairs(items) -> list[tuple]:
    """The pairs of connector PlacementItems whose faces meet where they are now."""
    connectors = [it for it in items if it.is_connector and it.pin_points()]
    out = []
    for i, a in enumerate(connectors):
        faces = a.mating_faces()
        for b in connectors[i + 1:]:
            if a.instance_id != b.instance_id and a.faces_meet(b, faces, QPointF(0, 0)):
                out.append((a, b))
    return out


def _moved_first(a, b) -> tuple:
    """The one just dragged first ("X11 mated with X10")."""
    def moved(it) -> bool:
        return it.press_pos is not None and it.press_pos != it.pos()
    if moved(b) and not moved(a):
        return b, a
    if moved(a) and not moved(b):
        return a, b
    return (a, b) if (a.placement_data.designation or "") >= (b.placement_data.designation or "") else (b, a)


def refresh_matings(scene) -> list[str]:
    """
    Store the open logical sheet's snapped pairs and mark the items; returns
    status notes: "X11 mated with X10.", and on coming apart "X11 unmated
    from X10." — with the names the two sides still share (one net by name
    until Separate from Net splits them).
    """
    from app.canvas.items.placement_item import PlacementItem
    if not getattr(scene, "sheet_id", None) or getattr(scene, "harness_editor", None) is not None:
        return []
    items = [it for it in scene.items() if isinstance(it, PlacementItem)]
    pairs = snapped_pairs(items)
    partner: dict[int, PlacementItem] = {}
    for a, b in pairs:
        partner.setdefault(a.placement_id, b)
        partner.setdefault(b.placement_id, a)
    by_id = {it.placement_id: it for it in items}
    for it in items:
        if it.is_connector:
            it.set_mated_with(partner.get(it.placement_id))
    added, removed = mq.set_sheet_pairs(scene.sheet_id, [(a.placement_id, b.placement_id) for a, b in pairs])
    notes = []
    for pa, pb in sorted(added):
        a, b = _moved_first(by_id[pa], by_id[pb])
        notes.append(f"{a.placement_data.designation} mated with {b.placement_data.designation}.")
    for pa, pb in sorted(removed):
        a, b = by_id.get(pa), by_id.get(pb)
        if a is None or b is None:                     # deleted: nothing to say
            continue
        a, b = _moved_first(a, b)
        note = f"{a.placement_data.designation} unmated from {b.placement_data.designation}."
        shared = mq.shared_names(scene.sheet_id, a.instance_id, b.instance_id)
        if shared:
            n = len(shared)
            note += (f" {n} net{'s' if n != 1 else ''} still share{'' if n != 1 else 's'} a name across them "
                     f"({', '.join(shared[:3])}{' …' if n > 3 else ''}) — Separate from Net splits "
                     f"{'them' if n != 1 else 'it'}.")
        notes.append(note)
    return notes


def scan_project_matings() -> int:
    """
    Once, after the upgrade to schema version 25 (design log §137): find the
    connectors already drawn snapped together on every logical sheet, store
    them as mated and add each pair to its components' Mates with lists, so
    they stay mated under the new rule. Returns how many pairs were found.
    """
    from app.canvas.items.placement_item import PlacementItem
    from app.database.component_queries import get_component, get_pins
    from app.database.connection import db
    from app.database.instance_queries import get_placements_for_sheet
    if db.get_project_setting("matings_from_sheets") != "1":
        return 0
    found = 0
    for sheet in db.fetchall("SELECT id FROM sheets WHERE sheet_type <> 'harness'"):
        items = []
        for pl in get_placements_for_sheet(sheet["id"]):
            if pl.component_type != "connector" or not pl.component_id:
                continue
            comp = get_component(pl.component_id)
            items.append(PlacementItem(pl, pins=get_pins(pl.component_id),
                                       default_gender=comp.attributes.get("gender") if comp else None))
        pairs = snapped_pairs(items)
        mq.set_sheet_pairs(sheet["id"], [(a.placement_id, b.placement_id) for a, b in pairs])
        for a, b in pairs:
            ca, cb = a.placement_data.component_id, b.placement_data.component_id
            if ca and cb and ca != cb:
                try:
                    mq.add_mate(ca, cb)
                except ValueError:
                    pass
        found += len(pairs)
    db.execute("DELETE FROM project_settings WHERE key = 'matings_from_sheets'")
    db.commit()
    return found
