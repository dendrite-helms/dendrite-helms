# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness accessories on an open harness sheet (Phase 7a).

AccessoryLayer belongs to a HarnessEditor. It draws the sheet's accessories
(accessory_items) from the database, runs the Place Accessory tool (A) and
the accessories' double-click / right-click / Delete handling.

Placing (the part is chosen first):
  conduit, sleeve, tape  click the start on a segment, then the end — on the
                         same segment, or another one: it then runs along the
                         segments between, across breakout points;
  clamp, grommet, label  click the point on a segment (a label asks its text);
  TPU splitter           click a breakout point with three branches.
A click next to a node counts as at the node. Exact distances are typed
afterwards (double-click → Accessory Properties).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QLineF, QPointF
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QGraphicsEllipseItem, QInputDialog, QMenu, QMessageBox

from app.canvas.items.accessory_items import PointAccessoryItem, SpanAccessoryItem, SplitterItem
from app.database import accessory_queries as aq
from app.models.accessory import (
    ACC_LABEL, ACC_TAPE, KIND_POINT, KIND_SPAN, KIND_SPLITTER, LABELS, kind_of,
)
from app.utils.theme import PAL

if TYPE_CHECKING:
    from app.canvas.harness_editor import HarnessEditor

HIT_MM = 2.0   # a click this close to a segment line is on it


def _lerp(a: QPointF, b: QPointF, t: float) -> QPointF:
    return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)


class AccessoryLayer:
    def __init__(self, editor: HarnessEditor) -> None:
        self.ed = editor
        self.items: dict[int, SpanAccessoryItem | PointAccessoryItem | SplitterItem] = {}
        self._component_id: int | None = None
        self._kind = ""
        self._first: tuple[int, float] | None = None   # span: first click (segment, t)
        self._marker: QGraphicsEllipseItem | None = None

    # ── Drawing ───────────────────────────────────────────────────────────────

    def _k(self) -> float:
        return getattr(self.ed.scene, "text_scale", 1.0) or 1.0

    def _node_pos(self, node_id: int) -> QPointF | None:
        item = self.ed.nodes.get(node_id)
        return item.pos() if item is not None else None

    def rebuild(self) -> None:
        """(Re)draw every accessory from the database (after topology, lengths or node moves)."""
        for item in self.items.values():
            if item.scene() is not None:
                self.ed.scene.removeItem(item)
        self.items.clear()
        k = self._k()
        lanes: dict[int, int] = {}            # top-level segment → spans drawn on it so far
        for p in aq.get_placements(self.ed.sheet_id):
            item = None
            if p.kind == KIND_SPAN:
                points = self._span_points(p)
                if points is None:
                    continue
                lane = max((lanes.get(s, 0) for s in p.path), default=0)
                for s in p.path:
                    lanes[s] = lane + 1
                length = aq.applied_length(p)
                text = p.short_label + (f" ×{p.layers}" if p.sub_type == ACC_TAPE and p.layers > 1 else "")
                text += f" · {length:g} mm" if length is not None else " · length ?"
                item = SpanAccessoryItem(p, points, text, lane, k)
            elif p.kind == KIND_POINT:
                at = self._point_at(p)
                if at is None:
                    continue
                item = PointAccessoryItem(p, at[0], at[1], k)
            elif p.kind == KIND_SPLITTER:
                pos = self._node_pos(p.node_id or 0)
                if pos is None:
                    continue
                item = SplitterItem(p, pos, k)
            if item is not None:
                item.setToolTip(self._tooltip(p))
                self.ed.scene.addItem(item)
                self.items[p.id] = item

    def _span_points(self, p) -> list[QPointF] | None:
        nodes = aq.path_nodes(p.path, p.start_node_id)
        if nodes is None:
            return None
        pos = [self._node_pos(n) for n in nodes]
        if any(q is None for q in pos):
            return None
        pts: list[QPointF] = list(pos)   # type: ignore[arg-type]
        start = _lerp(pts[0], pts[1], aq.start_fraction(p))
        end = _lerp(pts[-1], pts[-2], aq.end_fraction(p))
        return [start] + pts[1:-1] + [end]

    def _point_at(self, p) -> tuple[QPointF, float] | None:
        from app.database import harness_queries as hq
        seg = hq.get_segment(p.segment_id or 0)
        if seg is None:
            return None
        other = seg.to_node_id if p.node_id == seg.from_node_id else seg.from_node_id
        a, b = self._node_pos(p.node_id or 0), self._node_pos(other)
        if a is None or b is None:
            return None
        angle = math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))
        return _lerp(a, b, aq.point_fraction(p)), angle

    def _tooltip(self, p) -> str:
        qty, unit = aq.quantity(p)
        lines = [f"{LABELS.get(p.sub_type, p.sub_type)}: {p.component_name}"
                 + (f"  ({p.part_number})" if p.part_number else ""),
                 aq.path_text(p)]
        if p.kind == KIND_SPAN:
            length = aq.applied_length(p)
            lines.append(f"Applied length: {length:g} mm" if length is not None
                         else "Applied length unknown (a segment has no length)")
            if p.sub_type == ACC_TAPE:
                lines.append(f"Layers: {p.layers} · tape needed: "
                             + (f"{qty:g} mm" if qty is not None else "?"))
        elif p.sub_type == ACC_LABEL:
            lines.append(f"Text: {p.text or '—'}")
        lines.append("Double-click: properties · Right-click: more")
        return "\n".join(lines)

    # ── Tool ──────────────────────────────────────────────────────────────────

    def start(self, component_id: int | None = None) -> None:
        from app.canvas.sheet_scene import SceneMode
        ed = self.ed
        if ed.harness_id is None:
            ed.status.emit("Assign a harness to this sheet first (Sheet → Assign Harness…).")
            return
        if component_id is None:
            parts = aq.placeable_accessories()
            if not parts:
                QMessageBox.information(
                    ed._parent, "Place Accessory",
                    "There are no accessories in the library yet.\n\n"
                    "Create conduits, tapes, clamps… in the Database Editor (Ctrl+D), "
                    "or import the seed library (Library → Import Library…).")
                return
            labels = [f"{LABELS.get(p['sub_type'], p['sub_type'])}   {p['name']}"
                      + (f"   ({p['part_number']})" if p["part_number"] else "") for p in parts]
            choice, ok = QInputDialog.getItem(ed._parent, "Place Accessory", "Accessory to place:",
                                              labels, 0, False)
            if not ok:
                return
            component_id = parts[labels.index(choice)]["id"]
        sub = next((p["sub_type"] for p in aq.placeable_accessories() if p["id"] == component_id), None)
        self._kind = kind_of(sub)
        ed.scene.set_mode(SceneMode.ACCESSORY)
        self._component_id = component_id      # set_mode clears it when leaving the mode
        self._first = None
        ed.status.emit({KIND_SPAN: "Click where it starts on a segment.",
                        KIND_POINT: "Click its position on a segment.",
                        KIND_SPLITTER: "Click the breakout point it goes on."}[self._kind])

    def cancel(self) -> None:
        self._component_id = None
        self._first = None
        self._clear_marker()

    def escape(self) -> bool:
        """Escape: first drops a span's start point, then leaves the tool."""
        if self._first is not None:
            self._first = None
            self._clear_marker()
            self.ed.status.emit("Start point dropped. Click where it starts.")
            return True
        return False

    def _clear_marker(self) -> None:
        if self._marker is not None and self._marker.scene() is not None:
            self.ed.scene.removeItem(self._marker)
        self._marker = None

    def segment_at(self, pos: QPointF) -> tuple[int, float, QPointF] | None:
        """The top-level segment under a click: (id, fraction from its from-node, foot point)."""
        from app.database import harness_queries as hq
        best, best_d = None, HIT_MM * max(1.0, self._k())
        for seg in hq.get_segments(self.ed.sheet_id):
            if seg.parent_id is not None:
                continue
            a, b = self._node_pos(seg.from_node_id), self._node_pos(seg.to_node_id)
            if a is None or b is None:
                continue
            line = QLineF(a, b)
            l2 = line.dx() ** 2 + line.dy() ** 2
            if l2 == 0:
                continue
            t = ((pos.x() - a.x()) * line.dx() + (pos.y() - a.y()) * line.dy()) / l2
            t = min(max(t, 0.0), 1.0)
            foot = line.pointAt(t)
            d = QLineF(foot, pos).length()
            if d <= best_d:
                best, best_d = (seg.id, t, foot), d
        return best

    def click(self, pos: QPointF) -> None:
        from app.canvas.sheet_scene import SceneMode
        ed = self.ed
        if self._component_id is None:
            ed.scene.set_mode(SceneMode.SELECT)
            return
        if self._kind == KIND_SPLITTER:
            node = ed.node_at(pos)
            if node is None:
                ed.status.emit("Click on a breakout point.")
                return
            self._finish(lambda: aq.create_splitter(ed.sheet_id, self._component_id, node.node_id))  # type: ignore[arg-type]
            return
        hit = self.segment_at(pos)
        if hit is None:
            ed.status.emit("Click on a segment.")
            return
        seg_id, t, foot = hit
        if self._kind == KIND_POINT:
            node_id, frac = aq.nearer_node(seg_id, t)
            text = ""
            sub = next((p["sub_type"] for p in aq.placeable_accessories()
                        if p["id"] == self._component_id), "")
            if sub == ACC_LABEL:
                text, ok = QInputDialog.getText(ed._parent, "ID Tag", "Text printed on the ID tag:")
                if not ok:
                    return
            self._finish(lambda: aq.create_point(ed.sheet_id, self._component_id,  # type: ignore[arg-type]
                                                 seg_id, node_id, frac, text.strip()))
            return
        if self._first is None:
            self._first = (seg_id, t)
            self._clear_marker()
            k = self._k()
            self._marker = QGraphicsEllipseItem(foot.x() - 0.8 * k, foot.y() - 0.8 * k, 1.6 * k, 1.6 * k)
            self._marker.setPen(QPen(PAL.select, 0.3 * k))
            self._marker.setZValue(6)
            ed.scene.addItem(self._marker)
            ed.status.emit("Now click where it ends — on this segment or another one.")
            return
        a_seg, a_t = self._first
        path, start_node, start_frac, end_frac = aq.span_between(ed.sheet_id, a_seg, a_t, seg_id, t)
        self._finish(lambda: aq.create_span(ed.sheet_id, self._component_id,  # type: ignore[arg-type]
                                            path, start_node, start_frac, end_frac))

    def _finish(self, create) -> None:
        from app.canvas.sheet_scene import SceneMode
        try:
            p = create()
        except aq.AccessoryError as exc:
            self._first = None
            self._clear_marker()
            self.ed.status.emit(str(exc))
            return
        self.ed.scene.set_mode(SceneMode.SELECT)
        self.rebuild()
        self.ed.changed.emit()
        msg = f"{p.short_label} placed on {aq.path_text(p)}."
        if p.kind == KIND_SPAN:
            length = aq.applied_length(p)
            msg += (f" Length {length:g} mm" if length is not None else " Length unknown until the "
                    "segments have lengths") + " — double-click it to type exact distances."
        self.ed.status.emit(msg)

    # ── Editing ───────────────────────────────────────────────────────────────

    def is_accessory(self, item) -> bool:
        return isinstance(item, (SpanAccessoryItem, PointAccessoryItem, SplitterItem))

    def edit(self, item) -> None:
        from app.windows.dialogs.accessory_dialog import AccessoryDialog
        dlg = AccessoryDialog(item.placement_id, self.ed._parent)
        if dlg.exec() == AccessoryDialog.DialogCode.Accepted:
            self.rebuild()
            self.ed.changed.emit()

    def menu(self, item, screen_pos) -> None:
        menu = QMenu()
        props = menu.addAction("Accessory Properties…")
        menu.addSeparator()
        delete = menu.addAction("Delete Accessory")
        chosen = menu.exec(screen_pos)
        if chosen is props:
            self.edit(item)
        elif chosen is delete:
            self.delete([item.placement_id])

    def selected_ids(self) -> list[int]:
        return [it.placement_id for it in self.ed.scene.selectedItems()
                if isinstance(it, (SpanAccessoryItem, PointAccessoryItem, SplitterItem))]

    def delete(self, ids: list[int]) -> None:
        for pid in ids:
            aq.delete_placement(pid)
        self.rebuild()
        self.ed.changed.emit()
        self.ed.status.emit(f"Deleted {len(ids)} accessor{'y' if len(ids) == 1 else 'ies'}.")
