# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — harness sheet editing (Phase 6).

One HarnessEditor per open harness sheet. It owns the sheet's node and
segment items, runs the harness tools for the scene, and recolours segments
after every change:

  S  Segment     click node to node; clicking empty canvas adds a breakout
                 point there, clicking a segment splits it with one. Chains
                 from the last node until Escape.
  B  Breakout    click to place a breakout point (on a segment: splits it).
  I  Connector   pick one of the harness's connectors (or a device / busbar
                 that its wires end on, as a reference endpoint), click to
                 drop it.
  X  Splice      pick one of the harness's splices, click a segment: it
                 splits there into sub-segments (S1 → S1a + S1b).
  A  Accessory   pick a conduit / tape / clamp / splitter… and click to place
                 it (spans: start, then end; accessory_layer).

Double-click a segment (or right-click → Set Length…) to type its length.
Jumpers (both ends on one connector) are drawn as loops on the connector;
double-click one to type its length (else the project default, "verify").
Right-click a connector or splice → Place Wiring Table: its cavities (a
splice's ports) and wires as a table, refreshed with everything else (wiring_table_queries).
Nothing here creates an electrical connection: wires are routed along the
segments automatically (harness_queries.compute_routes).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QLineF, QObject, QPointF, Qt, Signal
from PySide6.QtGui import QPen
from PySide6.QtWidgets import (
    QGraphicsLineItem, QInputDialog, QMenu, QMessageBox, QWidget,
)

from app.canvas.items.harness_items import (
    STYLE_NORMAL, STYLE_OFF_SCALE, STYLE_TO_SCALE, STYLE_UNSET,
    HarnessNodeItem, HarnessSegmentItem, JumperLoopItem,
)
from app.canvas.accessory_layer import AccessoryLayer
from app.canvas.items.view_item import ViewItem
from app.canvas.items.wiring_table_item import WiringTableItem
from app.utils.theme import PAL
from app.canvas.sheet_scene import SceneMode, SheetScene
from app.database import harness_queries as hq
from app.database import wiring_table_queries as wtab
from app.database.connection import db
from app.models.harness import HarnessNodeData, WireRoute

NODE_SNAP_RADIUS_MM = 2.5     # a click this close to a node uses that node
SEGMENT_HIT_MM = 1.5          # a click this close to a segment line is on it


class HarnessEditor(QObject):
    changed = Signal()        # topology, lengths or harness membership changed
    status = Signal(str)      # message for the status bar

    def __init__(self, scene: SheetScene, sheet: dict, parent_widget: QWidget | None = None) -> None:
        # No Qt parent: the main window holds the editor. As a child of the
        # scene it was destroyed during the scene's teardown while the scene
        # still emitted selectionChanged to it ("Slot … not found").
        super().__init__()
        self.scene = scene
        self.sheet_id: int = sheet["id"]
        self.harness_id: int | None = sheet.get("harness_id")
        self.true_scale = bool(sheet.get("true_scale"))
        self.scale_check = bool(sheet.get("scale_check"))
        self.show_jumper_loops = bool(sheet.get("show_jumper_loops", 1))
        self.show_table_leaders = bool(sheet.get("show_table_leaders", 1))
        self._parent = parent_widget
        self.nodes: dict[int, HarnessNodeItem] = {}
        self.segments: dict[int, HarnessSegmentItem] = {}
        self.routes: dict[int, WireRoute] = {}
        self.jumper_loops: list[JumperLoopItem] = []
        self.tables: dict[int, WiringTableItem] = {}   # wiring table id → item
        self.view_items: dict[int, ViewItem] = {}      # a connector's pin side view … (§163)
        self._device_links: dict[int, int] = {}        # device node → the connector node its cable goes to
        self.accessories = AccessoryLayer(self)        # conduit, tape, clamps, splitters…
        self._seg_start: int | None = None
        self._preview: QGraphicsLineItem | None = None
        self._placing_instance: int | None = None
        # top-level segment id → (from node, to node, splice node ids along it)
        self._chains: dict[int, tuple[int, int, list[int]]] = {}
        scene.harness_editor = self
        scene.selectionChanged.connect(self._on_selection)

    # ── Building ──────────────────────────────────────────────────────────────

    def load(self) -> None:
        """(Re)build every node and segment item from the database."""
        for item in list(self.nodes.values()) + list(self.segments.values()):
            self.scene.removeItem(item)
        for table in self.tables.values():
            self.scene.removeItem(table.leader)
            self.scene.removeItem(table)
        for vitem in self.view_items.values():
            self.scene.removeItem(vitem.leader)
            self.scene.removeItem(vitem)
        self.view_items.clear()
        for acc in self.accessories.items.values():
            self.scene.removeItem(acc)
        self.accessories.items.clear()
        self.nodes.clear()
        self.segments.clear()
        self.tables.clear()
        self.jumper_loops = []    # removed with their connector items
        for node in hq.get_nodes(self.sheet_id):
            item = HarnessNodeItem(node)
            item.moved.connect(self._on_node_moved)
            item.move_finished.connect(self._on_node_move_finished)
            self.scene.addItem(item)
            self.nodes[node.id] = item
        self._chains = {}
        for seg in hq.get_segments(self.sheet_id):
            if seg.parent_id is None and hq.children(seg.id):
                self._chains[seg.id] = (seg.from_node_id, seg.to_node_id,
                                        hq.chain_nodes(seg.id)[1:-1])
        # Only segments not split by a splice are drawn; split ones are their parts.
        for seg in hq.get_leaf_segments(self.sheet_id):
            a, b = self.nodes[seg.from_node_id].pos(), self.nodes[seg.to_node_id].pos()
            item = HarnessSegmentItem(seg, a, b)
            self.scene.addItem(item)
            self.segments[seg.id] = item
        for table in wtab.get_tables(self.sheet_id):
            node = self.nodes.get(table.node_id)
            if node is None:
                continue
            item = WiringTableItem(table, "", wtab.HEADERS, [], node.pos())
            item.moved.connect(self._on_table_moved)
            item.resized.connect(self._on_table_resized)
            item.leader.setVisible(self.show_table_leaders)
            self.scene.addItem(item.leader)
            self.scene.addItem(item)
            self.tables[table.id] = item
        self._load_view_items()
        self._device_links = {}
        for dev, conn, _text in hq.device_cables(self.sheet_id):
            self._device_links.setdefault(dev, conn)
        self._apply_top_views()
        self._place_breakout_labels()
        self.refresh()

    # ── Views (§163) ──────────────────────────────────────────────────────────

    def _load_view_items(self) -> None:
        from app.database import part_views as pv
        for data in pv.view_items(self.sheet_id):
            node = self.nodes.get(data.node_id)
            if node is None:
                continue
            view = pv.view(node.node.component_id, data.view)
            if view is None:                 # the part lost that view in the library: nothing to show
                continue
            item = ViewItem(data, view, node.node.display_name, node.pos(), node.node.hv)
            item.moved.connect(self._on_view_item_moved)
            item.resized.connect(self._on_view_item_resized)
            item.leader.setVisible(self.show_table_leaders)
            self.scene.addItem(item.leader)
            self.scene.addItem(item)
            self.view_items[data.id] = item

    def _direction_of(self, node_id: int) -> tuple[float, float] | None:
        """Where a node's segment (or a device's cable) goes from it: its top view's cable side faces there."""
        node = self.nodes.get(node_id)
        if node is None:
            return None
        if hq.orient_by_hand(self.sheet_id) and node.node.hand_angle is not None:    # turned by hand (§177)
            a = math.radians(node.node.hand_angle)
            return (math.cos(a), math.sin(a))
        return self._auto_direction(node_id)

    def _auto_direction(self, node_id: int) -> tuple[float, float] | None:
        """The way its segment (or a device's cable) goes from it — the automatic facing."""
        node = self.nodes.get(node_id)
        if node is None:
            return None
        p = node.pos()
        for item in self.segments.values():
            seg = item.segment
            if node_id in (seg.from_node_id, seg.to_node_id):
                other = self.nodes.get(seg.to_node_id if seg.from_node_id == node_id else seg.from_node_id)
                if other is not None and QLineF(p, other.pos()).length() > 1e-6:
                    return (other.pos().x() - p.x(), other.pos().y() - p.y())
        other = self.nodes.get(self._device_links.get(node_id, -1))
        if other is not None and QLineF(p, other.pos()).length() > 1e-6:
            return (other.pos().x() - p.x(), other.pos().y() - p.y())
        return None

    def _apply_top_views(self, only: set[int] | None = None) -> None:
        """Connectors and devices whose part has a top view show it instead of the box."""
        from app.cad.view_geometry import TOP
        from app.database import part_views as pv
        found: dict[int | None, object] = {}
        for nid, item in self.nodes.items():
            if (only is not None and nid not in only) or not item.is_box:
                continue
            if item.is_test_contact:                 # its lead points away from its segment (§176)
                item.set_contact_direction(self._direction_of(nid))
                continue
            cid = item.node.component_id
            if cid not in found:
                found[cid] = pv.view(cid, TOP)
            view = found[cid]
            if view is None:
                if item.has_view:
                    item.set_top_view(None)
                continue
            item.set_top_view(view, self._direction_of(nid))

    def _turn_views_near(self, node_id: int) -> None:
        """A node moved: it and the nodes at the far end of its segments face their segments again."""
        near = {node_id}
        for item in self.segments.values():
            seg = item.segment
            if node_id in (seg.from_node_id, seg.to_node_id):
                near |= {seg.from_node_id, seg.to_node_id}
        for dev, conn in self._device_links.items():
            if node_id in (dev, conn):
                near |= {dev, conn}
        for nid in near:
            it = self.nodes.get(nid)
            if it is not None and (it.has_view or it.is_test_contact):
                it.set_view_direction(self._direction_of(nid))

    # ── Turned by hand (§177) ─────────────────────────────────────────────────

    @staticmethod
    def turnable(item: HarnessNodeItem) -> bool:
        """What turns on a harness sheet: a top view (connector, device) or a test point."""
        return item.has_view or item.is_test_contact

    def set_by_hand(self, on: bool) -> None:
        """
        The sheet's items turned by hand, or facing their segments (§177). Turned
        on, every item keeps the look it has; turned off, the hand turns are kept.
        """
        from app.database.undo import undo
        with undo.step("Orient Items by Hand" if on else "Orient Items by Segment"):
            if on:
                for nid, item in self.nodes.items():
                    if self.turnable(item) and item.node.hand_angle is None:
                        d = self._auto_direction(nid) or (1.0, 0.0)
                        angle = math.degrees(math.atan2(d[1], d[0]))
                        hq.set_hand_angle(nid, angle)
                        item.node.hand_angle = round(angle % 360.0, 3)
            hq.set_orient_by_hand(self.sheet_id, on)
        self._refresh_turns()
        self.status.emit("Items on this sheet are turned by hand: R turns, Y and X mirror." if on else
                         "Items on this sheet face their segments again.")

    def _refresh_turns(self) -> None:
        for nid, item in self.nodes.items():
            if self.turnable(item):
                item.set_view_direction(self._direction_of(nid))

    def turn_selected(self, key) -> bool:
        """R / Y / X on a harness sheet (§177): turn or mirror the selected top views and test points."""
        from PySide6.QtCore import Qt as _Qt

        from app.database import part_views as pv
        from app.database.undo import undo
        chosen = [it for it in self.scene.selectedItems() if isinstance(it, HarnessNodeItem) and self.turnable(it)]
        if not chosen:
            return False
        if not hq.orient_by_hand(self.sheet_id):
            self.status.emit("On this sheet items face their segments — Sheet → Orient Items by Hand lets you "
                             "turn them with R, Y and X.")
            return True
        name = "Rotate" if key == _Qt.Key.Key_R else "Mirror"
        with undo.step(name):
            for item in chosen:
                d = self._direction_of(item.node_id) or (1.0, 0.0)
                a = math.degrees(math.atan2(d[1], d[0]))
                if key == _Qt.Key.Key_R:
                    a += 90.0                                   # clockwise on the sheet (y down)
                else:
                    a = 180.0 - a if key == _Qt.Key.Key_Y else -a
                    pv.set_flip(item.node_id, not item.node.view_flip)
                    item.set_flip(not item.node.view_flip)
                hq.set_hand_angle(item.node_id, a)
                item.node.hand_angle = round(a % 360.0, 3)
                item.set_view_direction(self._direction_of(item.node_id))
        return True

    def view_item_for(self, node_id: int, view: str) -> ViewItem | None:
        return next((v for v in self.view_items.values() if v.node_id == node_id and v.view_name == view), None)

    def show_view(self, node_id: int, view: str) -> ViewItem | None:
        """Show a connector's pin side (or cable side) view beside it, then select it."""
        from app.cad.view_geometry import NAMES
        from app.database import part_views as pv
        from app.database.undo import undo
        node = self.nodes.get(node_id)
        if node is None:
            return None
        offset = QPointF(-30, 14) if view == "pin_side" else QPointF(-30, 40)
        p = self._snap(node.pos() + offset)
        try:
            with undo.step(f"Show {NAMES[view]} View"):
                data = pv.place_view_item(node_id, view, p.x(), p.y())
        except pv.ViewError as exc:
            self._fail(exc)
            return None
        self.load()
        item = self.view_items.get(data.id)
        if item is not None:
            self.show_items([item])
        self.status.emit(f"{item.caption if item else NAMES[view]} shown — drag it where it goes; "
                         "the corner handle resizes it.")
        return item

    def hide_view(self, item_id: int) -> None:
        from app.database import part_views as pv
        from app.database.undo import undo
        with undo.step("Hide View"):
            pv.delete_view_item(item_id)
        self.load()
        self.status.emit("View hidden — the connector itself stays.")

    def flip_view(self, node_id: int) -> None:
        from app.database import part_views as pv
        from app.database.undo import undo
        node = self.nodes.get(node_id)
        if node is None:
            return
        with undo.step("Flip View"):
            pv.set_flip(node_id, not node.node.view_flip)
        node.set_flip(not node.node.view_flip)
        self.status.emit(f"{node.node.display_name}: seen from the other face.")

    def _view_menu(self, item: ViewItem, screen_pos) -> None:
        menu = QMenu()
        reset = menu.addAction("Reset Size (100 %)")
        reset.setEnabled(abs(item.scale() - 1.0) > 1e-6)
        menu.addSeparator()
        hide = menu.addAction(f"Hide {item.caption}")
        chosen = menu.exec(screen_pos)
        if chosen is reset:
            self._on_view_item_resized(item.item_id, 1.0)
        elif chosen is hide:
            self.hide_view(item.item_id)

    def _on_view_item_moved(self, item_id: int, x: float, y: float) -> None:
        from app.database import part_views as pv
        self._save_selected_positions()
        pv.move_view_item(item_id, x, y)

    def _on_view_item_resized(self, item_id: int, scale: float) -> None:
        from app.database import part_views as pv
        try:
            pv.set_view_item_scale(item_id, scale)
        except pv.ViewError as exc:
            self._fail(exc)
            stored = pv.view_item(item_id)
            scale = stored.scale if stored is not None else 1.0
        item = self.view_items.get(item_id)
        if item is not None:
            item.setScale(scale)
            item.record.scale = scale
            node = self.nodes.get(item.node_id)
            if node is not None:
                item.set_anchor(node.pos())
        self.status.emit(f"View at {scale * 100:g} %.")

    def _place_breakout_labels(self) -> None:
        """Put each breakout label on the diagonal furthest from its segments."""
        import math
        for nid, node in self.nodes.items():
            if node.is_box or node.is_splice:
                continue
            angles = []
            for item in self.segments.values():
                seg = item.segment
                if nid in (seg.from_node_id, seg.to_node_id):
                    other = self.nodes[seg.to_node_id if seg.from_node_id == nid else seg.from_node_id]
                    d = other.pos() - node.pos()
                    angles.append(math.atan2(d.y(), d.x()))

            def clearance(a: float, angles: list[float] = angles) -> float:
                return min((abs(math.remainder(a - b, math.tau)) for b in angles), default=math.pi)
            best = max((math.radians(d) for d in (-45, -135, 135, 45)), key=clearance)
            node.set_label_direction(math.cos(best), math.sin(best))

    def refresh(self) -> None:
        """Re-route the harness's wires and restyle every segment."""
        from app.database import wire_type_queries as wtq
        self.routes = hq.compute_routes(self.harness_id) if self.harness_id else {}
        through = hq.segment_wires(self.routes)
        node_data = {nid: it.node for nid, it in self.nodes.items()}
        ends = wtq._end_labels()
        conns = {cid: c for cid in self.routes if (c := wtq.get_wire_connection(cid)) is not None}
        nets = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM nets")}
        from app.database import cable_queries as cabq
        hv = cabq.hv_connections()
        in_cable = cabq.conductor_map()
        cables = {c.id: c for c in cabq.get_cables()}
        for sid, item in self.segments.items():
            seg = hq.get_segment(sid) or item.segment
            if seg.length_mm is None:
                style = STYLE_UNSET
            elif self.true_scale and self.scale_check:
                style = STYLE_TO_SCALE if hq.is_to_scale(seg, node_data) else STYLE_OFF_SCALE
            else:
                style = STYLE_NORMAL
            wires = through.get(sid, [])
            item.set_state(seg, style, len(wires), any(cid in hv for cid in wires))
            tip = [f"{seg.label}: " + (f"{seg.length_mm:g} mm" if seg.length_mm is not None
                                       else "length not set")]
            if seg.parent_id is not None:
                parent = hq.get_segment(seg.parent_id)
                if parent is not None:
                    tip[0] += (f"   — sub-segment of {parent.label} ("
                               + (f"{parent.length_mm:g} mm" if parent.length_mm is not None
                                  else "no length") + ")")
            if self.true_scale:
                tip[0] += f"   (drawn {hq.drawn_length(seg, node_data):.1f} mm)"
            tip.append(f"{len(wires)} wire{'s' if len(wires) != 1 else ''} routed through:")
            for cid in wires:
                c = conns.get(cid)
                if c is None:
                    continue
                found = in_cable.get(cid)
                cable = cables.get(found[0]) if found else None
                where = f"{cable.label}/{cabq.conductor_label(cable, found[1])}  " if cable and found else ""
                tip.append(f"  {where}{nets.get(c.net_id, '?')}   "
                           f"{ends.get((c.from_instance_id, c.from_pin_id), '—')} → "
                           f"{ends.get((c.to_instance_id, c.to_pin_id), '—')}")
            here = sorted({cables[in_cable[cid][0]].label + "  " + cables[in_cable[cid][0]].type_name
                           for cid in wires if cid in in_cable and in_cable[cid][0] in cables})
            if here:
                tip.append("Cables: " + "; ".join(here))
            item.setToolTip("\n".join(tip))
        self._refresh_splice_tips()
        self._build_jumper_loops(ends, conns)
        self._build_device_cables()
        self._refresh_tables()
        self.accessories.rebuild()     # positions follow lengths
        self.changed.emit()

    def _build_device_cables(self) -> None:
        """A device's attached cable (§141): a locked, dashed line to the harness connector it mates with."""
        from PySide6.QtCore import Qt as _Qt
        from PySide6.QtGui import QColor, QFont, QPen
        from PySide6.QtWidgets import QGraphicsSimpleTextItem
        for item in getattr(self, "_device_cable_items", []):
            if item.scene() is self.scene:
                self.scene.removeItem(item)
        self._device_cable_items: list = []
        pen = QPen(QColor("#8A94A6"), 0.8)
        pen.setStyle(_Qt.PenStyle.DashLine)
        for dev_node, conn_node, text in hq.device_cables(self.sheet_id):
            self._device_links.setdefault(dev_node, conn_node)
            a, b = self.nodes.get(dev_node), self.nodes.get(conn_node)
            if a is None or b is None:
                continue
            line = QGraphicsLineItem(a.pos().x(), a.pos().y(), b.pos().x(), b.pos().y())
            line.setPen(pen)
            line.setZValue(-1)
            line.setToolTip(f"{text}: the device's own cable, of fixed length — not a harness segment.")
            label = QGraphicsSimpleTextItem(text)
            font = QFont("Arial")
            font.setPixelSize(3)
            label.setFont(font)
            label.setBrush(QColor("#5A6478"))
            label.setPos((a.pos().x() + b.pos().x()) / 2 + 1.5, (a.pos().y() + b.pos().y()) / 2 - 4.5)
            for it in (line, label):
                self.scene.addItem(it)
                self._device_cable_items.append(it)

    def _refresh_tables(self) -> None:
        """Wiring tables are worked out afresh: always what the project says now."""
        for item in self.tables.values():
            node = self.nodes.get(item.table.node_id)
            if node is None or node.instance_id is None:
                continue
            item.set_rows(wtab.wiring_rows(node.instance_id, self.routes),
                          title=wtab.connector_title(node.instance_id))
            item.set_anchor(node.pos())

    def _build_jumper_loops(self, ends: dict, conns: dict) -> None:
        """One loop per jumper on top of its connector, side by side."""
        from app.database.wires import ensure_wire_numbers, wire_label
        for loop in self.jumper_loops:
            self.scene.removeItem(loop)
        self.jumper_loops = []
        if not self.show_jumper_loops:
            return
        numbers = ensure_wire_numbers() if any(r.is_jumper for r in self.routes.values()) else {}
        for inst, routes in hq.jumpers_by_instance(self.routes).items():
            node = self.node_for_instance(inst)
            if node is None:
                continue
            loops = [JumperLoopItem(r, wire_label(numbers.get(min(r.connection_ids))), node)
                     for r in routes]
            pitch = max(max(lp.label_width() for lp in loops), 3.0) + 1.0
            for i, loop in enumerate(loops):
                loop.setPos(QPointF((i - (len(loops) - 1) / 2) * pitch, 0))
                c = conns.get(loop.connection_id)
                pins = (f"{ends.get((c.from_instance_id, c.from_pin_id), '—')} → "
                        f"{ends.get((c.to_instance_id, c.to_pin_id), '—')}") if c else ""
                r = loop.route
                state = ("Default — verify" if r.needs_verify else "typed" if r.length_mm is not None
                         else r.message)
                loop.setToolTip(f"Jumper {loop.wire_label}  {pins}\n"
                                + (f"{r.length_mm:g} mm — {state}" if r.length_mm is not None else state)
                                + "\nDouble-click: set its length · Right-click: more")
            self.jumper_loops += loops

    def _refresh_splice_tips(self) -> None:
        """Splice tooltips: its ports (= its wires on the logical sheet) and BOM class."""
        from app.database import splice_queries as spq
        for item in self.nodes.values():
            if not item.is_splice or item.instance_id is None:
                continue
            info = spq.splice_info(item.instance_id)
            lines = [f"Splice {info.designation}: {info.ports} port{'s' if info.ports != 1 else ''}",
                     info.text]
            if info.over_rating:
                lines.append(f"Exceeds its rating of {info.max_total_mm2:g} mm²!")
            item.setToolTip("\n".join(lines))

    def set_scale_check(self, on: bool) -> None:
        self.scale_check = on
        hq.set_scale_check(self.sheet_id, on)
        self.refresh()

    def set_show_jumper_loops(self, on: bool) -> None:
        """View → Jumper Loops: hide them to keep a crowded harness readable."""
        self.show_jumper_loops = on
        hq.set_show_jumper_loops(self.sheet_id, on)
        self.refresh()

    def set_show_table_leaders(self, on: bool) -> None:
        """View → Wiring Table Leader Lines: hide them when tables are gathered aside."""
        self.show_table_leaders = on
        hq.set_show_table_leaders(self.sheet_id, on)
        for item in self.tables.values():
            item.leader.setVisible(on)
        for vitem in self.view_items.values():
            vitem.leader.setVisible(on)

    # ── Lookups ───────────────────────────────────────────────────────────────

    def _snap(self, pos: QPointF) -> QPointF:
        g = self.scene.snap_grid_mm or 0
        if g <= 0:
            return QPointF(pos)
        return QPointF(round(pos.x() / g) * g, round(pos.y() / g) * g)

    def node_at(self, pos: QPointF) -> HarnessNodeItem | None:
        for it in self.scene.items(pos):
            if isinstance(it, HarnessNodeItem):
                return it
        best, best_d = None, NODE_SNAP_RADIUS_MM
        for it in self.nodes.values():
            d = QLineF(it.pos(), pos).length()
            if d <= best_d:
                best, best_d = it, d
        return best

    def segment_at(self, pos: QPointF) -> tuple[HarnessSegmentItem, QPointF] | None:
        """The segment whose line passes within SEGMENT_HIT_MM, and the nearest point on it."""
        best = None
        best_d = SEGMENT_HIT_MM
        for it in self.segments.values():
            line = it.line
            length2 = line.dx() ** 2 + line.dy() ** 2
            if length2 == 0:
                continue
            t = ((pos.x() - line.x1()) * line.dx() + (pos.y() - line.y1()) * line.dy()) / length2
            if not 0.05 < t < 0.95:   # too close to an end: that is the node
                continue
            foot = line.pointAt(t)
            d = QLineF(foot, pos).length()
            if d <= best_d:
                best, best_d = (it, foot), d
        return best

    def _fail(self, exc: Exception) -> None:
        self.status.emit(str(exc))

    # ── Scene hooks ───────────────────────────────────────────────────────────

    def on_click(self, mode: SceneMode, pos: QPointF) -> None:
        try:
            if mode == SceneMode.SEGMENT:
                self._segment_click(pos)
            elif mode == SceneMode.BREAKOUT:
                self._breakout_click(pos)
            elif mode == SceneMode.NODE_PLACE:
                self._place_click(pos)
            elif mode == SceneMode.SPLICE:
                self._splice_click(pos)
            elif mode == SceneMode.ACCESSORY:
                self.accessories.click(pos)
        except hq.HarnessError as exc:
            self._fail(exc)

    def on_move(self, mode: SceneMode, pos: QPointF) -> None:
        if mode != SceneMode.SEGMENT or self._seg_start is None:
            return
        start = self.nodes[self._seg_start].pos()
        target = self.node_at(pos)
        end = target.pos() if target is not None else self._snap(pos)
        if self._preview is None:
            self._preview = QGraphicsLineItem()
            pen = QPen(PAL.segment, 0.4)
            pen.setStyle(Qt.PenStyle.DashLine)
            self._preview.setPen(pen)
            self._preview.setZValue(5)
            self.scene.addItem(self._preview)
        self._preview.setLine(QLineF(start, end))

    def on_escape(self, mode: SceneMode) -> bool:
        """Escape in the segment tool first ends the current chain."""
        if mode == SceneMode.SEGMENT and self._seg_start is not None:
            self._end_chain()
            return True
        if mode == SceneMode.ACCESSORY:
            return self.accessories.escape()
        return False

    def on_mode_left(self, mode: SceneMode) -> None:
        self._end_chain()
        self._placing_instance = None
        self.accessories.cancel()

    def on_double_click(self, item) -> bool:
        if isinstance(item, HarnessSegmentItem):
            self.edit_segment_length(item.segment_id)
            return True
        if isinstance(item, JumperLoopItem):
            self.edit_jumper_length(item)
            return True
        if self.accessories.is_accessory(item):
            self.accessories.edit(item)
            return True
        return False

    def on_context_menu(self, item, screen_pos) -> bool:
        if self.accessories.is_accessory(item):
            self.accessories.menu(item, screen_pos)
            return True
        if isinstance(item, JumperLoopItem):
            self._jumper_menu(item, screen_pos)
            return True
        if isinstance(item, HarnessSegmentItem):
            self._segment_menu(item, screen_pos)
            return True
        if isinstance(item, WiringTableItem):
            self._table_menu(item, screen_pos)
            return True
        if isinstance(item, ViewItem):
            self._view_menu(item, screen_pos)
            return True
        if isinstance(item, HarnessNodeItem):
            from app.cad.view_geometry import CABLE_SIDE, NAMES, PIN_SIDE
            from app.database import part_views as pv
            menu = QMenu()
            table_action = None
            view_actions: dict = {}
            flip_action = None
            if item.is_connector:
                has = self.table_for_node(item.node_id) is not None
                table_action = menu.addAction("Remove Wiring Table" if has else "Place Wiring Table")
                names = pv.view_names(item.node.component_id)
                for vname in (PIN_SIDE, CABLE_SIDE):
                    if vname not in names:
                        continue
                    shown = self.view_item_for(item.node_id, vname)
                    act = menu.addAction(f"Hide {NAMES[vname]} View" if shown else f"Show {NAMES[vname]} View")
                    view_actions[act] = (vname, shown)
                menu.addSeparator()
            elif item.is_splice:                                            # §181
                has = self.table_for_node(item.node_id) is not None
                table_action = menu.addAction("Remove Wiring Table" if has else "Place Wiring Table")
                menu.addSeparator()
            turn_actions: dict = {}
            if self.turnable(item) and hq.orient_by_hand(self.sheet_id):     # §177
                from PySide6.QtCore import Qt as _Qt
                for text, key in (("Rotate\tR", _Qt.Key.Key_R), ("Mirror Left / Right\tY", _Qt.Key.Key_Y),
                                  ("Mirror Top / Bottom\tX", _Qt.Key.Key_X)):
                    turn_actions[menu.addAction(text)] = key
                menu.addSeparator()
            if item.has_view:
                flip_action = menu.addAction("Flip View (other face)")
                menu.addSeparator()
            remove = menu.addAction("Remove Splice from Segment" if item.is_splice
                                    else "Remove from Harness Sheet" if item.is_box
                                    else "Delete Breakout Point")
            chosen = menu.exec(screen_pos)
            if chosen in turn_actions:
                if not item.isSelected():
                    self.scene.clearSelection()
                    item.setSelected(True)
                self.turn_selected(turn_actions[chosen])
                return True
            if chosen in view_actions:
                vname, shown = view_actions[chosen]
                if shown is not None:
                    self.hide_view(shown.item_id)
                else:
                    self.show_view(item.node_id, vname)
                return True
            if flip_action is not None and chosen is flip_action:
                self.flip_view(item.node_id)
                return True
            if chosen is remove:
                self._delete([item.node_id], [])
            elif table_action is not None and chosen is table_action:
                table = self.table_for_node(item.node_id)
                if table is not None:
                    self.remove_table(table.table_id)
                else:
                    self.place_table(item.node_id)
            return True
        return False

    def delete_selected(self) -> bool:
        nodes = [it.node_id for it in self.scene.selectedItems() if isinstance(it, HarnessNodeItem)]
        segs = [it.segment_id for it in self.scene.selectedItems() if isinstance(it, HarnessSegmentItem)]
        tables = [it.table_id for it in self.scene.selectedItems() if isinstance(it, WiringTableItem)]
        views = [it.item_id for it in self.scene.selectedItems() if isinstance(it, ViewItem)]
        accessories = self.accessories.selected_ids()
        if not nodes and not segs and not tables and not accessories and not views:
            return False
        from app.database import part_views as pv
        for vid in views:
            pv.delete_view_item(vid)
        if views and not nodes and not segs and not tables and not accessories:
            self.load()
            self.status.emit("View hidden — the connector itself stays.")
            return True
        for tid in tables:
            wtab.delete_table(tid)
        if accessories and not nodes and not segs:
            self.accessories.delete(accessories)
            return True
        for pid in accessories:
            from app.database.accessory_queries import delete_placement
            delete_placement(pid)
        self._delete(nodes, segs, extra=len(tables))
        return True

    # ── Tools ─────────────────────────────────────────────────────────────────

    def _node_for_click(self, pos: QPointF) -> HarnessNodeItem:
        """The node clicked, or a new breakout point there (splitting a segment if on one)."""
        node = self.node_at(pos)
        if node is not None:
            return node
        on_seg = self.segment_at(pos)
        if on_seg is not None:
            bp = hq.split_segment(on_seg[0].segment_id, on_seg[1].x(), on_seg[1].y())
        else:
            p = self._snap(pos)
            bp = hq.add_breakout(self.sheet_id, p.x(), p.y())
        self.load()
        return self.nodes[bp.id]

    def _segment_click(self, pos: QPointF) -> None:
        node = self._node_for_click(pos)
        if self._seg_start is None or self._seg_start not in self.nodes:
            self._seg_start = node.node_id
            self.status.emit(f"Segment from {node.node.display_name}: click the next node.")
            return
        if node.node_id == self._seg_start:
            return
        seg = hq.add_segment(self._seg_start, node.node_id)
        self.load()
        self._seg_start = node.node_id   # keep chaining from here
        self.status.emit(f"{seg.label} added — double-click it to type its length.")

    def _breakout_click(self, pos: QPointF) -> None:
        if self.node_at(pos) is not None:
            self.status.emit("There is already a node here.")
            return
        on_seg = self.segment_at(pos)
        if on_seg is not None:
            label = on_seg[0].segment.label
            bp = hq.split_segment(on_seg[0].segment_id, on_seg[1].x(), on_seg[1].y())
            self.status.emit(f"{label} split at {bp.label}: type the lengths of both sub-segments.")
        else:
            p = self._snap(pos)
            bp = hq.add_breakout(self.sheet_id, p.x(), p.y())
            self.status.emit(f"{bp.label} placed.")
        self.load()

    def start_place_connector(self, instance_id: int | None = None) -> None:
        """
        Choose a connector of this harness, or a device reference (unless
        given), then click to drop it.
        """
        if self.harness_id is None:
            self.status.emit("Assign a harness to this sheet first (Sheet → Assign Harness…).")
            return
        connectors = hq.placeable_connectors(self.sheet_id)
        references = hq.placeable_references(self.sheet_id)
        options = connectors + references
        if instance_id is None:
            if not options:
                QMessageBox.information(
                    self._parent, "Place Connector",
                    "Every connector of this harness is already on the sheet.\n\n"
                    "Connectors come from the logical sheets: place them there first, "
                    "then put them on the harness sheet.")
                return
            labels = [f"{o['designation']}   {o['component_name']}"
                      + ("   (joins this harness)" if o.get("harness_id", 0) is None else "")
                      for o in connectors]
            labels += [f"{o['designation']}   {o['component_name']}   (device reference)"
                       for o in references]
            choice, ok = QInputDialog.getItem(self._parent, "Place Connector",
                                              "Connector to place:", labels, 0, False)
            if not ok:
                return
            instance_id = options[labels.index(choice)]["instance_id"]
        self._placing_instance = instance_id
        self.scene.set_mode(SceneMode.NODE_PLACE)
        self._placing_instance = instance_id   # set_mode clears it when leaving a harness mode

    def _place_click(self, pos: QPointF) -> None:
        if self._placing_instance is None:
            self.scene.set_mode(SceneMode.SELECT)
            return
        p = self._snap(pos)
        try:
            node = hq.add_endpoint_node(self.sheet_id, self._placing_instance, p.x(), p.y())
        finally:
            self.scene.set_mode(SceneMode.SELECT)
        self.load()
        self.status.emit(f"{node.display_name} placed. Draw segments to it with S.")

    def start_place_splice(self, instance_id: int | None = None) -> None:
        """Choose a splice of this harness (unless given), then click the segment it sits on."""
        if self.harness_id is None:
            self.status.emit("Assign a harness to this sheet first (Sheet → Assign Harness…).")
            return
        if instance_id is None:
            options = hq.placeable_splices(self.sheet_id)
            if not options:
                QMessageBox.information(
                    self._parent, "Place Splice",
                    "Every splice of this harness is already on the sheet.\n\n"
                    "Splices come from the logical sheets: place one there and draw its "
                    "wires, then put it on a segment here.")
                return
            labels = [f"{o['designation']}   {o['component_name']}"
                      + ("   (joins this harness)" if o["harness_id"] is None else "")
                      for o in options]
            choice, ok = QInputDialog.getItem(self._parent, "Place Splice",
                                              "Splice to place on a segment:", labels, 0, False)
            if not ok:
                return
            instance_id = options[labels.index(choice)]["instance_id"]
        self.scene.set_mode(SceneMode.SPLICE)
        self._placing_instance = instance_id   # set_mode clears it when leaving a harness mode
        self.status.emit("Click the segment the splice sits on.")

    def _splice_click(self, pos: QPointF) -> None:
        """Put the chosen splice where the segment was clicked (asking its distance if it has a length)."""
        from app.windows.dialogs.segment_length_dialog import SplicePositionDialog
        if self._placing_instance is None:
            self.scene.set_mode(SceneMode.SELECT)
            return
        on_seg = self.segment_at(pos)
        if on_seg is None:
            self.status.emit("Click on a segment: a splice sits on a segment.")
            return
        item, foot = on_seg
        seg = item.segment
        line = item.line
        t = QLineF(line.p1(), foot).length() / (line.length() or 1.0)
        kwargs: dict = {}
        if seg.length_mm is not None:
            a, b = self.nodes[seg.from_node_id].node, self.nodes[seg.to_node_id].node
            dlg = SplicePositionDialog(seg, a.display_name, b.display_name,
                                       round(seg.length_mm * t), self._parent)
            if dlg.exec() != SplicePositionDialog.DialogCode.Accepted:
                return
            kwargs = {"distance_mm": dlg.distance_mm, "from_end": dlg.from_end}
        else:
            root = hq.require_segment(hq.root_of(seg.id))
            ra, rb = self.nodes[root.from_node_id].pos(), self.nodes[root.to_node_id].pos()
            span = QLineF(ra, rb)
            kwargs = {"fraction": QLineF(ra, foot).length() / (span.length() or 1.0)}
        instance_id = self._placing_instance
        self.scene.set_mode(SceneMode.SELECT)
        node = hq.add_splice(self.sheet_id, instance_id, seg.id, **kwargs)
        self.load()
        parts = [s.label for s in hq.children(seg.id)]
        self.status.emit(f"{node.display_name} placed: {seg.label} is now {' + '.join(parts)}.")

    def _end_chain(self) -> None:
        self._seg_start = None
        if self._preview is not None:
            self.scene.removeItem(self._preview)
            self._preview = None

    # ── Editing ───────────────────────────────────────────────────────────────

    def start_place_accessory(self, component_id: int | None = None) -> None:
        """A: choose an accessory part (unless given), then click to place it."""
        self.accessories.start(component_id)

    def _delete(self, node_ids: list[int], segment_ids: list[int], extra: int = 0) -> None:
        refused: list[str] = []
        done = extra
        for sid in segment_ids:
            try:
                hq.delete_segment(sid)
                done += 1
            except hq.HarnessError as exc:
                refused.append(str(exc))
        for nid in node_ids:
            if hq.get_node(nid) is not None:   # may have gone with a deleted segment
                hq.delete_node(nid)
                done += 1
        self.load()
        msg = f"Deleted {done} item{'s' if done != 1 else ''} from the harness sheet."
        self.status.emit("  ".join([msg] + refused) if refused else msg)

    def edit_segment_length(self, segment_id: int) -> None:
        """
        Type a segment's length. On a 1:1 sheet the dialog also asks which end
        moves so the drawing matches (that end's whole side moves with it).
        """
        from app.windows.dialogs.segment_length_dialog import SegmentLengthDialog
        seg = hq.get_segment(segment_id)
        if seg is None:
            return
        note = ""
        if seg.parent_id is not None:
            parent = hq.require_segment(seg.parent_id)
            enforce = hq.subsegment_mode() == hq.SUBSEG_ENFORCE
            note = (f"Sub-segment of {parent.label}" + (f" ({parent.length_mm:g} mm)" if parent.length_mm else "")
                    + (": the other sub-segment is adjusted so they add up." if enforce
                       else ": lengths are not adjusted (warn-only)."))
        elif hq.children(seg.id):
            note = "Split by splices: they keep their distance from its start."
        # Only a whole segment can move the drawing; its splices follow it.
        dlg = SegmentLengthDialog(seg, self.node_data(),
                                  self.true_scale and seg.parent_id is None, self._parent, note=note)
        if dlg.exec() != SegmentLengthDialog.DialogCode.Accepted:
            return
        self.apply_length(segment_id, dlg.length_mm, dlg.move_end)

    def apply_length(self, segment_id: int, length_mm: float | None,
                     move_end: str | None = None) -> None:
        """Store the length; with move_end ('from'/'to') also fit the drawing to it."""
        try:
            hq.set_segment_length(segment_id, length_mm)
            if move_end is not None and length_mm is not None:
                moved = hq.fit_drawing_to_length(segment_id, move_end)
                self.load()   # node positions changed
                self.status.emit(f"Drawing adjusted: {len(moved)} node"
                                 f"{'s' if len(moved) != 1 else ''} moved.")
                return
        except hq.HarnessError as exc:
            QMessageBox.warning(self._parent, "Segment Length", str(exc))
        self._reposition_splices()
        self.refresh()

    def _reposition_splices(self) -> None:
        """Splice positions follow lengths (stored by harness_queries.layout_splices)."""
        for nid, item in self.nodes.items():
            if item.is_splice:
                fresh = hq.get_node(nid)
                if fresh is not None and (fresh.x, fresh.y) != (item.pos().x(), item.pos().y()):
                    item.node.position = fresh.position
                    item.setPos(QPointF(fresh.x, fresh.y))

    def set_length(self, segment_id: int, length_mm: float | None) -> None:
        try:
            hq.set_segment_length(segment_id, length_mm)
        except hq.HarnessError as exc:
            QMessageBox.warning(self._parent, "Segment Length", str(exc))
        self._reposition_splices()
        self.refresh()

    def _segment_menu(self, item: HarnessSegmentItem, screen_pos) -> None:
        node_data = {nid: it.node for nid, it in self.nodes.items()}
        menu = QMenu()
        set_len = menu.addAction("Set Length…")
        drawn = None
        if self.true_scale:
            d = round(hq.drawn_length(item.segment, node_data))
            drawn = menu.addAction(f"Use Drawn Length ({d} mm)")
        clear = menu.addAction("Clear Length")
        clear.setEnabled(item.segment.length_mm is not None)
        whole = None
        root_id = hq.root_of(item.segment_id)
        if root_id != item.segment_id:
            root = hq.require_segment(root_id)
            whole = menu.addAction(f"Set Length of {root.label} (whole)…")
        menu.addSeparator()
        delete = menu.addAction("Delete Segment")
        if item.segment.parent_id is not None:
            delete.setEnabled(False)
            delete.setText("Delete Segment (remove its splice instead)")
        chosen = menu.exec(screen_pos)
        if chosen is set_len:
            self.edit_segment_length(item.segment_id)
        elif whole is not None and chosen is whole:
            self.edit_segment_length(root_id)
        elif drawn is not None and chosen is drawn:
            self.set_length(item.segment_id, float(round(hq.drawn_length(item.segment, node_data))))
        elif chosen is clear:
            self.set_length(item.segment_id, None)
        elif chosen is delete:
            self._delete([], [item.segment_id])

    # ── Jumpers ───────────────────────────────────────────────────────────────

    def edit_jumper_length(self, loop: JumperLoopItem) -> None:
        """Type a jumper's length; empty puts it back on the project default."""
        default = hq.default_jumper_length()
        current = loop.route.length_mm if loop.route.length_source == "manual" else None
        text, ok = QInputDialog.getText(
            self._parent, "Jumper Length",
            f"Length of jumper {loop.wire_label} in mm\n"
            f"(empty: the default, {default:g} mm, flagged \"verify\"):",
            text=f"{current:g}" if current is not None else "")
        if not ok:
            return
        text = text.strip().replace(",", ".")
        try:
            value = float(text) if text else None
        except ValueError:
            QMessageBox.warning(self._parent, "Jumper Length", f"\"{text}\" is not a length in mm.")
            return
        self.set_jumper_length(loop.connection_id, value, loop.wire_label)

    def set_jumper_length(self, connection_id: int, length_mm: float | None, label: str = "") -> None:
        try:
            hq.set_jumper_length(connection_id, length_mm)
        except hq.HarnessError as exc:
            QMessageBox.warning(self._parent, "Jumper Length", str(exc))
            return
        self.refresh()
        name = label or "Jumper"
        self.status.emit(f"{name}: length set to {length_mm:g} mm." if length_mm is not None
                         else f"{name}: back to the default length "
                              f"({hq.default_jumper_length():g} mm) — verify it.")

    def _jumper_menu(self, loop: JumperLoopItem, screen_pos) -> None:
        r = loop.route
        menu = QMenu()
        set_len = menu.addAction("Set Jumper Length…")
        confirm = menu.addAction(f"Confirm Default Length ({hq.default_jumper_length():g} mm)")
        confirm.setEnabled(r.needs_verify)
        reset = menu.addAction("Reset to Default Length")
        reset.setEnabled(r.length_source == "manual")
        chosen = menu.exec(screen_pos)
        if chosen is set_len:
            self.edit_jumper_length(loop)
        elif chosen is confirm:
            self.set_jumper_length(loop.connection_id, hq.default_jumper_length(), loop.wire_label)
        elif chosen is reset:
            self.set_jumper_length(loop.connection_id, None, loop.wire_label)

    # ── Wiring tables ─────────────────────────────────────────────────────────

    def table_for_node(self, node_id: int) -> WiringTableItem | None:
        return next((t for t in self.tables.values() if t.table.node_id == node_id), None)

    def place_table(self, node_id: int) -> WiringTableItem | None:
        """Put a connector's or splice's wiring table beside it (up and to the right), then select it."""
        node = self.nodes.get(node_id)
        if node is None:
            return None
        p = self._snap(node.pos() + QPointF(12, -40))
        try:
            table = wtab.place_table(node_id, p.x(), p.y())
        except wtab.WiringTableError as exc:
            self._fail(exc)
            return None
        self.load()
        item = self.tables.get(table.id)
        if item is not None:
            self.show_items([item])
        self.status.emit(f"Wiring table for {node.node.display_name} placed — drag it where it goes; "
                         "the corner handle resizes it.")
        return item

    def remove_table(self, table_id: int) -> None:
        wtab.delete_table(table_id)
        self.load()
        self.status.emit("Wiring table removed.")

    def _table_menu(self, item: WiringTableItem, screen_pos) -> None:
        menu = QMenu()
        columns = menu.addAction("Columns…")
        reset = menu.addAction("Reset Size (100 %)")
        reset.setEnabled(abs(item.scale() - 1.0) > 1e-6)
        menu.addSeparator()
        remove = menu.addAction("Remove Wiring Table")
        chosen = menu.exec(screen_pos)
        if chosen is columns:
            self.edit_table_columns(item)
        elif chosen is reset:
            self._on_table_resized(item.table_id, 1.0)
        elif chosen is remove:
            self.remove_table(item.table_id)

    def edit_table_columns(self, item: WiringTableItem) -> None:
        from app.windows.dialogs.wiring_columns_dialog import WiringColumnsDialog
        dlg = WiringColumnsDialog(item.columns, self._parent)
        if dlg.exec() != WiringColumnsDialog.DialogCode.Accepted:
            return
        self.set_table_columns(item.table_id, dlg.columns)

    def set_table_columns(self, table_id: int, columns: list[str]) -> None:
        try:
            wtab.set_columns(table_id, columns)
        except wtab.WiringTableError as exc:
            self._fail(exc)
            return
        item = self.tables.get(table_id)
        fresh = wtab.get_table(table_id)
        if item is not None and fresh is not None:
            item.set_columns(fresh.columns)

    def _on_table_moved(self, table_id: int, x: float, y: float) -> None:
        self._save_selected_positions()
        wtab.move_table(table_id, x, y)

    def _on_table_resized(self, table_id: int, scale: float) -> None:
        try:
            wtab.set_scale(table_id, scale)
        except wtab.WiringTableError as exc:
            self._fail(exc)
            stored = wtab.get_table(table_id)
            scale = stored.scale if stored is not None else 1.0
        item = self.tables.get(table_id)
        if item is not None:
            item.setScale(scale)
            item.table.scale = scale
            node = self.nodes.get(item.table.node_id)
            if node is not None:
                item.set_anchor(node.pos())
        self.status.emit(f"Wiring table at {scale * 100:g} %.")

    def _save_selected_positions(self) -> None:
        """A drag moves every selected node and table: store all of them."""
        for it in self.scene.selectedItems():
            if isinstance(it, HarnessNodeItem):
                hq.move_node(it.node_id, it.node.x, it.node.y)
            elif isinstance(it, WiringTableItem):
                wtab.move_table(it.table_id, it.table.x, it.table.y)
            elif isinstance(it, ViewItem):
                from app.database import part_views as pv
                pv.move_view_item(it.item_id, it.record.x, it.record.y)

    # ── Node moves and selection ──────────────────────────────────────────────

    def _on_node_moved(self, node_id: int) -> None:
        # Splices on a segment whose end moved slide along with it.
        for frm, to, splices in self._chains.values():
            if node_id in (frm, to):
                a, b = self.nodes[frm].pos(), self.nodes[to].pos()
                for nid in splices:
                    sp = self.nodes[nid]
                    f = sp.node.position if sp.node.position is not None else 0.5
                    sp.setPos(QPointF(a.x() + f * (b.x() - a.x()), a.y() + f * (b.y() - a.y())))
                    sp_table = self.table_for_node(nid)            # its wiring table's leader follows (§181)
                    if sp_table is not None:
                        sp_table.set_anchor(sp.pos())
        for item in self.segments.values():
            seg = item.segment
            if node_id in (seg.from_node_id, seg.to_node_id):
                item.set_ends(self.nodes[seg.from_node_id].pos(), self.nodes[seg.to_node_id].pos())
        table = self.table_for_node(node_id)
        if table is not None:
            table.set_anchor(self.nodes[node_id].pos())
        for vitem in self.view_items.values():
            if vitem.node_id == node_id:
                vitem.set_anchor(self.nodes[node_id].pos())
        self._turn_views_near(node_id)
        self.accessories.rebuild()     # bands and symbols follow the segments
        self._place_breakout_labels()

    def _on_node_move_finished(self, node_id: int, x: float, y: float) -> None:
        self._save_selected_positions()   # a multi-selection drag moves them all
        hq.move_node(node_id, x, y)
        moved = {node_id} | {it.node_id for it in self.scene.selectedItems()
                             if isinstance(it, HarnessNodeItem)}
        for root_id, (frm, to, _splices) in self._chains.items():
            if moved & {frm, to}:
                hq.layout_splices(root_id)
        if self.true_scale and self.scale_check:
            self.refresh()   # drawn lengths changed

    def _on_selection(self) -> None:
        """Wire routing overlay: say which wires run through a selected segment."""
        try:
            selected = [it for it in self.scene.selectedItems() if isinstance(it, HarnessSegmentItem)]
        except RuntimeError:   # scene being destroyed
            return
        if len(selected) == 1:
            lines = selected[0].toolTip().split("\n")
            self.status.emit("  ·  ".join(line.strip() for line in lines if line.strip()))

    def wires_through(self, segment_id: int) -> list[int]:
        """wire_connection ids routed through this segment."""
        return hq.segment_wires(self.routes).get(segment_id, [])

    def show_items(self, items: list) -> None:
        """Select these items (only) and centre the view on them."""
        self.scene.clearSelection()
        for it in items:
            it.setSelected(True)
        if items:
            rect = items[0].sceneBoundingRect()
            for it in items[1:]:
                rect = rect.united(it.sceneBoundingRect())
            for view in self.scene.views():
                view.centerOn(rect.center())

    def node_for_instance(self, instance_id: int) -> HarnessNodeItem | None:
        return next((it for it in self.nodes.values() if it.instance_id == instance_id), None)

    def node_data(self) -> dict[int, HarnessNodeData]:
        return {nid: it.node for nid, it in self.nodes.items()}
