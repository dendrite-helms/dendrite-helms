# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a device's built-in connectors on its border (design log §142).

A built-in connector is part of the device's housing, so it is drawn with its
vertical line (spine) on the device box's border, facing out: on the right
edge as drawn normally, on the left mirrored, on the top / bottom turned. Its
spot — the side and the distance of its middle along it — is kept in the
device's placement (pin_layout_json "parts"), so it follows the box when it
is resized, rotated or flipped; dragged, it slides along the border and
round the corners. Without a spot of its own: the right edge, stacked.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF

from app.canvas.items.placement_item import nearest_side, side_point

_OUT = {"left": QPointF(-1, 0), "right": QPointF(1, 0), "top": QPointF(0, -1), "bottom": QPointF(0, 1)}
# the drawing direction the connector's stubs point → (rotation, mirrored left / right)
_POSE = {(1, 0): (0.0, False), (-1, 0): (0.0, True), (0, -1): (270.0, False), (0, 1): (90.0, False)}
GAP_MM = 2.0          # between stacked built-in connectors, and from the box's corner


def _spine_middle(child) -> QPointF:
    return QPointF(child._spine_x, child._body_rect.height() / 2)


def pose(dev, child, side: str, off: float) -> QPointF:
    """
    Turn the connector item `child` to face out of `side` of the device item
    `dev` and return where it goes (its pos) for its spine's middle to be
    `off` mm along that side. The item's rotation / mirror are set here.
    """
    w, h = dev._body_rect.width(), dev._body_rect.height()
    at = dev.mapToScene(side_point(side, off, w, h))
    t = dev.transform()
    out = t.map(_OUT[side]) - t.map(QPointF(0, 0))
    rotation, mirror = _POSE.get((round(out.x()), round(out.y())), (0.0, False))
    pl = child.placement_data
    pl.rotation, pl.mirror_x, pl.mirror_y = rotation, mirror, False
    child._apply_symbol_transform()
    return at - child.transform().map(_spine_middle(child))


_FACING_SIDE = {"left": "left", "right": "right", "up": "top", "down": "bottom"}


def drawn_pose(dev, child) -> QPointF | None:
    """
    On a device drawn from a symbol (§163): turn the connector item to face as
    its spot says and return where it goes; None when the device is a box or
    its symbol has no spot for this slot.
    """
    spot = dev.drawn_spot(child.placement_data.part_slot) if getattr(dev, "is_drawn", False) else None
    if spot is None:
        return None
    point, facing = spot
    at = dev.mapToScene(point)
    t = dev.transform()
    out = t.map(_OUT[_FACING_SIDE[facing]]) - t.map(QPointF(0, 0))
    rotation, mirror = _POSE.get((round(out.x()), round(out.y())), (0.0, False))
    pl = child.placement_data
    pl.rotation, pl.mirror_x, pl.mirror_y = rotation, mirror, False
    child._apply_symbol_transform()
    return at - child.transform().map(_spine_middle(child))


def spot_near(dev, child, pos: QPointF, step: float = 0.5) -> tuple[str, float]:
    """The border spot nearest to where the connector's spine middle would be with the item at pos."""
    local = dev.mapFromScene(pos + child.transform().map(_spine_middle(child)))
    return nearest_side(local.x(), local.y(), dev._body_rect.width(), dev._body_rect.height(), step)


def default_spots(dev, children: list) -> dict[str, tuple[str, float]]:
    """Built-in connectors without a spot of their own: down the right edge, in slot order."""
    out, at = {}, GAP_MM
    for child in sorted(children, key=lambda c: c.placement_data.part_slot):
        length = child._body_rect.height()
        out[child.placement_data.part_slot] = ("right", at + length / 2)
        at += length + GAP_MM
    return out


def needed_height(children: list) -> float:
    """How tall a box must be for these built-in connectors stacked on one edge."""
    return sum(c._body_rect.height() for c in children) + GAP_MM * (len(children) + 1)


def place_on_border(dev, children: list) -> None:
    """Put each built-in connector item on the device item's border, at its spot (see the module notes)."""
    spots = (dev.placement_data.pin_layout or {}).get("parts") or {}
    defaults = default_spots(dev, children)
    for child in children:
        slot = child.placement_data.part_slot
        target = drawn_pose(dev, child)                     # a drawn symbol's own spot (§163)
        if target is None:
            spot = spots.get(slot)
            side, off = (str(spot[0]), float(spot[1])) if isinstance(spot, (list, tuple)) and len(spot) == 2 \
                else defaults[slot]
            target = pose(dev, child, side, off)
        was, child._resizing = child._resizing, True        # no grid snap: the spine sits on the border
        child.setPos(target)
        child._resizing = was


def apply_inner_names(scene) -> None:
    """Built-in connectors of devices ticked "Show built-in connector pin names" write them inside the box (§172)."""
    from app.canvas.items.placement_item import PlacementItem
    from app.database import component_queries as cq
    items = [it for it in scene.items() if isinstance(it, PlacementItem)]
    by_instance = {it.instance_id: it for it in items}
    shown: dict[int, bool] = {}
    for it in items:
        if not it.is_connector or it.placement_data.part_role != "builtin":
            continue
        dev = by_instance.get(it.placement_data.parent_instance_id or -1)
        cid = dev.placement_data.component_id if dev is not None else None
        if cid not in shown:
            comp = cq.get_component(cid) if cid else None
            shown[cid or 0] = bool(comp and comp.attributes.get("show_builtin_pin_names"))
        it.set_inner_names(shown.get(cid or 0, False))
