# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Claude Code rearranges a logical sheet (design log §169, part 1).

    move_items          items moved on their sheet to a place in the user's
                        terms (a zone, columns, beside an item, a position,
                        a shift), as one block with their parts and mated
                        partners; the wires that stretch are routed again
    reroute_wires       wires drawn again by the automatic router, keeping
                        their IDs, nets and properties (a sheet, wires, or the
                        wires of items)
    remove_from_sheet   an item's drawing taken off a sheet; the item stays
                        (grey in the Device Tree, in the BOM)
    place_again         an item on no sheet drawn again (a built-in connector
                        beside its device)

and for reading: `layout_of` (each item's box, zones and pin positions on a
sheet) and `sheet_picture` (a sheet or zones of it as a PNG). Moving uses the
window's own move (move_session), so wires follow as when the user drags;
re-routing uses ai_drawing's router. A wire with no clean path is left as a
move by hand leaves it and named — §169 point 2 relaxes §153 point 3 for wires
that exist; a new wire from `connect` is still refused.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from PySide6.QtCore import QPointF, QRectF

from app.database import operations as ops
from app.database.connection import db
from app.database.operations import Change, OperationRefused
from app.models.net import Point
from app.utils.sheet_zones import row_letter
from app.windows import ai_drawing as ad

CLEAR_MM = 3.0             # inside a zone's or columns' edge
_TOL = 0.05                # a wire end "on" a pin
_SIDES = ("right_of", "left_of", "above", "below")


# ── Places in the user's terms ──────────────────────────────────────────────

def _row_number(text: str, frame) -> int:
    t = str(text).strip().upper()
    for n in range(1, frame.rows + 1):
        if row_letter(n) == t:
            return n
    raise OperationRefused(f'No row "{text}" on this sheet: rows A–{row_letter(frame.rows)} (no I or O).')


def _span(value, frame, rows: bool) -> tuple[int, int]:
    """columns 7, "7", "7-8", [7, 8] / rows "A", "A-D", ["A", "D"] → (first, last)."""
    if isinstance(value, list):
        parts = [str(v) for v in value]
    else:
        parts = [p for p in re.split(r"\s*[-–]\s*", str(value).strip()) if p]
    if not 1 <= len(parts) <= 2:
        example = '"B" or ["B", "D"]' if rows else "7 or [7, 8]"
        raise OperationRefused(f"{'rows' if rows else 'columns'}: one, or the first and last ({example}).")
    if rows:
        nums = [_row_number(p, frame) for p in parts]
    else:
        try:
            nums = [int(p) for p in parts]
        except ValueError:
            raise OperationRefused(f'columns: numbers 1–{frame.columns}, not "{value}".') from None
        for n in nums:
            if not 1 <= n <= frame.columns:
                raise OperationRefused(f"No column {n} on this sheet: columns 1–{frame.columns}.")
    return min(nums), max(nums)


def _zone_rect(frame, zone: str) -> QRectF:
    m = re.fullmatch(r"\s*([A-Za-z]+)\s*(\d+)\s*", str(zone))
    if m is None:
        raise OperationRefused(f'"{zone}": a zone is row letter + column number, e.g. "B7".')
    row, col = _row_number(m.group(1), frame), int(m.group(2))
    if not 1 <= col <= frame.columns:
        raise OperationRefused(f"No column {col} on this sheet: columns 1–{frame.columns}.")
    left, top, _r, _b = frame.inner
    return QRectF(left + (col - 1) * frame.zone_width, top + (row - 1) * frame.zone_height,
                  frame.zone_width, frame.zone_height)


def _cols_rect(frame, first: int, last: int) -> tuple[float, float]:
    left = frame.inner[0]
    return left + (first - 1) * frame.zone_width, left + last * frame.zone_width


def _rows_rect(frame, first: int, last: int) -> tuple[float, float]:
    top = frame.inner[1]
    return top + (first - 1) * frame.zone_height, top + last * frame.zone_height


def _into(lo: float, hi: float, a: float, b: float, what: str, name: str) -> float:
    """The least shift that puts [a, b] inside [lo + CLEAR, hi - CLEAR]."""
    lo, hi = lo + CLEAR_MM, hi - CLEAR_MM
    if b - a > hi - lo + 0.01:
        raise OperationRefused(f"{name} is {b - a:.0f} mm {what}; that place leaves {max(hi - lo, 0):.0f} mm — "
                               "choose more columns / rows, or move fewer items.")
    if a < lo:
        return lo - a
    if b > hi:
        return hi - b
    return 0.0


def _num(value, key: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        raise OperationRefused(f"{key}: a number of mm, not {value!r}.") from None


def offset_for(win, group: QRectF, to, moving: set[int], name: str) -> tuple[float, float, str]:
    """
    (dx, dy, words) moving `group` (the moved items' outline on the open
    sheet) to the place `to` names. `moving`: their instance ids (an item
    beside which they go must be another).
    """
    if not isinstance(to, dict) or not to:
        raise OperationRefused('to: a place — {"zone": "B7"}, {"columns": [7, 8]} (rows optional), '
                               '{"right_of": "A2"} (left_of / above / below, gap_mm, align), '
                               '{"x_mm": 300, "y_mm": 60} or {"dx_mm": 40, "dy_mm": 0}.')
    keys = set(to)
    known = {"zone", "columns", "rows", "x_mm", "y_mm", "dx_mm", "dy_mm", "gap_mm", "align", *_SIDES}
    unknown = sorted(keys - known)
    if unknown:
        raise OperationRefused(f"to: unknown {', '.join(unknown)}.")
    kinds = [k for k, ks in (("zone", {"zone"}), ("columns/rows", {"columns", "rows"}),
                             ("position", {"x_mm", "y_mm"}), ("shift", {"dx_mm", "dy_mm"}),
                             ("beside", set(_SIDES))) if keys & ks]
    if len(kinds) != 1:
        raise OperationRefused("to: one kind of place — a zone, columns / rows, beside an item, a position or a "
                               "shift" + (f" (given: {', '.join(kinds)})" if kinds else "") + ".")
    frame = win._scene.frame
    kind = kinds[0]
    if kind == "zone":
        z = _zone_rect(frame, to["zone"])
        return z.left() + CLEAR_MM - group.left(), z.top() + CLEAR_MM - group.top(), f"to zone {str(to['zone']).upper()}"
    if kind == "columns/rows":
        dx = dy = 0.0
        words = []
        if "columns" in to:
            a, b = _span(to["columns"], frame, rows=False)
            lo, hi = _cols_rect(frame, a, b)
            dx = _into(lo, hi, group.left(), group.right(), "wide", name)
            words.append(f"columns {a}–{b}" if a != b else f"column {a}")
        if "rows" in to:
            a, b = _span(to["rows"], frame, rows=True)
            lo, hi = _rows_rect(frame, a, b)
            dy = _into(lo, hi, group.top(), group.bottom(), "tall", name)
            words.append(f"rows {row_letter(a)}–{row_letter(b)}" if a != b else f"row {row_letter(a)}")
        return dx, dy, "into " + ", ".join(words)
    if kind == "position":
        if "x_mm" not in to or "y_mm" not in to:
            raise OperationRefused("to: a position needs both x_mm and y_mm (the top left of the moved items).")
        x, y = _num(to["x_mm"], "x_mm"), _num(to["y_mm"], "y_mm")
        return x - group.left(), y - group.top(), f"to {x:g}, {y:g} mm"
    if kind == "shift":
        dx, dy = _num(to.get("dx_mm", 0), "dx_mm"), _num(to.get("dy_mm", 0), "dy_mm")
        return dx, dy, f"by {dx:g}, {dy:g} mm"
    side = next(k for k in _SIDES if k in to)
    if len(keys & set(_SIDES)) > 1:
        raise OperationRefused("to: one of right_of, left_of, above, below.")
    other = ops._item(str(to[side]))
    if other["id"] in moving:
        raise OperationRefused(f"{other['designation']} moves too: name an item that stays.")
    rects = [ad._body(i) for i in ad._placement_items(win, ad._family(other["id"]))]
    if not rects:
        raise OperationRefused(f"{other['designation']} is not on {ad._sheet_name(win._current_sheet_id)}.")
    ref = rects[0]
    for r in rects[1:]:
        ref = ref.united(r)
    gap = _num(to.get("gap_mm", ad.GAP_MM), "gap_mm")
    align = str(to.get("align") or "centre").strip().lower()
    if side in ("right_of", "left_of"):
        if align not in ("centre", "center", "top", "bottom"):
            raise OperationRefused("align beside an item: centre, top or bottom.")
        dx = (ref.right() + gap - group.left()) if side == "right_of" else (ref.left() - gap - group.right())
        dy = {"top": ref.top() - group.top(), "bottom": ref.bottom() - group.bottom()}.get(
            align, ref.center().y() - group.center().y())
    else:
        if align not in ("centre", "center", "left", "right"):
            raise OperationRefused("align above or below an item: centre, left or right.")
        dy = (ref.top() - gap - group.bottom()) if side == "above" else (ref.bottom() + gap - group.top())
        dx = {"left": ref.left() - group.left(), "right": ref.right() - group.right()}.get(
            align, ref.center().x() - group.center().x())
    return dx, dy, f"{side.replace('_', ' ')} {other['designation']}"


# ── What moves together ─────────────────────────────────────────────────────

def _root(instance_id: int) -> int:
    """The item that moves when this one does: a part's device — not for a test contact, which moves alone."""
    r = db.fetchone("SELECT parent_instance_id, part_role FROM component_instances WHERE id = ?", (instance_id,))
    if r and r["parent_instance_id"] and r["part_role"] not in ("assembly_end", "contact"):
        return r["parent_instance_id"]
    return instance_id


def _unit(win, instance_ids: set[int]) -> set[int]:
    """The items with their devices, the devices' parts and mated partners (and theirs), on the open sheet."""
    from app.database import matings as mq
    by_placement = {it.placement_id: it.instance_id for it in ad._placement_items(win, _all_ids(win))}
    pairs = mq.sheet_pairs(win._current_sheet_id)
    from app.database import contacts as tc
    contacts_on: dict[int, list[int]] = {}           # a connector's placement → the test contacts on it (§169)
    for c_pl, (t_pl, _pin) in tc.sheet_links(win._current_sheet_id).items():
        ci = by_placement.get(c_pl)
        if ci is not None:
            contacts_on.setdefault(t_pl, []).append(ci)
    placement_of = {v: k for k, v in by_placement.items()}
    out: set[int] = set()
    todo = [_root(i) for i in instance_ids]
    while todo:
        root = todo.pop()
        if root in out:
            continue
        family = ad._family(root) if not _is_contact(root) else {root}
        out |= family
        for member in family:
            out |= set(contacts_on.get(placement_of.get(member, -1), []))
        for a, b in pairs:
            ia, ib = by_placement.get(a), by_placement.get(b)
            for mine, theirs in ((ia, ib), (ib, ia)):
                if mine in family and theirs is not None and _root(theirs) not in out:
                    todo.append(_root(theirs))
    return out


def _is_contact(instance_id: int) -> bool:
    r = db.fetchone("SELECT part_role FROM component_instances WHERE id = ?", (instance_id,))
    return r is not None and r["part_role"] == "contact"


def _all_ids(win) -> set[int]:
    from app.canvas.items.placement_item import PlacementItem
    return {it.instance_id for it in win._scene.items() if isinstance(it, PlacementItem)}


def _names(items) -> list[str]:
    return sorted({it.placement_data.designation or "an item" for it in items}, key=ad.ops_natural)


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _move_refusal(win, moving_items: list, dx: float, dy: float, ignore: set[int] | None = None) -> str:
    """Why the moved items cannot lie there ("" = they can): the frame, the title block, what is there."""
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.wire_item import WireItem
    scene = win._scene
    left, top, right, bottom = scene.frame.inner
    area = QRectF(left, top, right - left, bottom - top).adjusted(-0.01, -0.01, 0.01, 0.01)
    bodies = [(ad._body(it).translated(dx, dy), it) for it in moving_items]
    out = [it for r, it in bodies if not area.contains(r)]
    if out:
        return f"{_and(_names(out))} would be outside the sheet's frame"
    block = scene.title_block_rect()
    if block is not None:
        on = [it for r, it in bodies if r.intersects(block)]
        if on:
            return f"{_and(_names(on))} would lie on the title block"
    ids = {it.instance_id for it in moving_items} | (ignore or set())
    hit: set[str] = set()
    # Against what is there: the drawn symbols only (as the router sees them), not the room kept for
    # labels — a splice 10 mm from a pin is a normal layout (§169 item 9b).
    bodies = [(ad._obstacle(it).translated(dx, dy), it) for it in moving_items]
    for it in scene.items():
        if isinstance(it, PlacementItem) and it.instance_id not in ids:
            b = ad._obstacle(it)
            if any(r.intersects(b) for r, _m in bodies):
                hit.add(it.placement_data.designation or "an item")
    pins = [QPointF(h.x, h.y) for h in scene.pin_hits() if h.instance_id in ids]
    for w in scene.items():
        if not isinstance(w, WireItem):
            continue
        pts = w.segment.points
        if len(pts) < 2:
            continue
        ends_here = any(abs(p.x() - e.x) < _TOL and abs(p.y() - e.y) < _TOL for p in pins for e in (pts[0], pts[-1]))
        if ends_here:
            continue                              # it follows the move
        if any(ad._leg_hits(a, b, r) for a, b in zip(pts, pts[1:]) for r, _m in bodies):
            hit.add(scene.wire_name(w))
    for it in scene.items():
        if type(it).__name__ in ("NetLabelItem", "SheetPortItem"):     # never parentItem(): see ai_drawing._occupied
            if any(r.intersects(it.sceneBoundingRect()) for r, _m in bodies):
                hit.add(_label_words(scene, it) if type(it).__name__ == "NetLabelItem"
                        else f"the sheet port {it.port_data.port_name}")
    if hit:
        return f"the place overlaps {_and(sorted(hit, key=ad.ops_natural))}"
    return ""


# ── move_items ──────────────────────────────────────────────────────────────

def check_turn(rotate, mirror) -> tuple[int | None, bool | None]:
    """rotate 0 / 90 / 180 / 270 (clockwise, from the library's drawing) and mirror (left ↔ right), checked (§176, 14b)."""
    if rotate is not None:
        try:
            rotate = int(rotate)
        except (TypeError, ValueError):
            rotate = -1
        if rotate not in (0, 90, 180, 270):
            raise OperationRefused("rotate: 0, 90, 180 or 270 (degrees clockwise, from how the library draws it).")
    if mirror is not None and not isinstance(mirror, bool):
        raise OperationRefused("mirror: true or false.")
    return rotate, mirror


def turn(win, instance_id: int, rotate: int | None, mirror: bool | None) -> str:
    """
    Turn an item's drawing on the open sheet to `rotate` / `mirror` as R and Y
    do (§176, 14b): its built-in connectors stay on its border, wires on its
    pins follow. Returns the words for the change ("", " turned 90°, mirrored").
    """
    if rotate is None and mirror is None:
        return ""
    found = ad._placement_items(win, {instance_id})
    if not found:
        return ""
    it = found[0]
    if it.placement_data.part_role == "builtin":
        raise OperationRefused(f"{it.placement_data.designation} is a built-in connector: it turns with its device "
                               f"({_designation_of(_root(instance_id))}).")
    pl = it.placement_data
    changed = False
    if mirror is not None and bool(pl.mirror_x) != mirror:
        it.flip_y_axis()
        changed = True
    if rotate is not None:
        while round(pl.rotation) % 360 != rotate:
            it.rotate_clockwise()
            changed = True
    if not changed:
        return ""
    it.snap_to_grid()
    win._on_placement_transformed(it.placement_id, pl.rotation, pl.mirror_x, pl.mirror_y)
    db.commit()
    win._open_sheet(win._current_sheet_id)
    words = []
    if rotate is not None:
        words.append(f"turned {rotate}°")
    if mirror is not None:
        words.append("mirrored" if mirror else "not mirrored")
    return " " + ", ".join(words)


def _wires_on(win, instance_ids: set[int]) -> set[int]:
    """The drawn wires (segment ids) that end on a pin of these items, on the open sheet."""
    pins = [(h.x, h.y) for h in win._scene.pin_hits() if h.instance_id in instance_ids]
    out = set()
    for w in _wire_items(win):
        pts = w.segment.points
        if pts and any(abs(p.x - x) < _TOL and abs(p.y - y) < _TOL for p in (pts[0], pts[-1]) for x, y in pins):
            out.add(w.segment_id)
    return out


def move_items(win, items: list[str], to: dict | None = None, reroute: str = "moved",
               rotate: int | None = None, mirror: bool | None = None) -> list[Change]:
    """Move items on their logical sheet to a place: a zone, columns (and rows), beside an item, a position or a shift — as one block with their parts and mated partners; reroute "moved" (default: the wires that stretch), "all" or "none"; rotate 0/90/180/270 (clockwise, from the library's drawing) and mirror turn each item first (to may then be left out)."""
    if not isinstance(items, list) or not items:
        raise OperationRefused("items: a list of designations to move.")
    if reroute not in ("moved", "all", "none"):
        raise OperationRefused('reroute: "moved", "all" or "none".')
    rotate, mirror = check_turn(rotate, mirror)
    if to is None and rotate is None and mirror is None:
        raise OperationRefused("to: where to move them (or rotate / mirror to turn them where they are).")
    found = [ops._item(str(d)) for d in items]
    sheets = None
    for it in found:
        on = set(ad._sheets_of(_root(it["id"])))
        if not on:
            raise OperationRefused(f"{it['designation']} is not drawn on a logical sheet.")
        sheets = on if sheets is None else sheets & on
    if not sheets:
        raise OperationRefused("The items are not on one sheet — move them sheet by sheet (move_to_sheet carries "
                               "items to another sheet).")
    sheet_id = win._current_sheet_id if win._current_sheet_id in sheets else sorted(sheets)[0]
    ad._open(win, sheet_id)
    turned, extra = "", set()
    if rotate is not None or mirror is not None:          # each item turned where it is, first (§176, 14b)
        for it in found:
            root = _root(it["id"])
            words = turn(win, root, rotate, mirror)
            if words:
                turned = words
                extra |= _wires_on(win, ad._family(root))
    unit = _unit(win, {it["id"] for it in found})
    all_items = ad._placement_items(win, unit)
    roots = [it for it in all_items if not it.placement_data.parent_instance_id
             or it.placement_data.part_role in ("assembly_end", "contact")
             or it.placement_data.parent_instance_id not in unit]
    if not roots:
        raise OperationRefused(f"{', '.join(items)}: nothing of it is drawn on {ad._sheet_name(sheet_id)}.")
    group = all_items[0].sceneBoundingRect()
    for it in all_items[1:]:
        group = group.united(it.sceneBoundingRect())
    name = _and(_names(roots))
    sheet_name = ad._sheet_name(sheet_id)
    if to is None:
        dx, dy, words = 0.0, 0.0, ""
    else:
        dx, dy, words = offset_for(win, group, to, unit, name)
        grid = win._scene.snap_grid_mm or 0.5
        dx, dy = round(dx / grid) * grid, round(dy / grid) * grid
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        if turned:
            why = _move_refusal(win, all_items, 0.0, 0.0)
            if why:
                raise OperationRefused(f"Not turned: {why}.")
            text = f"{name}{turned} on {sheet_name}"
            if reroute != "none" and extra:
                text += _reroute_words(*_reroute(win, sorted(extra)))
            return [Change("change", text, _names(roots))]
        return [Change("change", f"{name} on {sheet_name}: already {words}", _names(roots))]
    why = _move_refusal(win, all_items, dx, dy)
    if why:
        raise OperationRefused(f"Not moved: {why}.")
    text = f"Moved {name}{turned} {words} on {sheet_name}" + _shift(win, roots, dx, dy, reroute, extra)
    return [Change("change", text, _names(roots))]


def _shift(win, roots: list, dx: float, dy: float, reroute: str = "moved", extra: set[int] | None = None) -> str:
    """
    Move these items (their parts follow) by (dx, dy) as a drag does — wires
    stretch or move along — store it, then route the stretched wires again
    ("moved"), all wires ("all") or none. Returns the words for re-routing.
    """
    from app.canvas.move_session import MoveSession
    from app.database.instance_queries import update_placement_position
    scene = win._scene
    sheet_id = win._current_sheet_id
    scene.clearSelection()
    for it in roots:
        it.setSelected(True)
    session = MoveSession(scene, None)
    stretched = {session.wires[i][0].segment_id for (i, _end) in session.follow if i not in session.rigid}
    for it in roots:
        it._dragging = False                    # no grid or mating snap: the offset is on the grid already
        it.setPos(it.pos() + QPointF(dx, dy))
    session.update(QPointF(dx, dy))
    result = session.finish()
    win._on_selection_moved(result)
    for it in roots:
        update_placement_position(it.placement_id, it.placement_data.x_mm, it.placement_data.y_mm)
    scene.clearSelection()
    db.commit()
    win._open_sheet(sheet_id)
    if reroute == "none":
        return ""
    chosen = (stretched | (extra or set())) if reroute == "moved" else {w.segment_id for w in _wire_items(win)}
    done, left = _reroute(win, sorted(chosen))
    return _reroute_words(done, left)


# ── Re-routing ──────────────────────────────────────────────────────────────

def _wire_items(win) -> list:
    from app.canvas.items.wire_item import WireItem
    return [it for it in win._scene.items() if isinstance(it, WireItem)]


def _pin_at(scene, p: Point):
    return next((h for h in scene.pin_hits() if abs(h.x - p.x) < _TOL and abs(h.y - p.y) < _TOL), None)


def _reroute_words(done: list[str], left: list[str]) -> str:
    text = ""
    if done:
        text += f"; wires routed again: {_and(sorted(done, key=ad.ops_natural))}"
    if left:
        text += f"; left as they were: {'; '.join(left)}"
    return text


def _fraction(points: list[Point], at: QPointF) -> float:
    from app.canvas.move_session import nearest_on_polyline
    leg, t, _q = nearest_on_polyline(points, at)
    total = ad._length(points) or 1.0
    run = ad._length(points[:leg + 1]) + t * ad._length(points[leg:leg + 2])
    return run / total


def _at_fraction(points: list[Point], f: float) -> QPointF:
    total, goal = ad._length(points), ad._length(points) * f
    for a, b in zip(points, points[1:]):
        n = ad._length([a, b])
        if goal <= n or b is points[-1]:
            k = goal / n if n else 0.0
            return QPointF(a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k)
        goal -= n
    return QPointF(points[-1].x, points[-1].y) if total else QPointF(points[0].x, points[0].y)


def _label_spot(points: list[Point], vertical: bool, k: int, fraction: float) -> QPointF:
    """
    Where a label goes on a wire drawn again: on its k-th longest leg that runs
    its way (horizontal for a lying label), a little in from the leg's start —
    clear of the items at its ends; on no such leg, as far along as before.
    """
    legs = [(a, b) for a, b in zip(points, points[1:])
            if (abs(a.x - b.x) < 1e-6 if vertical else abs(a.y - b.y) < 1e-6)]
    legs = [lg for lg in legs if ad._length(list(lg)) >= 12.0][1:-1] or \
        [lg for lg in legs if ad._length(list(lg)) >= 12.0]
    if not legs:
        return _at_fraction(points, fraction)
    legs.sort(key=lambda lg: -ad._length(list(lg)))
    a, b = legs[k % len(legs)]
    n = ad._length([a, b])
    t = min(8.0, n / 3) / n
    lo, hi = (a, b) if (a.y <= b.y if vertical else a.x <= b.x) else (b, a)
    return QPointF(lo.x + (hi.x - lo.x) * t, lo.y + (hi.y - lo.y) * t)


def _reroute(win, segment_ids: list[int]) -> tuple[list[str], list[str]]:
    """
    Draw these wires of the open sheet again with the router, each from its
    pin to its pin (IDs, nets and properties stay: only the points change).
    Returns (wires routed again, "W004 (why)" for those left as they were).
    """
    from app.canvas.items.junction_item import JunctionItem
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.move_session import apply_points
    from app.canvas.wire_links import refresh_wire_conflicts, wire_under_label
    from app.database import net_queries as nq
    scene = win._scene
    by_id = {w.segment_id: w for w in _wire_items(win)}
    cabled = {r["connection_id"] for r in db.fetchall("SELECT connection_id FROM cable_conductors")}
    junctions = [j.pos() for j in scene.items() if isinstance(j, JunctionItem)]
    todo, left = [], []
    for sid in segment_ids:
        w = by_id.get(sid)
        if w is None or len(w.segment.points) < 2:
            continue
        pts, name = list(w.segment.points), scene.wire_name(w)
        if w.segment.owner_instance_id:
            continue                          # an item's own pre-wired lead: drawn with the item, not a wire of its own
        if (w.segment.connection_id or 0) in cabled:
            left.append(f"{name} (a cable conductor)")
            continue
        ha, hb = _pin_at(scene, pts[0]), _pin_at(scene, pts[-1])
        if ha is None or hb is None:
            left.append(f"{name} (it ends on a sheet port, a junction or a loose end)")
            continue
        if any(ad._leg_hits(a, b, QRectF(j.x() - 0.05, j.y() - 0.05, 0.1, 0.1))
               for j in junctions for a, b in zip(pts, pts[1:])):
            left.append(f"{name} (carries a junction)")
            continue
        todo.append((w, ha, hb, name))
    labels: dict[int, list] = {}
    for lab in scene.items():
        if isinstance(lab, NetLabelItem):
            under = wire_under_label(scene, lab.pos().x(), lab.pos().y(), horizontal=not lab.is_vertical)
            if under is not None and any(under is t[0] for t in todo):
                labels.setdefault(under.segment_id, []).append(
                    (lab, _fraction(list(under.segment.points), lab.pos())))
    original = {w.segment_id: w.segment for w, *_r in todo}
    done = []
    try:
        for w, *_r in todo:                   # not in the way of their own new routes
            w._segment = replace(w.segment, points=[])
        todo.sort(key=lambda t: abs(t[1].x - t[2].x) + abs(t[1].y - t[2].y))
        for w, ha, hb, name in todo:
            ha = ad.turn_splice_port(win, ha, Point(hb.x, hb.y))     # a splice port faces the other end (9c)
            hb = ad.turn_splice_port(win, hb, Point(ha.x, ha.y))
            pts, why = ad._route(win, ha, hb)
            if pts is None:
                w._segment = original[w.segment_id]
                left.append(f"{name} (no clean path{': ' + why if why else ''})")
                continue
            apply_points(w, pts)
            nq.update_wire_segment_points(w.segment_id, pts)
            for k, (lab, f) in enumerate(labels.get(w.segment_id, [])):
                lab.setPos(_label_spot(pts, lab.is_vertical, k, f))
                nq.update_net_label(lab.label_data)
            done.append(name)
    finally:
        for w, *_r in todo:
            if not w.segment.points:
                w._segment = original[w.segment_id]
    db.commit()
    win._sync_wires()
    refresh_wire_conflicts(scene)
    return done, left


def reroute_wires(win, sheet: str | None = None, wires: list[str] | None = None,
                  items: list[str] | None = None) -> list[Change]:
    """Draw wires again with the automatic router, keeping their IDs, nets and properties: every wire on a sheet, the wires named (W004), or every wire with an end on the items named. A wire without a clean path stays as it is and is named."""
    from app.database.wires import ensure_wire_numbers, wire_label
    given = [x for x in (sheet, wires, items) if x]
    if len(given) != 1:
        raise OperationRefused("reroute_wires: one of sheet, wires or items.")
    if sheet:
        s = ad._sheet(sheet)
        ad._open(win, s["id"])
        chosen = {w.segment_id for w in _wire_items(win)}
    elif wires:
        if not isinstance(wires, list):
            raise OperationRefused("wires: a list of wire IDs (W004).")
        numbers = ensure_wire_numbers()
        want = {str(x).strip().upper() for x in wires}
        conns = {cid for cid, n in numbers.items() if (wire_label(n) or "").upper() in want}
        missing = sorted(want - {(wire_label(numbers.get(c)) or "").upper() for c in conns})
        if missing:
            raise OperationRefused(f"No wire {', '.join(missing)}.")
        rows = db.fetchall(f"SELECT ws.id, ws.sheet_id FROM wire_segments ws JOIN sheets s ON s.id = ws.sheet_id "
                           f"WHERE s.sheet_type != 'harness' AND ws.connection_id IN ({','.join('?' * len(conns))})",
                           tuple(conns))
        sheets = {r["sheet_id"] for r in rows}
        if len(sheets) != 1:
            raise OperationRefused("Those wires are drawn on " + (
                "no logical sheet." if not sheets else "different sheets — re-route them sheet by sheet."))
        ad._open(win, sheets.pop())
        chosen = {r["id"] for r in rows}
    else:
        if not isinstance(items, list):
            raise OperationRefused("items: a list of designations.")
        ids: set[int] = set()
        for d in items:
            ids |= ad._family(_root(ops._item(str(d))["id"]))
        on = None
        for i in {_root(x) for x in ids}:
            s_ = set(ad._sheets_of(i))
            on = s_ if on is None else on & s_
        if not on:
            raise OperationRefused("The items are not drawn on one logical sheet.")
        ad._open(win, win._current_sheet_id if win._current_sheet_id in on else sorted(on)[0])
        pins = [h for h in win._scene.pin_hits() if h.instance_id in ids]
        chosen = {w.segment_id for w in _wire_items(win)
                  if len(w.segment.points) >= 2 and any(
                      abs(h.x - e.x) < _TOL and abs(h.y - e.y) < _TOL
                      for h in pins for e in (w.segment.points[0], w.segment.points[-1]))}
    if not chosen:
        return [Change("change", f"No wires to route again on {ad._sheet_name(win._current_sheet_id)}", [])]
    done, left = _reroute(win, sorted(chosen))
    text = f"Re-routed on {ad._sheet_name(win._current_sheet_id)}" + _reroute_words(done, left)
    return [Change("change", text, sorted(done, key=ad.ops_natural))]


def reroute_after_symbol_change(win, component_ids: set[int]) -> str:
    """A device's drawing changed (use_symbol, set_symbol): its pins moved — the wires on them follow, routed again."""
    if not component_ids:
        return ""
    marks = ",".join("?" * len(component_ids))
    rows = db.fetchall(
        f"SELECT DISTINCT p.sheet_id, ci.id FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
        f"JOIN sheets s ON s.id = p.sheet_id WHERE s.sheet_type != 'harness' AND ci.component_id IN ({marks})",
        tuple(component_ids))
    by_sheet: dict[int, set[int]] = {}
    for r in rows:
        by_sheet.setdefault(r["sheet_id"], set()).add(r["id"])
    words = []
    for sheet_id, ids in sorted(by_sheet.items()):
        from app.database import revisions
        if revisions.lock_refusal(sheet_id):
            continue                         # a locked sheet is not drawn on (§160)
        win._open_sheet(sheet_id)
        win._follow_pins()                   # the ends onto the pins where they are now
        fam = set().union(*(ad._family(i) for i in ids))
        pins = [h for h in win._scene.pin_hits() if h.instance_id in fam]
        chosen = sorted({w.segment_id for w in _wire_items(win) if len(w.segment.points) >= 2 and any(
            abs(h.x - e.x) < _TOL and abs(h.y - e.y) < _TOL for h in pins
            for e in (w.segment.points[0], w.segment.points[-1]))})
        if chosen:
            done, left = _reroute(win, chosen)
            words.append(ad._sheet_name(sheet_id) + _reroute_words(done, left))
    return ("; wires on its pins routed again — " + " | ".join(words)) if words else ""


# ── remove_from_sheet / place_again ─────────────────────────────────────────

def remove_from_sheet(win, items: list[str], sheet: str) -> list[Change]:
    """Take items' drawings off a logical sheet; the items stay (grey in the Device Tree, in the BOM, placed again with place_again). A device goes with its parts; a built-in connector alone stays part of its device."""
    from app.canvas.items.wire_item import WireItem
    if not isinstance(items, list) or not items:
        raise OperationRefused("items: a list of designations.")
    s = ad._sheet(sheet)
    ad._open(win, s["id"])
    found = [ops._item(str(d)) for d in items]
    ids: set[int] = set()
    for it in found:
        fam = ad._family(it["id"])
        here = ad._placement_items(win, fam)
        if not here:
            raise OperationRefused(f"{it['designation']} is not drawn on {s['name']}.")
        ids |= fam
    gone = ad._placement_items(win, ids)
    pins = [h for h in win._scene.pin_hits() if h.instance_id in ids]
    wired = sorted({win._scene.wire_name(w) for w in win._scene.items() if isinstance(w, WireItem)
                    and len(w.segment.points) >= 2 and not w.segment.owner_instance_id and any(
                        abs(h.x - e.x) < _TOL and abs(h.y - e.y) < _TOL for h in pins
                        for e in (w.segment.points[0], w.segment.points[-1]))}, key=ad.ops_natural)
    if wired:
        raise OperationRefused(f"{_and(_names(gone))} on {s['name']}: wires end on {'it' if len(gone) == 1 else 'them'} "
                               f"({_and(wired)}) — delete or move those first.")
    from app.database import matings as mq
    pairs = mq.sheet_pairs(s["id"])
    gone_pl = {it.placement_id for it in gone}
    by_pl = {it.placement_id: it for it in ad._placement_items(win, _all_ids(win))}
    unmated = sorted({by_pl[b if a in gone_pl else a].placement_data.designation for a, b in pairs
                      if (a in gone_pl) != (b in gone_pl) and (b if a in gone_pl else a) in by_pl})
    names = _names([it for it in gone if it.instance_id in {f["id"] for f in found}]) or _names(gone)
    win._delete_placements([it.placement_id for it in gone])
    text = f"{_and(names)} taken off {s['name']}"
    parts_of = [it for it in found if db.fetchone("SELECT parent_instance_id FROM component_instances WHERE id = ? "
                                                  "AND parent_instance_id IS NOT NULL", (it["id"],))]
    if parts_of:
        text += " (still part of " + _and(sorted({_designation_of(_root(p["id"])) for p in parts_of})) + ")"
    else:
        text += " (the item stays in the Device Tree)"
    if unmated:
        text += f"; {_and(unmated)} no longer mated"
    return [Change("change", text, names)]


def _designation_of(instance_id: int) -> str:
    r = db.fetchone("SELECT designation FROM component_instances WHERE id = ?", (instance_id,))
    return r["designation"] if r else "?"


def place_again(win, item: str, sheet: str, to: dict | None = None, near: list[str] | None = None,
                rotate: int | None = None, mirror: bool | None = None) -> list[Change]:
    """Draw an item that is on no sheet again (an item taken off, or a built-in connector left out — it goes onto its device's border): in free space beside near, or at a place as move_items' to; rotate / mirror as move_items."""
    from app.canvas import parts_placing as parts
    from app.database import component_queries as cq
    from app.database import instance_queries as iq
    s = ad._sheet(sheet)
    it = ops._item(str(item))
    if db.fetchone("SELECT 1 FROM placements WHERE instance_id = ?", (it["id"],)):
        where = ", ".join(ad._sheet_name(x) for x in ad._sheets_of(it["id"])) or "a harness sheet"
        raise OperationRefused(f"{it['designation']} is drawn already (on {where}): move_items moves it.")
    ad._open(win, s["id"])
    inst = iq.get_instance(it["id"])
    assert inst is not None
    parent = _root(it["id"])
    if parent != it["id"]:                    # a part: beside its device, which must be here
        if not ad._placement_items(win, {parent}):
            raise OperationRefused(f"{it['designation']} is part of {_designation_of(parent)}, which is not on "
                                   f"{s['name']}: place it where its device is.")
        parts.place_parts(parent, s["id"])
        win._open_sheet(s["id"])
        if not ad._placement_items(win, {it["id"]}):
            raise OperationRefused(f"{it['designation']} could not be placed beside {_designation_of(parent)}.")
        return [Change("add", f"Placed {it['designation']} again on {s['name']} (on {_designation_of(parent)})",
                       [it["designation"]])]
    comp = cq.get_component(inst.component_id)
    assert comp is not None
    rotate, mirror = check_turn(rotate, mirror)
    page = win._scene.page_rect
    win._put_on_sheet(comp, inst, page.right() + 2000, page.bottom() + 2000, True, True)
    win._open_sheet(s["id"])
    turned = turn(win, it["id"], rotate, mirror)          # off the page, before it is measured (§176, 14b)
    family = ad._family(it["id"])
    mine = ad._placement_items(win, family)
    if not mine:
        raise OperationRefused(f"{it['designation']} could not be placed.")
    _settle(win, s, family, mine, to, near, it["designation"])
    return [Change("add", f"Placed {it['designation']} again on {s['name']}{turned}", [it["designation"]])]


def _settle(win, s: dict, family: set[int], mine: list, to, near, desig: str) -> None:
    """Items just put off the page: into free space beside `near`, or at `to`."""
    from app.canvas.items.wire_item import WireItem
    from app.database import instance_queries as iq
    from app.database import net_queries as nq
    owned = ad._owned_connections(family)
    shapes = [it.sceneBoundingRect() for it in mine] + [
        it.sceneBoundingRect() for it in win._scene.items()
        if isinstance(it, WireItem) and it.segment.connection_id in owned]
    footprint = shapes[0]
    for r in shapes[1:]:
        footprint = footprint.united(r)
    if to:
        if near:
            raise OperationRefused("Give near or to, not both.")
        dx, dy, _w = offset_for(win, footprint, to, family, desig)
        grid = win._scene.snap_grid_mm or 0.5
        dx, dy = round(dx / grid) * grid, round(dy / grid) * grid
        why = _move_refusal(win, mine, dx, dy)
        if why:
            raise OperationRefused(f"Not placed there: {why}.")
    else:
        beside = None
        for d in near or []:
            other = ops._item(str(d))
            rects = [ad._body(i) for i in ad._placement_items(win, {other["id"]})]
            if not rects:
                raise OperationRefused(f"{other['designation']} is not on {s['name']}.")
            for r in rects:
                beside = r if beside is None else beside.united(r)
        spot = ad._free_spot(win, footprint, beside, ad._occupied(win, family))
        if spot is None:
            raise OperationRefused(f"No free space on {s['name']} for {desig} "
                                   f"({footprint.width():.0f} × {footprint.height():.0f} mm).")
        dx, dy = spot.x() - footprint.left(), spot.y() - footprint.top()
    marks = ",".join("?" * len(family))
    for r in db.fetchall(f"SELECT id, x_mm, y_mm FROM placements WHERE sheet_id = ? AND instance_id IN ({marks})",
                         (s["id"], *family)):
        iq.update_placement_position(r["id"], r["x_mm"] + dx, r["y_mm"] + dy)
    for seg in nq.get_wire_segments_for_sheet(s["id"]):
        if seg.connection_id in owned:
            nq.update_wire_segment_points(seg.id, [Point(p.x + dx, p.y + dy) for p in seg.points])
    for r in db.fetchall(f"SELECT m.id, m.x_mm, m.y_mm FROM cable_markers m JOIN cables c ON c.id = m.cable_id "
                         f"WHERE m.sheet_id = ? AND c.owner_instance_id IN ({marks})", (s["id"], *family)):
        db.execute("UPDATE cable_markers SET x_mm = ?, y_mm = ? WHERE id = ?",
                   (r["x_mm"] + dx, r["y_mm"] + dy, r["id"]))
    db.commit()
    win._open_sheet(s["id"])


# ── mate_items / unmate_items (§169 point 4a) ───────────────────────────────

def _connector_on(win, item: dict) -> Any:
    r = db.fetchone("SELECT c.component_type FROM component_instances ci JOIN components c ON c.id = ci.component_id "
                    "WHERE ci.id = ?", (item["id"],))
    if r is None or r["component_type"] not in ("connector", "connector_hv"):
        raise OperationRefused(f"{item['designation']} is not a connector: only connectors mate.")
    found = ad._placement_items(win, {item["id"]})
    if not found:
        raise OperationRefused(f"{item['designation']} is not on {ad._sheet_name(win._current_sheet_id)}.")
    return found[0]


def mate_items(win, connector: str, onto: str, join: bool = False) -> list[Change]:
    """Mate two connectors on a logical sheet, as dragging one onto the other does: connector moves (turned if it must be) until its pins meet onto's pin for pin, male on female; the library's Mates with list must list them. join: true when nets with different names on the two sides may be joined (each takes the name on onto)."""
    from app.database import matings as mq
    from app.database import net_queries as nq
    from app.database.instance_queries import update_placement_transform
    a, b = ops._item(str(onto)), ops._item(str(connector))
    if a["id"] == b["id"]:
        raise OperationRefused("A connector does not mate with itself.")
    common = [x for x in ad._sheets_of(_root(a["id"])) if x in ad._sheets_of(_root(b["id"]))]
    if not common:
        raise OperationRefused(f"{b['designation']} and {a['designation']} are not drawn on one logical sheet.")
    sheet_id = win._current_sheet_id if win._current_sheet_id in common else common[0]
    ad._open(win, sheet_id)
    ia, ib = _connector_on(win, a), _connector_on(win, b)
    if (ib.placement_data.part_role == "builtin" and ia.placement_data.part_role != "builtin"):
        ia, ib, a, b = ib, ia, b, a          # a built-in connector stays on its device: the other one moves
    sheet_name = ad._sheet_name(sheet_id)
    pair = tuple(sorted((ia.placement_id, ib.placement_id)))
    if pair in mq.sheet_pairs(sheet_id):
        return [Change("change", f"{b['designation']} is mated with {a['designation']} already", [b["designation"]])]
    ca, cb = ia.placement_data.component_id, ib.placement_data.component_id
    if not mq.allowed(ca, cb):
        listed = mq.mates_of(cb or 0)
        why = (f"{ib.placement_data.component_name} has no Mates with list" if not listed else
               f"{ib.placement_data.component_name} does not list {ia.placement_data.component_name} under Mates with")
        raise OperationRefused(f"{b['designation']} does not mate with {a['designation']}: {why} (add_mate, a "
                               "library change, lists them for each other).")
    theirs = ia.mating_faces()
    mine0 = ib.mating_faces()
    if set(theirs) != set(mine0):
        raise OperationRefused(f"{b['designation']} and {a['designation']} do not have the same pins "
                               f"({len(mine0)} and {len(theirs)}): they cannot meet pin for pin.")
    from app.database import contacts as tc
    by_pl = {it.placement_id: it.placement_data.designation for it in ad._placement_items(win, _all_ids(win))}
    for side in (ia, ib):                          # test contacts in its cavities: nothing can mate (§169)
        on = sorted((by_pl.get(c, "?") for c, (t, _p) in tc.sheet_links(sheet_id).items()
                     if t == side.placement_id), key=ad.ops_natural)
        if on:
            raise OperationRefused(f"{_and(on)} {'sits' if len(on) == 1 else 'sit'} in "
                                   f"{side.placement_data.designation}'s cavities: move "
                                   f"{'it' if len(on) == 1 else 'them'} off first (move_items).")
    conflicts = mq.name_conflicts(sheet_id, ia.instance_id, ib.instance_id)
    if conflicts and not join:
        lines = "; ".join(f"pin {num}: {theirs_name} / {mine}" for num, _x, theirs_name, _y, mine in conflicts[:6])
        raise OperationRefused(f"Mating {b['designation']} with {a['designation']} joins nets with different names "
                               f"({lines}). Ask the user; send join: true to connect them — each takes the name on "
                               f"{a['designation']}.")
    pl = ib.placement_data
    start = (pl.rotation, pl.mirror_x, pl.mirror_y)
    ref = sorted(theirs)[0]
    found = None
    tries = [start] + [(r, mx, False) for mx in (False, True) for r in (0.0, 90.0, 180.0, 270.0)
                       if (r, mx, False) != start]
    for rot, mx, my in tries:
        pl.rotation, pl.mirror_x, pl.mirror_y = rot, mx, my
        ib._apply_symbol_transform()
        local = ib.mating_faces(QPointF(0, 0))
        target = theirs[ref][0] - local[ref][0]
        if ib.faces_meet(ia, ib.mating_faces(target), QPointF(0, 0)):
            found = (rot, mx, my, target)
            break
    pl.rotation, pl.mirror_x, pl.mirror_y = start
    ib._apply_symbol_transform()
    if found is None:
        genders = {g for _t, _d, g in mine0.values()} | {g for _t, _d, g in theirs.values()}
        why = "both have pins of the same gender" if genders in ({"male"}, {"female"}) else \
            "their pins cannot be lined up face to face"
        raise OperationRefused(f"{b['designation']} cannot be snapped onto {a['designation']}: {why}.")
    rot, mx, my, target = found
    turned = (rot, mx, my) != start
    if turned:
        pl.rotation, pl.mirror_x, pl.mirror_y = rot, mx, my
        ib._apply_symbol_transform()
        update_placement_transform(ib.placement_id, rot, mx, my)
        win._follow_pins()
        ad._open(win, sheet_id)
        win._open_sheet(sheet_id)
        ia, ib = _connector_on(win, a), _connector_on(win, b)
    dx, dy = target.x() - ib.pos().x(), target.y() - ib.pos().y()
    unit = _unit(win, {b["id"]})
    unit_items = ad._placement_items(win, unit)
    stays = _unit(win, {a["id"]})
    others_ok = [it for it in unit_items if it.instance_id not in stays]
    why = _move_refusal(win, others_ok, dx, dy, ignore=stays)
    if why:
        raise OperationRefused(f"Not mated: {why}.")
    for _num, _net_a, name_a, net_b, _name_b in conflicts:
        try:
            nq.rename_net(net_b, name_a, join=True)
        except ValueError:
            pass                                    # joined already, through an earlier pin
    roots = [it for it in unit_items if not it.placement_data.parent_instance_id
             or it.placement_data.part_role == "assembly_end" or it.placement_data.parent_instance_id not in unit]
    words = _shift(win, roots, dx, dy)
    if tuple(sorted((ia.placement_id, ib.placement_id))) not in mq.sheet_pairs(sheet_id):
        raise OperationRefused(f"{b['designation']} did not snap onto {a['designation']}.")
    text = f"Mated {b['designation']} with {a['designation']} on {sheet_name}" + (" (turned to face it)" if turned else "")
    if conflicts:
        text += f"; {len(conflicts)} net{'s' if len(conflicts) != 1 else ''} joined"
    return [Change("change", text + words, [b["designation"], a["designation"]])]


def unmate_items(win, connector: str) -> list[Change]:
    """Pull a mated connector straight back from its counterpart (as right-click → Unmate); its wires are routed again."""
    from app.canvas.matings import UNMATE_DISTANCE_MM
    from app.database import matings as mq
    it = ops._item(str(connector))
    on = ad._sheets_of(_root(it["id"]))
    if not on:
        raise OperationRefused(f"{it['designation']} is not drawn on a logical sheet.")
    for sheet_id in on:
        ad._open(win, sheet_id)
        item = _connector_on(win, it)
        partner = getattr(item, "mated_with", None)
        if partner is None:
            continue
        other = partner.placement_data.designation
        mover, still = (partner, item) if item.placement_data.part_role == "builtin" else (item, partner)
        faces = mover.mating_faces()
        _tip, d, _g = next(iter(faces.values()))
        unit = ad._family(_root(mover.instance_id))      # its device and parts, not its counterpart
        roots = [x for x in ad._placement_items(win, unit) if not x.placement_data.parent_instance_id
                 or x.placement_data.parent_instance_id not in unit]
        words = _shift(win, roots, -d.x() * UNMATE_DISTANCE_MM, -d.y() * UNMATE_DISTANCE_MM)
        pair = tuple(sorted((item.placement_id, partner.placement_id)))
        if pair in mq.sheet_pairs(sheet_id):
            raise OperationRefused(f"{it['designation']} could not be pulled off {other}.")
        return [Change("change", f"Unmated {mover.placement_data.designation} from "
                                 f"{still.placement_data.designation} on {ad._sheet_name(sheet_id)}" + words,
                       [it["designation"]])]
    raise OperationRefused(f"{it['designation']} is not mated.")


# ── put_contact (§169 point 4) ──────────────────────────────────────────────

# Pointing left is mirrored, not turned 180°: a mirrored item's texts stay readable (_draw_text).
_WAY_TO_ROTATION = {(1, 0): (0.0, False), (0, 1): (90.0, False), (-1, 0): (0.0, True), (0, -1): (270.0, False)}


def _contact_target(win, item: dict) -> Any:
    """The connector or device a test contact goes on, drawn on the open sheet (§169, §176)."""
    found = ad._placement_items(win, {item["id"]})
    target = next((it for it in found if it.takes_contacts), None)
    if target is None:
        if found:
            raise OperationRefused(f"{item['designation']} is not a connector or a device: a test contact goes on "
                                   "a connector's or a device's pin.")
        raise OperationRefused(f"{item['designation']} is not on {ad._sheet_name(win._current_sheet_id)}.")
    return target


def put_contact(win, contact: str, pin: str) -> list[Change]:
    """Put a test contact's tip on a connector pin ("X6:2") or a device pin ("R2:1") — any pin, nothing checked; it is turned to point into the pin and its wire joins that pin's net. A device pin's wires move onto the contact (a device pin holds wires or a test contact): the same wires, routed again from the contact."""
    from app.database import contacts as tc
    from app.database.instance_queries import update_placement_transform
    c = ops._item(str(contact))
    if not _is_contact(c["id"]):
        raise OperationRefused(f"{c['designation']} is not a test contact (TP1.1 …): place_item places a set.")
    target_id, target_desig, number = ad._pin(pin)
    common = [x for x in ad._sheets_of(c["id"]) if x in ad._sheets_of(_root(target_id))]
    if not common:
        raise OperationRefused(f"{c['designation']} and {target_desig} are not drawn on one logical sheet.")
    sheet_id = win._current_sheet_id if win._current_sheet_id in common else common[0]
    ad._open(win, sheet_id)
    item = ad._placement_items(win, {c["id"]})[0]
    target = _contact_target(win, {"id": target_id, "designation": target_desig})
    faces = target.contact_faces()
    if number not in faces:
        raise OperationRefused(f"{target_desig} has no pin {number}.")
    on_device = not target.is_connector
    if on_device:
        from app.database import net_queries as nq
        pin_point = faces[number][0]
        for w in _wire_items(win):
            pts = w.segment.points
            if w.segment.locked and pts and any(abs(p.x - pin_point.x()) < _TOL and abs(p.y - pin_point.y()) < _TOL
                                                for p in (pts[0], pts[-1])):
                raise OperationRefused(f"{target_desig}:{number} has the device's own cable conductor on it "
                                       f"({nq.locked_wire_owner(w.segment_id)}): a test contact cannot go there.")
    partner = getattr(target, "mated_with", None)
    if partner is not None:
        other = partner.placement_data.designation
        raise OperationRefused(f"{target_desig} is mated with {other}: its cavities are taken — put the contact on "
                               f"{other}'s pin, or unmate first (unmate_items).")
    face, d, _g = faces[number]
    want = (-round(d.x()), -round(d.y()))
    pose = _WAY_TO_ROTATION.get(want)
    if pose is None:
        raise OperationRefused(f"{target_desig}:{number} does not face along the sheet's axes.")
    rot, mirror = pose
    pl = item.placement_data
    turned = (pl.rotation % 360.0, pl.mirror_x, pl.mirror_y) != (rot, mirror, False)
    if turned:
        pl.rotation, pl.mirror_x, pl.mirror_y = rot, mirror, False
        item._apply_symbol_transform()
        update_placement_transform(item.placement_id, rot, mirror, False)
        win._follow_pins()
        win._open_sheet(sheet_id)
        item = ad._placement_items(win, {c["id"]})[0]
        target = _contact_target(win, {"id": target_id, "designation": target_desig})
    tip, _way = item.contact_tip()
    dx, dy = face.x() - tip.x(), face.y() - tip.y()
    why = _move_refusal(win, [item], dx, dy, ignore=ad._family(_root(target_id)))
    if why:
        raise OperationRefused(f"{c['designation']} not put on {target_desig}:{number}: {why}.")
    words = _shift(win, [item], dx, dy)
    if tc.where_on(c["id"]) != f"{target_desig}:{number}":
        raise OperationRefused(f"{c['designation']} did not land on {target_desig}:{number}.")
    if on_device:                       # its wires now start at the contact: routed again from there (§176)
        took = sorted(_wires_on(win, {c["id"]}))
        if took:
            from app.database.wires import ensure_wire_numbers, wire_label
            numbers = ensure_wire_numbers()
            names = [wire_label(numbers.get(w.segment.connection_id or 0)) or "a wire"
                     for w in _wire_items(win) if w.segment_id in took]
            done, left = _reroute(win, took)
            words += f"; {_and(sorted(set(names), key=ad.ops_natural))} moved onto {c['designation']}"
            if left:
                words += f" (left as drawn: {'; '.join(left)})"
    return [Change("change", f"{c['designation']} put on {target_desig}:{number} on {ad._sheet_name(sheet_id)}"
                             + words, [c["designation"]])]


# ── renumber_wires / delete_sheet (§169 points 6b, 6d) ──────────────────────

ORDERS = {"connector": "connector", "net": "net", "current": "current"}


def renumber_wires(win, harness: str | None = None, sheet: str | None = None, wires: list[str] | None = None,
                   start: int | None = None, prefix: str = "W", digits: int = 3, order: str = "connector") -> list[Change]:
    """Give wires new IDs in a row (W001, W002 …), as Device Tree → Rename Wires does: the wires of a harness ("none": in no harness), drawn on a sheet, or named; order "connector" (by connector and cavity), "net" or "current"; start: the first number (else 1, or the next free one). Wires with an ID of their own and cable conductors keep theirs unless named."""
    from app.database.wires import ensure_wire_numbers, rename_wires, wire_label
    from app.windows.dialogs import rename_ids_dialog as rd
    given = [x for x in (harness, sheet, wires) if x]
    if len(given) != 1:
        raise OperationRefused("renumber_wires: one of harness, sheet or wires.")
    if order not in ORDERS:
        raise OperationRefused('order: "connector", "net" or "current".')
    named = False
    if harness:
        hid = None if str(harness).strip().lower() == "none" else ops._harness(str(harness))[0]
        items = rd.wire_items(harness_id=hid)
        scope = f"harness {harness}" if hid is not None else "no harness"
    elif sheet:
        s = ad._sheet(sheet)
        conns = [r["connection_id"] for r in db.fetchall(
            "SELECT DISTINCT connection_id FROM wire_segments WHERE sheet_id = ? AND connection_id IS NOT NULL",
            (s["id"],))]
        items = rd.wire_items(connection_ids=conns)
        scope = s["name"]
    else:
        if not isinstance(wires, list):
            raise OperationRefused("wires: a list of wire IDs (W004).")
        numbers = ensure_wire_numbers()
        want = {str(x).strip().upper() for x in wires}
        conns = [cid for cid, n in numbers.items() if (wire_label(n) or "").upper() in want]
        found = {(wire_label(numbers.get(c)) or "").upper() for c in conns}
        missing = sorted(want - found)
        if missing:
            raise OperationRefused(f"No wire {', '.join(missing)}.")
        items = rd.wire_items(connection_ids=conns)
        scope = "the wires named"
        named = True
    if not named:
        items = [it for it in items if not it.own and not it.conductor]
    if not items:
        return [Change("change", f"No wires to renumber in {scope}", [])]
    items = rd.order_items(items, ORDERS[order])
    try:
        width = max(1, min(int(digits), 6))
    except (TypeError, ValueError):
        raise OperationRefused("digits: a number, 1–6.") from None
    prefix = str(prefix or "").strip()
    first = start
    if first is None:
        first = 1
        if rd.clashes(rd.WIRES, list(zip(items, rd.pattern_names(len(items), prefix, 1, 1, width, "")))):
            import re as _re
            pattern = _re.compile(rf"^{_re.escape(prefix)}(\d+)$")
            from app.database.wires import harness_by_number
            moving = {it.number for it in items}
            harnesses = {it.harness_id for it in items}
            used = [int(m.group(1)) for n, h in harness_by_number().items()
                    if h in harnesses and n not in moving and (m := pattern.match(wire_label(n)))]
            first = (max(used) + 1) if used else 1
    try:
        first = int(first)
    except (TypeError, ValueError):
        raise OperationRefused("start: a whole number.") from None
    names = rd.pattern_names(len(items), prefix, first, 1, width, "")
    clash = rd.clashes(rd.WIRES, list(zip(items, names)))
    if clash:
        taken = sorted({n for it, n in zip(items, names) if it.key in clash}, key=ad.ops_natural)
        raise OperationRefused(f"{_and(taken[:5])} {'is' if len(taken) == 1 else 'are'} taken in the same harness "
                               "already — give another start or prefix.")
    try:
        rename_wires([(it.key, n) for it, n in zip(items, names)])
    except ValueError as exc:
        raise OperationRefused(str(exc)) from None
    n = len(items)
    return [Change("change", f"Renumbered {n} wire{'s' if n != 1 else ''} of {scope}: {names[0]}"
                             + (f"–{names[-1]}" if n > 1 else ""), names)]


def delete_sheet(win, sheet: str) -> list[Change]:
    """Delete a sheet that has nothing on it (no items, wires, labels, ports, junctions) and was never released."""
    from app.ai_access.tools import ToolRefusal, _find_sheet
    try:
        s = _find_sheet(sheet)
    except ToolRefusal as exc:
        raise OperationRefused(str(exc)) from None
    sid = s["id"]
    what = []
    items = [r["designation"] for r in db.fetchall(
        "SELECT DISTINCT ci.designation FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
        "WHERE p.sheet_id = ? UNION SELECT DISTINCT ci.designation FROM harness_nodes n "
        "JOIN component_instances ci ON ci.id = n.instance_id WHERE n.sheet_id = ?", (sid, sid)) if r["designation"]]
    if items:
        items.sort(key=ad.ops_natural)
        what.append(_and(items) if len(items) <= 6 else ", ".join(items[:6]) + f" and {len(items) - 6} more items")
    for table, word in (("wire_segments", "wire"), ("net_labels", "net label or sheet port"),
                        ("junctions", "junction"), ("harness_segments", "segment")):
        row = db.fetchone(f"SELECT COUNT(*) AS n FROM {table} WHERE sheet_id = ?", (sid,))
        n = row["n"] if row else 0
        if n:
            what.append(f"{n} {word}{'s' if n != 1 else ''}")
    if what:
        raise OperationRefused(f"{s['name']} is not deleted — on it: {'; '.join(what)}. Only an empty sheet is deleted "
                               "here; the user deletes others in the Sheets list.")
    if db.fetchone("SELECT 1 FROM sheet_revisions WHERE sheet_id = ?", (sid,)):
        raise OperationRefused(f"{s['name']} is not deleted: it has been released (its revisions are kept).")
    win._delete_sheet(sid)
    return [Change("remove", f"Deleted the empty sheet {s['name']}", [])]


def _label_words(scene, label) -> str:
    """
    A net label as an overlap refusal names it (§176, MCP 14d): what it shows,
    its wire and its zone — "the net label "TACH" on W012 (zone C4)"; one on
    no wire says how to clear it.
    """
    zone = _zones(scene.frame, label.sceneBoundingRect())
    wire, shown = label.wire_id, label.shown_net
    if not wire and not shown:
        return f"a net label on no wire (zone {zone}) — delete_labels with orphaned: true removes it"
    return f"the net label \"{shown or '?'}\"" + (f" on {wire}" if wire else "") + f" (zone {zone})"


# ── Reading the drawing ─────────────────────────────────────────────────────

def _zones(frame, r: QRectF) -> str:
    a = frame.zone_of(r.left(), r.top())
    b = frame.zone_of(r.right(), r.bottom())
    return a if a == b else f"{a}–{b}"


def layout_on(scene, instance_ids: set[int] | None = None) -> dict[int, dict]:
    """instance id → {"box_mm": [x, y, w, h], "zones": "B7–E8", "pins": {n: [x, y]}} on this scene."""
    from app.canvas.items.placement_item import PlacementItem
    out: dict[int, dict] = {}
    hits: dict[int, dict[str, list[float]]] = {}
    for h in scene.pin_hits():
        hits.setdefault(h.instance_id, {})[h.pin_number] = [round(h.x, 2), round(h.y, 2)]
    for it in scene.items():
        if not isinstance(it, PlacementItem) or (instance_ids is not None and it.instance_id not in instance_ids):
            continue
        r = ad._body(it)
        row = {"box_mm": [round(r.left(), 1), round(r.top(), 1), round(r.width(), 1), round(r.height(), 1)],
               "zones": _zones(scene.frame, r)}
        if it.is_connector or it.placement_data.component_type == "device":
            row["pins"] = hits.get(it.instance_id, {})
        out[it.instance_id] = row
    return out


def layout_of(win, instance_ids: set[int]) -> dict[int, dict[str, dict]]:
    """instance id → {sheet name: its layout there}, for their logical sheets (scenes built as for printing)."""
    if not instance_ids:
        return {}
    marks = ",".join("?" * len(instance_ids))
    rows = db.fetchall(f"SELECT DISTINCT p.sheet_id, p.instance_id FROM placements p JOIN sheets s ON s.id = p.sheet_id "
                       f"WHERE s.sheet_type != 'harness' AND p.instance_id IN ({marks})", tuple(instance_ids))
    sheets = sorted({r["sheet_id"] for r in rows})
    out: dict[int, dict[str, dict]] = {}
    if not sheets:
        return out
    with win.print_scenes(sheets) as scenes:
        for sid, scene in scenes.items():
            name = ad._sheet_name(sid)
            for iid, row in layout_on(scene, instance_ids).items():
                out.setdefault(iid, {})[name] = row
    return out


def sheet_picture(win, sheet: str, zones: str = "", items: list[str] | None = None, width_px: int = 1600):
    """(PNG bytes, words) — a logical sheet, or the zones / the items' area of it, drawn as printed."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QColor, QImage, QPainter
    s = ad._sheet(sheet)
    with win.print_scenes([s["id"]]) as scenes:
        scene = scenes[s["id"]]
        frame = scene.frame
        page = scene.page_rect
        area = QRectF(page)
        words = f"{s['name']}, the whole sheet"
        if zones and items:
            raise OperationRefused("Give zones or items, not both.")
        if zones:
            parts = [p for p in re.split(r"\s*[-–:]\s*", zones.strip()) if p]
            if not 1 <= len(parts) <= 2:
                raise OperationRefused('zones: one zone ("C4") or a range ("B5-D8").')
            a, b = _zone_rect(frame, parts[0]), _zone_rect(frame, parts[-1])
            area = a.united(b)
            words = f"{s['name']}, zones {parts[0].upper()}" + (f"–{parts[-1].upper()}" if len(parts) > 1 else "")
        elif items:
            ids: set[int] = set()
            for d in items:
                ids |= ad._family(ops._item(str(d))["id"])
            from app.canvas.items.placement_item import PlacementItem
            rects = [it.sceneBoundingRect() for it in scene.items()
                     if isinstance(it, PlacementItem) and it.instance_id in ids]
            if not rects:
                raise OperationRefused(f"{', '.join(items)}: not drawn on {s['name']}.")
            area = rects[0]
            for r in rects[1:]:
                area = area.united(r)
            area = area.adjusted(-15, -15, 15, 15).intersected(page)
            words = f"{s['name']}, around {', '.join(items)}"
        width_px = max(400, min(int(width_px or 1600), 3000))
        height_px = max(1, int(width_px * area.height() / max(area.width(), 1.0)))
        if height_px > 3000:
            height_px = 3000
            width_px = max(1, int(height_px * area.width() / max(area.height(), 1.0)))
        img = QImage(width_px, height_px, QImage.Format.Format_ARGB32)
        img.fill(QColor("white"))
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        selected = scene.selectedItems()
        scene.clearSelection()
        scene.render(painter, QRectF(0, 0, width_px, height_px), area, Qt.AspectRatioMode.KeepAspectRatio)
        painter.end()
        for it in selected:
            it.setSelected(True)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")  # type: ignore[call-overload]
    mm_per_px = area.width() / width_px
    return bytes(buf.data().data()), {
        "picture": words, "area_mm": [round(area.left(), 1), round(area.top(), 1),
                                      round(area.width(), 1), round(area.height(), 1)],
        "mm_per_pixel": round(mm_per_px, 3),
        "zones": f"columns 1–{frame.columns} left to right, rows A–{row_letter(frame.rows)} top to bottom "
                 "(no I or O)"}


ad.WINDOW_OPERATIONS.update({
    "move_items": move_items,
    "reroute_wires": reroute_wires,
    "remove_from_sheet": remove_from_sheet,
    "place_again": place_again,
    "renumber_wires": renumber_wires,
    "delete_sheet": delete_sheet,
    "mate_items": mate_items,
    "unmate_items": unmate_items,
    "put_contact": put_contact,
})

# The label operations (§169 item 10, §173) live in ai_labels, which builds on this module.
from app.windows import ai_labels as _ai_labels  # noqa: E402, F401
