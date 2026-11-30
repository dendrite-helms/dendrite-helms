# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Claude Code puts, moves, lines up and deletes net labels
(design log §169 item 10, §173).

    label_wires     a label on each wire that has none (or, with relabel, the
                    ones there moved), each on a free spot of its wire, and
                    labels on wires running side by side lined up in a column
    move_label      a label put at a spot along its own wire
    align_labels    labels on the wires named lined up — to one of them, or
                    by the column rule
    delete_labels   the labels on no wire ("?"), or on the wires / nets named

A free spot is on a leg long enough for the text, clear of other labels, of
items with their names, splices and sheet ports, not crossing another wire,
a lying label preferred, as near the wire's start as that allows. A label
always stays on its wire: it shows the net of the wire under it (§126).
The column rule: labels on parallel legs one above the other (side by side,
for vertical ones), as close as label_columns counts a column, slide along
their own wires to one position that all of them reach freely; the wire info
then lines up in its column (label_columns.relayout). Labels placed by hand
move only when Claude is asked to move them.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPointF, QRectF

from app.database.connection import db
from app.database.operations import Change, OperationRefused
from app.models.net import Point
from app.windows import ai_drawing as ad
from app.windows import ai_layout as al

STEP_MM = 0.5            # spots along a leg, on multiples of this (so a column shares one exact x / y)
END_CLEAR_MM = 1.5       # a label's point stays this far from a leg's ends (a bend, a pin)
SYMBOL_ROOM_MM = 3.0     # a label's text keeps this far from an item's drawn symbol
TEXT_ROOM_MM = 1.0       # … and from its texts (name, part, pin numbers)
FIT_TOL_MM = 1.0         # how far the text's box may reach past the leg's end (its margins)


# ── What is where ───────────────────────────────────────────────────────────

def _labels(scene) -> list:
    from app.canvas.items.net_label_item import NetLabelItem
    return [it for it in scene.items() if isinstance(it, NetLabelItem)]


def _wire_under(scene, lab, x: float | None = None, y: float | None = None):
    from app.canvas.wire_links import wire_under_label
    return wire_under_label(scene, lab.pos().x() if x is None else x, lab.pos().y() if y is None else y,
                            horizontal=not lab.is_vertical)


def _text_box(lab) -> QRectF:
    """
    A label's text on the sheet: above its wire (left of it, turned) — not the
    tick across the wire, so labels on wires stacked 4 mm apart can stand in one column.
    """
    r = lab.sceneBoundingRect()
    if lab.is_vertical:
        r.setRight(min(r.right(), lab.pos().x()))
    else:
        r.setBottom(min(r.bottom(), lab.pos().y()))
    return r


def _obstacles(scene, skip: set[int]) -> list[QRectF]:
    """What a label's text may not cover: other labels, items with their names, splices, sheet ports."""
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.port_item import SheetPortItem
    out = []
    for it in scene.items():
        if id(it) in skip or not it.isVisible():
            continue
        if isinstance(it, NetLabelItem):
            out.append(_text_box(it))
        elif isinstance(it, PlacementItem):
            out.extend(_item_boxes(it))
        elif isinstance(it, SheetPortItem):
            out.append(it.sceneBoundingRect())
    return out


def _item_boxes(item) -> list[QRectF]:
    """
    An item as a label sees it: its drawn symbol (a connector's spine and
    stubs, a box, a splice dot) and each text it shows (name, part, pin
    numbers) — not the empty room its outline keeps beside it.
    """
    m, n = SYMBOL_ROOM_MM, TEXT_ROOM_MM
    out = [ad._obstacle(item).adjusted(-m, -m, m, m)]
    for t in item._texts():
        if t.shown and t.text:
            r = item.mapToScene(item._visible(t.rect, t.flags, t.text, t.base_px, t.bold, t.size)).boundingRect()
            out.append(r.adjusted(-n, -n, n, n))
    return out


def _legs(points: list[Point]) -> list[tuple[Point, Point, bool, float]]:
    """A wire's straight legs: (start, end, vertical, how far along the wire it starts), in drawing order."""
    out, run = [], 0.0
    for a, b in zip(points, points[1:]):
        n = ad._length([a, b])
        flat, tall = abs(a.y - b.y) < 1e-6, abs(a.x - b.x) < 1e-6
        if n > 1e-6 and (flat or tall):
            out.append((a, b, tall and not flat, run))
        run += n
    return out


def _all_legs(scene) -> list[tuple[int, QRectF]]:
    """Every wire leg on the sheet as a thin box, with its wire's segment id."""
    from app.canvas.items.wire_item import WireItem
    out = []
    for w in (it for it in scene.items() if isinstance(it, WireItem)):
        for a, b in zip(w.segment.points, w.segment.points[1:]):
            out.append((w.segment_id, QRectF(QPointF(a.x, a.y), QPointF(b.x, b.y)).normalized()))
    return out


def _shape(lab, vertical: bool) -> QRectF:
    """The label's box with its point at (0, 0), lying or turned."""
    _turn(lab, vertical)
    lab.set_info_column(None)
    lab.setPos(QPointF(0.0, 0.0))
    return _text_box(lab)


def _turn(lab, vertical: bool) -> None:
    rot = 270.0 if vertical else 0.0
    lab.label_data.rotation = rot
    lab.setRotation(rot)


def _overlap(r: QRectF, obstacles: list[QRectF]) -> float:
    inner = r.adjusted(0.2, 0.2, -0.2, -0.2)
    total = 0.0
    for o in obstacles:
        if inner.intersects(o):
            i = inner.intersected(o)
            total += i.width() * i.height()
    return total


def _crossings(r: QRectF, legs: list[tuple[int, QRectF]], a: Point, b: Point, vertical: bool) -> int:
    """Wire legs other than the label's own line that run through its text."""
    inner = r.adjusted(0.2, 0.2, -0.2, -0.2)
    n = 0
    for _sid, box in legs:
        if vertical and box.width() < 1e-6 and abs(box.left() - a.x) < 1e-6:
            continue                       # on the label's own line (the wire, or wires along it)
        if not vertical and box.height() < 1e-6 and abs(box.top() - a.y) < 1e-6:
            continue
        if inner.intersects(box.adjusted(-0.01, -0.01, 0.01, 0.01)):
            n += 1
    return n


class _Spot:
    """A place for a label: its point, whether it is turned, and how good it is (lower is better)."""

    def __init__(self, x: float, y: float, vertical: bool, leg: int, along: float, score: tuple):
        self.x, self.y, self.vertical, self.leg, self.along, self.score = x, y, vertical, leg, along, score

    @property
    def free(self) -> bool:
        return self.score[0] == 0 and self.score[1] == 0 and self.score[2] == 0


def _spots(lab, wire, obstacles: list[QRectF], legs: list[tuple[int, QRectF]],
           only_leg: int | None = None) -> list[_Spot]:
    """Every spot along the wire's legs (or one leg), with its score. The label is left where it was."""
    where = (lab.pos().x(), lab.pos().y(), lab.is_vertical)
    shapes = {v: _shape(lab, v) for v in (False, True)}
    _turn(lab, where[2])
    lab.setPos(QPointF(where[0], where[1]))
    out: list[_Spot] = []
    for k, (a, b, vertical, start) in enumerate(_legs(list(wire.segment.points))):
        if only_leg is not None and k != only_leg:
            continue
        base = shapes[vertical]
        band = base.translated(a.x, a.y).united(base.translated(b.x, b.y))
        near = [o for o in obstacles if band.intersects(o)]
        near_legs = [lg for lg in legs if band.intersects(lg[1].adjusted(-0.01, -0.01, 0.01, 0.01))]
        lo_a, hi_a = (a.y, b.y) if vertical else (a.x, b.x)
        lo, hi = min(lo_a, hi_a), max(lo_a, hi_a)
        first = lo_a                                # spots from the leg's start (the wire's start side)
        sign = 1.0 if hi_a >= lo_a else -1.0
        c = round((first + sign * END_CLEAR_MM) / STEP_MM) * STEP_MM
        while lo + END_CLEAR_MM - 1e-6 <= c <= hi - END_CLEAR_MM + 1e-6:
            x, y = (a.x, c) if vertical else (c, a.y)
            r = base.translated(x, y)
            r_lo, r_hi = (r.top(), r.bottom()) if vertical else (r.left(), r.right())
            fits = r_lo >= lo - FIT_TOL_MM and r_hi <= hi + FIT_TOL_MM
            over = _overlap(r, near)
            cross = _crossings(r, near_legs, a, b, vertical)
            along = start + abs(c - first)
            out.append(_Spot(x, y, vertical, k, along,
                             (0 if fits else 1, 0 if over < 0.01 else 1, 0 if cross == 0 else 1,
                              1 if vertical else 0, round(over, 2), cross, round(along, 2))))
            c += sign * STEP_MM
    return out


def _put(lab, x: float, y: float, vertical: bool) -> None:
    from app.database import net_queries as nq
    _turn(lab, vertical)
    lab.setPos(QPointF(x, y))                     # stores x, y in its data (itemChange)
    nq.update_net_label(lab.label_data)


def _best(scene, lab, wire, obstacles, legs, only_leg: int | None = None) -> _Spot | None:
    """The best spot that keeps the label on its own wire."""
    turned = lab.is_vertical
    found = None
    for s in sorted(_spots(lab, wire, obstacles, legs, only_leg), key=lambda s: s.score):
        _turn(lab, s.vertical)
        if _wire_under(scene, lab, s.x, s.y) is wire:
            found = s
            break
    _turn(lab, turned)
    return found


def place_freely(scene, moving: list[tuple[Any, Any]]) -> dict[int, _Spot]:
    """
    Put each (label, its wire) on its best spot, one after the other — the
    labels not yet put do not count as in the way. Returns the spots, by label.
    """
    legs = _all_legs(scene)
    waiting = {id(lab) for lab, _w in moving}
    chosen: dict[int, _Spot] = {}
    for lab, wire in moving:
        old = (lab.pos().x(), lab.pos().y(), lab.is_vertical)
        obstacles = _obstacles(scene, waiting)
        spot = _best(scene, lab, wire, obstacles, legs)
        if spot is None:
            _put(lab, *old)
        else:
            _put(lab, spot.x, spot.y, spot.vertical)
            chosen[id(lab)] = spot
        waiting.discard(id(lab))
    return chosen


# ── The column rule (§173 point 5) ──────────────────────────────────────────

def _groups(pairs: list[tuple[Any, Any]]) -> list[list[tuple[Any, Any, Point, Point]]]:
    """Labels on parallel legs stacked close together, by direction: each with its leg's ends."""
    from app.canvas.label_columns import _LABEL_HEIGHT_MM, MAX_GAP
    rows = []
    for lab, wire in pairs:
        leg = _leg_of(lab, wire)
        if leg is not None:
            rows.append((lab, wire, leg[0], leg[1]))
    def span(q, vertical: bool) -> tuple[float, float]:
        return (min(q[2].y, q[3].y), max(q[2].y, q[3].y)) if vertical else (min(q[2].x, q[3].x), max(q[2].x, q[3].x))

    out = []
    for vertical in (False, True):
        mine = [r for r in rows if r[0].is_vertical == vertical]
        mine.sort(key=lambda r: r[0].pos().x() if vertical else r[0].pos().y())
        limit = MAX_GAP * _LABEL_HEIGHT_MM
        run: list = []
        for r in mine:
            if run:
                prev = run[-1]
                gap = (r[0].pos().x() - prev[0].pos().x()) if vertical else (r[0].pos().y() - prev[0].pos().y())
                a, b = span(prev, vertical), span(r, vertical)
                if gap <= limit * r[0].scale() and min(a[1], b[1]) > max(a[0], b[0]):
                    run.append(r)
                    continue
                if len(run) > 1:
                    out.append(run)
            run = [r]
        if len(run) > 1:
            out.append(run)
    return out


def _leg_of(lab, wire) -> tuple[Point, Point] | None:
    """The leg of its wire a label sits on."""
    x, y = lab.pos().x(), lab.pos().y()
    for a, b, vertical, _s in _legs(list(wire.segment.points)):
        if vertical != lab.is_vertical:
            continue
        if vertical and abs(a.x - x) < 0.02 and min(a.y, b.y) - 0.02 <= y <= max(a.y, b.y) + 0.02:
            return a, b
        if not vertical and abs(a.y - y) < 0.02 and min(a.x, b.x) - 0.02 <= x <= max(a.x, b.x) + 0.02:
            return a, b
    return None


def line_up(scene, pairs: list[tuple[Any, Any]]) -> int:
    """The column rule for these (label, wire) pairs; returns how many labels moved."""
    legs = _all_legs(scene)
    moved = 0
    for group in _groups(pairs):
        members = {id(g[0]) for g in group}
        obstacles = _obstacles(scene, members)
        free: dict[int, set[float]] = {}
        for lab, wire, a, b in group:
            vertical = lab.is_vertical
            k = next((i for i, leg in enumerate(_legs(list(wire.segment.points)))
                      if (leg[0], leg[1]) == (a, b)), None)
            spots = _spots(lab, wire, obstacles, legs, only_leg=k)
            free[id(lab)] = {round(s.y if vertical else s.x, 3) for s in spots if s.free}
        count: dict[float, int] = {}
        for spots_of in free.values():
            for c in spots_of:
                count[c] = count.get(c, 0) + 1
        if not count or max(count.values()) < 2:
            continue
        vertical = group[0][0].is_vertical
        now = {id(g[0]): (g[0].label_data.y if vertical else g[0].label_data.x) for g in group}
        top = max(count.values())
        c = min((c for c, n in count.items() if n == top),
                key=lambda c: (sum(abs(c - now[id(g[0])]) for g in group if c in free[id(g[0])]), c))
        placed: list[QRectF] = []
        for lab, wire, a, _b in group:
            if c not in free[id(lab)]:
                continue
            x, y = (a.x, c) if vertical else (c, a.y)
            old = (lab.label_data.x, lab.label_data.y)
            lab.setPos(QPointF(x, y))
            r = _text_box(lab).adjusted(0.2, 0.2, -0.2, -0.2)
            if any(r.intersects(p) for p in placed) or _wire_under(scene, lab) is not wire:
                lab.setPos(QPointF(*old))               # wires too close together here: it keeps its spot
                continue
            placed.append(r)
            if abs(old[0] - x) > 1e-6 or abs(old[1] - y) > 1e-6:
                moved += 1
            from app.database import net_queries as nq
            nq.update_net_label(lab.label_data)
    scene.relayout_labels()
    return moved


# ── Which wires, which labels ───────────────────────────────────────────────

def _rows(wires: list[str] | None, nets: list[str] | None) -> list:
    """The drawn parts (id, sheet_id) of the wires named (W004) or of the nets named, on logical sheets."""
    from app.database.wires import ensure_wire_numbers, wire_label
    if wires:
        if not isinstance(wires, list):
            raise OperationRefused("wires: a list of wire IDs, e.g. [\"W004\"].")
        numbers = ensure_wire_numbers()
        want = {str(x).strip().upper() for x in wires}
        conns = {cid for cid, n in numbers.items() if (wire_label(n) or "").upper() in want}
        found = {(wire_label(numbers.get(c)) or "").upper() for c in conns}
        missing = sorted(want - found)
        if missing:
            raise OperationRefused(f"No wire {', '.join(missing)}.")
        return db.fetchall(f"SELECT ws.id, ws.sheet_id FROM wire_segments ws JOIN sheets sh ON sh.id = ws.sheet_id "
                           f"WHERE sh.sheet_type != 'harness' AND ws.connection_id IN ({','.join('?' * len(conns))})",
                           tuple(conns))
    if not isinstance(nets, list):
        raise OperationRefused("nets: a list of net names.")
    want_n = [str(n).strip() for n in nets]
    rows = db.fetchall(f"SELECT ws.id, ws.sheet_id FROM wire_segments ws JOIN wire_connections wc "
                       f"ON wc.id = ws.connection_id JOIN nets n ON n.id = wc.net_id JOIN sheets sh "
                       f"ON sh.id = ws.sheet_id WHERE sh.sheet_type != 'harness' AND lower(n.name) IN "
                       f"({','.join('?' * len(want_n))})", tuple(n.lower() for n in want_n))
    if not rows:
        raise OperationRefused(f"No wires on the nets {', '.join(want_n)}.")
    return rows


def _open_for(win, sheet: str | None, rows: list) -> None:
    """Open the sheet these wires are drawn on (the one named, when they are on several)."""
    if sheet:
        s = ad._sheet(sheet)
        if rows and s["id"] not in {r["sheet_id"] for r in rows}:
            raise OperationRefused(f"Those wires are not drawn on {s['name']}.")
        ad._open(win, s["id"])
        return
    sheets = {r["sheet_id"] for r in rows}
    if len(sheets) != 1:
        raise OperationRefused("Those wires are drawn on " + (
            "no logical sheet." if not sheets else
            f"several sheets ({', '.join(sorted(ad._sheet_name(i) for i in sheets))}) — give sheet."))
    ad._open(win, sheets.pop())


def _chosen(win, sheet, wires, nets, what: str) -> list:
    """The wire items of a sheet, of the wires named or of the nets named (one of the three)."""
    given = [x for x in (sheet if not (wires or nets) else None, wires, nets) if x]
    if len(given) != 1:
        raise OperationRefused(f"{what}: one of sheet, wires or nets.")
    if not (wires or nets):
        ad._open(win, ad._sheet(str(sheet))["id"])
        return list(al._wire_items(win))
    rows = _rows(wires, nets)
    _open_for(win, sheet, rows)
    ids = {r["id"] for r in rows if r["sheet_id"] == win._current_sheet_id}
    return [w for w in al._wire_items(win) if w.segment_id in ids]


def _on_wires(scene, wire_items: list) -> list[tuple[Any, Any]]:
    """The (label, wire) pairs of the labels on these wires, each wire's labels from its start."""
    by_id = {w.segment_id: w for w in wire_items}
    out = []
    for lab in _labels(scene):
        w = _wire_under(scene, lab)
        if w is not None and w.segment_id in by_id:
            out.append((lab, w))
    out.sort(key=lambda p: (p[1].segment_id, al._fraction(list(p[1].segment.points), p[0].pos())))
    return out


def _redraw(win) -> None:
    db.commit()
    win._open_sheet(win._current_sheet_id)
    win._sync_wires()


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n != 1 else ''}"


# ── label_wires ─────────────────────────────────────────────────────────────

def label_wires(win, sheet: str | None = None, wires: list[str] | None = None, nets: list[str] | None = None,
                info: bool = True, relabel: bool = False) -> list[Change]:
    """Put a label on each wire that has none — on a sheet, the wires named (W004) or the wires of nets named: on a free spot of the wire (clear of other labels, item names, splices; a lying label preferred), showing its net (with info its wire ID and type); labels on wires running side by side line up in a column. relabel: true also moves the labels already on those wires by the same rule. A label never renames a net (rename_net does)."""
    from app.database import net_queries as nq
    from app.models.net import NetLabelData
    chosen = _chosen(win, sheet, wires, nets, "label_wires")
    scene = win._scene
    first_label: dict[int, int] = {}
    for lab, w in _on_wires(scene, chosen):
        first_label.setdefault(w.segment_id, lab.label_data.id)
    new_ids, done, skipped = [], [], 0
    for w in chosen:
        pts = list(w.segment.points)
        if len(pts) < 2:
            continue
        if w.segment_id in first_label:
            skipped += 1
            continue
        at = al._label_spot(pts, False, 0, 0.5)
        new_ids.append((nq.create_net_label(NetLabelData(sheet_id=win._current_sheet_id, net_name="",
                                                         x=round(at.x(), 3), y=round(at.y(), 3), rotation=0.0,
                                                         show_info=bool(info))), w.segment_id))
        done.append(scene.wire_name(w))
    _redraw(win)
    scene = win._scene
    wires_now = {w.segment_id: w for w in al._wire_items(win)}
    labels_now = {lab.label_data.id: lab for lab in _labels(scene)}
    moving = [(labels_now[lid], wires_now[sid]) for lid, sid in new_ids if lid in labels_now and sid in wires_now]
    moved_old = 0
    before: dict[int, tuple] = {}
    if relabel:
        old = [(labels_now[lid], wires_now[sid]) for sid, lid in first_label.items()
               if lid in labels_now and sid in wires_now]
        before = {id(lab): (lab.pos().x(), lab.pos().y(), lab.is_vertical) for lab, _w in old}
        moving += old
    place_freely(scene, moving)
    line_up(scene, moving)
    if relabel:
        moved_old = sum(1 for lab, _w in moving if id(lab) in before
                        and before[id(lab)] != (lab.pos().x(), lab.pos().y(), lab.is_vertical))
    _redraw(win)
    sheet_name = ad._sheet_name(win._current_sheet_id)
    text = f"Labelled {_count(len(done), 'wire')} on {sheet_name}"
    if done:
        text += f": {al._and(sorted(set(done), key=ad.ops_natural)[:12])}" + (" …" if len(set(done)) > 12 else "")
    if relabel:
        text += f"; moved {_count(moved_old, 'label')} already there"
    elif skipped:
        text += f" ({skipped} had a label already)"
    return [Change("add", text, sorted(set(done), key=ad.ops_natural))]


# ── move_label ──────────────────────────────────────────────────────────────

def move_label(win, wire: str, sheet: str | None = None, label: int = 1, leg: Any = "longest",
               at: float | None = None) -> list[Change]:
    """Put a wire's label at a spot along its own wire: leg "longest" or its number from the wire's start (1, 2 …), at 0–1 along that leg (0 = the leg's start; left out: the best free spot on it); label: which of the wire's labels on the sheet, from its start (1 = the first). Turned with the leg; it always stays on its wire."""
    chosen = _chosen(win, sheet, [wire], None, "move_label")
    scene = win._scene
    name = str(wire).strip().upper()
    pairs = _on_wires(scene, chosen)
    sheet_name = ad._sheet_name(win._current_sheet_id)
    if not pairs:
        raise OperationRefused(f"{name} has no label on {sheet_name} — label_wires puts one on.")
    try:
        n = int(label)
    except (TypeError, ValueError):
        raise OperationRefused("label: a number, 1 = the wire's first label.") from None
    if not 1 <= n <= len(pairs):
        raise OperationRefused(f"{name} has {_count(len(pairs), 'label')} on {sheet_name}.")
    lab, w = pairs[n - 1]
    legs = _legs(list(w.segment.points))
    if not legs:
        raise OperationRefused(f"{name} has no straight leg to put a label on.")
    if leg in (None, "", "longest"):
        k = max(range(len(legs)), key=lambda i: (ad._length([legs[i][0], legs[i][1]]), -i))
    else:
        try:
            k = int(leg) - 1
        except (TypeError, ValueError):
            raise OperationRefused('leg: "longest" or a number from the wire\'s start (1, 2 …).') from None
        if not 0 <= k < len(legs):
            raise OperationRefused(f"{name} has {_count(len(legs), 'leg')} on {sheet_name}: leg 1 to {len(legs)}.")
    a, b, vertical, _s = legs[k]
    if at is None:
        others = _obstacles(scene, {id(lab)})
        spot = _best(scene, lab, w, others, _all_legs(scene), only_leg=k)
        if spot is None:
            raise OperationRefused(f"No spot on leg {k + 1} of {name} keeps the label on it.")
        x, y = spot.x, spot.y
    else:
        try:
            f = float(at)
        except (TypeError, ValueError):
            raise OperationRefused("at: a number from 0 to 1 along the leg.") from None
        if not 0.0 <= f <= 1.0:
            raise OperationRefused("at: a number from 0 to 1 along the leg.")
        x, y = a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f
        if vertical:
            y = round(y / STEP_MM) * STEP_MM
        else:
            x = round(x / STEP_MM) * STEP_MM
        _turn(lab, vertical)
        if _wire_under(scene, lab, x, y) is not w:
            raise OperationRefused(f"That spot on {name} is where another wire runs: the label would show its "
                                   "net. Choose another at.")
    _put(lab, x, y, vertical)
    _redraw(win)
    return [Change("change", f"Moved {name}'s label to leg {k + 1} on {sheet_name}"
                             + (" (turned, on a vertical leg)" if vertical else ""), [name])]


# ── align_labels ────────────────────────────────────────────────────────────

def align_labels(win, wires: list[str], sheet: str | None = None, to: str | None = None) -> list[Change]:
    """Line up the labels on the wires named: to the label on wire `to` (as right-click → Align Labels to This One: lying ones to its x, turned ones to its y, each sliding along its own wire), or without to by the column rule (labels on wires running side by side to one shared spot clear of names). A label that cannot get there stays."""
    names = [str(x).strip().upper() for x in (wires or [])]
    if to and str(to).strip().upper() not in names:
        names.append(str(to).strip().upper())
    chosen = _chosen(win, sheet, names, None, "align_labels")
    scene = win._scene
    pairs = _on_wires(scene, chosen)
    sheet_name = ad._sheet_name(win._current_sheet_id)
    if len(pairs) < 2:
        raise OperationRefused(f"Fewer than two labels on those wires on {sheet_name} — label_wires puts them on.")
    if to:
        ref_name = str(to).strip().upper()
        ref = next((lab for lab, w in pairs if scene.wire_name(w).upper().split("/")[-1] == ref_name.split("/")[-1]),
                   None)
        if ref is None:
            raise OperationRefused(f"{ref_name} has no label on {sheet_name}.")
        moved, skipped = scene.align_labels([lab for lab, _w in pairs], ref)
    else:
        moved = line_up(scene, pairs)
        skipped = len(pairs) - moved
    _redraw(win)
    text = f"Lined up {_count(moved, 'label')} on {sheet_name}"
    if skipped:
        text += f" ({skipped} stayed: already there, on another wire, or no free spot in line)"
    return [Change("change", text, sorted(names, key=ad.ops_natural))]


# ── delete_labels ───────────────────────────────────────────────────────────

def delete_labels(win, sheet: str, orphaned: bool = False, wires: list[str] | None = None,
                  nets: list[str] | None = None) -> list[Change]:
    """Delete net labels on a sheet: orphaned: true — the ones on no wire (shown "?"); or the ones on the wires named; or the ones showing the nets named. Nets and wires stay."""
    from app.database import net_queries as nq
    if sum(1 for x in (orphaned, wires, nets) if x) != 1:
        raise OperationRefused("delete_labels: one of orphaned: true, wires or nets.")
    s = ad._sheet(sheet)
    if orphaned:
        ad._open(win, s["id"])
        gone = [lab for lab in _labels(win._scene) if _wire_under(win._scene, lab) is None]
        why = "on no wire"
    else:
        chosen = _chosen(win, s["name"], wires, nets, "delete_labels")
        gone = [lab for lab, _w in _on_wires(win._scene, chosen)]
        why = "on " + ", ".join(str(x) for x in (wires or nets or []))
    for lab in gone:
        nq.delete_net_label(lab.label_data.id)
    _redraw(win)
    return [Change("remove", f"Deleted {_count(len(gone), 'label')} on {s['name']} ({why})")]


ad.WINDOW_OPERATIONS.update({
    "label_wires": label_wires,
    "move_label": move_label,
    "align_labels": align_labels,
    "delete_labels": delete_labels,
})
