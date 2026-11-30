# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the Database Editor's Symbol Layouts tab (design log §125, §129,
§174; a window of its own before §174).

The layouts of each symbol type, a preview of a sample symbol drawn with
the chosen one, and its texts: drag a text in the preview, or set where it
goes (mm), its size, alignment and whether it is shown. Every change is
saved at once as its own undo step ("Symbol Layout"), and the open sheets
follow (layouts_changed).
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout,
    QGraphicsItem, QGraphicsLineItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView,
    QGroupBox, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton, QSpinBox,
    QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from app.database import symbol_layouts as sl
from app.database.undo import undo
from app.utils import theme

_ROLE = Qt.ItemDataRole.UserRole
_ALIGN_TITLES = [("", "Standard"), ("left", "Left end at the anchor"),
                 ("center", "Centred on the anchor"), ("right", "Right end at the anchor")]
_ANCHOR_TITLES = [("", "Its standard place"), ("top-left", "Top left of the symbol"),
                  ("top", "Top centre"), ("top-right", "Top right"), ("left", "Middle left"),
                  ("center", "Centre"), ("right", "Middle right"), ("bottom-left", "Bottom left"),
                  ("bottom", "Bottom centre"), ("bottom-right", "Bottom right")]
_HINTS = {
    "connector": "Designation and name are placed from a point of the symbol (Placed from), so they "
                 "keep their distance from that edge on connectors of any pin count; dragging picks "
                 "the nearest point.",
    "device": "Designation and name are placed from a point of the box (Placed from), so they keep "
              "their distance from that edge on boxes of any size; dragging picks the nearest point.",
    "sheet_port": "X moves along the wire (away from the connection point), Y across it "
                  "(negative = the net name's side, kept so when the port is turned).",
    "net_label": "Classic style: the box moves and sizes with the net name; the wire info is "
                 "only shown or hidden.",
    "splice": "The designation sits in the corner with the fewest wires; the move is from there.",
    "test_contact": "Designation and pin are placed from a point of the test contact's lead (Placed from); "
                    "the pin is drawn only on test contacts whose Show pin is ticked.",
}


def _sample(symbol_type: str):
    """A sample symbol of the type (its item, plus a wire to show it on, or None)."""
    from app.canvas.items.net_label_item import NetLabelItem
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.port_item import SheetPortItem
    from app.models.component import ComponentPin
    from app.models.instance import PlacementData
    from app.models.net import PORT_SHOWS_ZONE, NetLabelData, SheetPortData
    if symbol_type == "connector":
        pins = [ComponentPin(id=i, pin_number=str(i), gender="female") for i in range(1, 5)]
        return PlacementItem(PlacementData(component_type="connector", designation="X1",
                                           component_name="DT06-4S"), pins=pins), None
    if symbol_type == "device":
        pins = [ComponentPin(id=i, pin_number=str(i)) for i in range(1, 5)]
        return PlacementItem(PlacementData(component_type="device", designation="A1", component_name="ECU-MAIN",
                                           symbol_width_mm=30.0, symbol_height_mm=20.0, value="12 V"),
                            pins=pins), None
    if symbol_type == "test_contact":
        pins = [ComponentPin(id=1, pin_number="1", gender="female")]
        return PlacementItem(PlacementData(component_type="test_contact", designation="TP1.1",
                                           component_name="MX-064-TP", pin_text="1-1234567-1"),
                             pins=pins, default_gender="female"), None
    if symbol_type == "splice":
        pins = [ComponentPin(id=1, pin_number="1", x_offset_mm=-3.0), ComponentPin(id=2, pin_number="2", x_offset_mm=3.0)]
        return PlacementItem(PlacementData(component_type="splice", designation="SP1"), pins=pins), (-12.0, 12.0)
    if symbol_type == "sheet_port":
        item = SheetPortItem(SheetPortData(port_name="CAN_H", net_name="CAN_H", direction="out",
                                           shows=PORT_SHOWS_ZONE))
        item.set_references([("3.F8", "Power & Signals / F8")])
        return item, (-16.0, 0.0)
    item = NetLabelItem(NetLabelData(net_name=""))
    item.set_wire_info("IGN_FEED", "WIRE-1.0mm²-RD", "W002")
    return item, (-4.0, 22.0)


class _Handle(QGraphicsRectItem):
    """A text's place in the preview: drag it to move the text."""

    def __init__(self, dialog: "SymbolLayoutsPanel", key: str, rect: QRectF, shown: bool) -> None:
        super().__init__(rect)
        self._dialog, self.key = dialog, key
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setZValue(50)
        colour = QColor("#2F6FD0")
        pen = QPen(colour if shown else QColor("#999999"), 0)
        pen.setStyle(Qt.PenStyle.DashLine if shown else Qt.PenStyle.DotLine)
        self.setPen(pen)
        fill = QColor(colour)
        fill.setAlpha(30 if shown else 10)
        self.setBrush(QBrush(fill))
        title = dict(sl.SYMBOL_TYPES[dialog.symbol_type][1]).get(key, key)
        self.setToolTip(f"{title}{'' if shown else ' (hidden)'} — drag to move")

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        # Cmd / Shift-click adds or takes away; a click on one of several chosen keeps them all,
        # so that dragging moves them together (§174).
        super().mousePressEvent(event)
        self._dialog.handle_pressed(self.key)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        super().mouseReleaseEvent(event)
        scene = self.scene()
        moved = {h.key: (h.pos().x(), h.pos().y()) for h in (scene.items() if scene is not None else [])
                 if isinstance(h, _Handle) and h.pos() != QPointF(0, 0)}
        if moved:                         # after this event: the handles are then rebuilt
            QTimer.singleShot(0, lambda: self._dialog.move_texts(moved))


class _Preview(QGraphicsView):
    NUDGE_MM = 0.5                         # an arrow key moves the chosen texts this far (Shift: 0.1)

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)     # a box chooses several texts
        self.panel: SymbolLayoutsPanel | None = None

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        steps = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1),
                 Qt.Key.Key_Down: (0, 1)}
        step = steps.get(Qt.Key(event.key()))
        if step is None or self.panel is None:
            super().keyPressEvent(event)
            return
        mm = 0.1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else self.NUDGE_MM
        self.panel.nudge(step[0] * mm, step[1] * mm)
        event.accept()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self.fit()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.fit()

    def fit(self) -> None:
        """The sample symbol and its texts, with a margin, as large as fits."""
        scene = self.scene()
        if scene is not None and not scene.itemsBoundingRect().isNull():
            self.fitInView(scene.itemsBoundingRect().adjusted(-8, -8, 8, 8), Qt.AspectRatioMode.KeepAspectRatio)


STEP = "Symbol Layout"          # the undo step of each change made here


class SymbolLayoutsPanel(QWidget):
    """The Database Editor's Symbol Layouts tab: edit where the texts of each symbol type go."""

    layouts_changed = Signal()      # placements on the open sheets are to be redrawn

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.symbol_type = "connector"
        self._layout: sl.SymbolLayout | None = None
        self._item = None
        self._key = ""
        self._chosen: set[str] = set()     # the texts chosen in the preview (several: moved together)
        self._loading = False
        self._notify = QTimer(self)
        self._notify.setSingleShot(True)
        self._notify.setInterval(150)
        self._notify.timeout.connect(self.layouts_changed.emit)
        self._build_ui()
        self.loaded = False      # read from the project when first shown (reload)

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.currentItemChanged.connect(self._on_current)
        lv.addWidget(self._tree, 1)
        buttons = QHBoxLayout()
        self._new_btn = QPushButton(theme.plus("New…"))
        self._dup_btn = QPushButton("Duplicate…")
        self._ren_btn = QPushButton("Rename…")
        self._del_btn = QPushButton("Delete")
        self._def_btn = QPushButton("Set as Default")
        for b, slot in ((self._new_btn, self._new), (self._dup_btn, self._duplicate),
                        (self._ren_btn, self._rename), (self._del_btn, self._delete),
                        (self._def_btn, self._set_default)):
            b.clicked.connect(slot)
            buttons.addWidget(b)
        lv.addLayout(buttons)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self._title = QLabel()
        self._title.setStyleSheet("font-weight: bold;")
        rv.addWidget(self._title)
        self._scene = QGraphicsScene(self)
        self._scene.selectionChanged.connect(self._on_selection)
        self._scene.setBackgroundBrush(QBrush(QColor("white")))     # as on a sheet's page
        self._view = _Preview(self._scene)
        self._view.panel = self
        self._view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._view.setMinimumHeight(240)
        rv.addWidget(self._view, 1)
        self._hint = QLabel()
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet("color: grey;")
        rv.addWidget(self._hint)

        box = QGroupBox("Text")
        form = QFormLayout(box)
        self._text_combo = QComboBox()
        self._text_combo.currentIndexChanged.connect(self._on_text_chosen)
        form.addRow("Text:", self._text_combo)
        self._shown = QCheckBox("Shown")
        self._shown.toggled.connect(self._on_form)
        form.addRow("", self._shown)
        self._anchor = QComboBox()
        for value, title in _ANCHOR_TITLES:
            self._anchor.addItem(title, value)
        self._anchor.currentIndexChanged.connect(self._on_form)
        form.addRow("Placed from:", self._anchor)
        self._dx = self._spin(" mm")
        self._dy = self._spin(" mm")
        form.addRow("Right (X):", self._dx)
        form.addRow("Down (Y):", self._dy)
        self._size = QSpinBox()
        self._size.setRange(int(sl.SIZE_RANGE[0] * 100), int(sl.SIZE_RANGE[1] * 100))
        self._size.setSingleStep(10)
        self._size.setSuffix(" %")
        self._size.valueChanged.connect(self._on_form)
        form.addRow("Size:", self._size)
        self._align = QComboBox()
        for value, title in _ALIGN_TITLES:
            self._align.addItem(title, value)
        self._align.currentIndexChanged.connect(self._on_form)
        form.addRow("Alignment:", self._align)
        reset = QPushButton("Reset This Text")
        reset.clicked.connect(self._reset_text)
        form.addRow("", reset)
        rv.addWidget(box)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([300, 600])
        layout = QVBoxLayout(self)
        intro = QLabel("Where the texts of each kind of symbol go. A component uses its type's default "
                       "layout unless it names another (Components tab → its page → Symbol layout). "
                       "Changes are saved at once; the open sheets follow.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        layout.addWidget(split, 1)

    def _spin(self, suffix: str) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(-sl.OFFSET_RANGE, sl.OFFSET_RANGE)
        spin.setDecimals(1)
        spin.setSingleStep(0.5)
        spin.setSuffix(suffix)
        spin.valueChanged.connect(self._on_form)
        return spin

    # ── The list ──────────────────────────────────────────────────────────────

    def reload(self) -> None:
        """Read the layouts from the open project again (shown, after undo / redo, another project)."""
        self.loaded = True
        self._reload_tree()

    def _reload_tree(self, select: int | None = None) -> None:
        keep = select if select is not None else (self._layout.id if self._layout else None)
        self._tree.blockSignals(True)
        self._tree.clear()
        current = None
        for symbol_type, (title, _texts) in sl.SYMBOL_TYPES.items():
            top = QTreeWidgetItem([title])
            top.setData(0, _ROLE, ("type", symbol_type))
            top.setFlags(top.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self._tree.addTopLevelItem(top)
            for lay in sl.get_layouts(symbol_type):
                n = len(sl.users(lay.id))
                text = lay.name + ("   ★ default" if lay.is_default else "") + (
                    f"   ({n} component{'s' if n != 1 else ''})" if n else "")
                child = QTreeWidgetItem([text])
                child.setData(0, _ROLE, ("layout", lay.id))
                top.addChild(child)
                if lay.id == keep or (keep is None and current is None):
                    current = child
            top.setExpanded(True)
        if current is None:                  # the one shown is gone (undone): the first instead
            tops = [self._tree.topLevelItem(i) for i in range(self._tree.topLevelItemCount())]
            current = next((top.child(0) for top in tops if top is not None and top.childCount()), None)
        self._tree.blockSignals(False)
        if current is not None:
            self._tree.setCurrentItem(current)
            self._on_current(current, None)

    def select_layout(self, layout_id: int) -> None:
        self._reload_tree(select=layout_id)

    def _on_current(self, item: QTreeWidgetItem | None, _prev) -> None:
        data = item.data(0, _ROLE) if item is not None else None
        if not data or data[0] != "layout":
            return
        self._layout = sl.get_layout(data[1])
        if self._layout is None:
            return
        self.symbol_type = self._layout.symbol_type
        title = sl.SYMBOL_TYPES[self.symbol_type][0]
        self._title.setText(f"{title} — {self._layout.name}" + ("  (default)" if self._layout.is_default else ""))
        self._hint.setText("Drag a text in the preview to move it. " + _HINTS.get(self.symbol_type, ""))
        self._loading = True
        self._text_combo.clear()
        for key, text_title in sl.SYMBOL_TYPES[self.symbol_type][1]:
            self._text_combo.addItem(text_title, key)
        self._loading = False
        self._key = self._text_combo.currentData() or ""
        self._chosen = set()
        self._build_preview()
        self._anchor_old_moves()
        self._load_form()

    # ── Preview ───────────────────────────────────────────────────────────────

    def _build_preview(self) -> None:
        self._scene.blockSignals(True)
        self._scene.clear()
        self._scene.blockSignals(False)
        self._item, wire = _sample(self.symbol_type)
        self._item.layout_override = self._layout
        if wire is not None:
            line = QGraphicsLineItem(wire[0], 0.0, wire[1], 0.0)
            line.setPen(QPen(theme.PAL.wire, 0.35))
            self._scene.addItem(line)
        self._scene.addItem(self._item)
        self._place_handles()
        self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-40, -30, 40, 30))
        self._view.fit()
        QTimer.singleShot(0, self._view.fit)        # once the view has its size

    def _place_handles(self) -> None:
        self._scene.blockSignals(True)          # rebuilt: what is chosen stays chosen
        for it in [i for i in self._scene.items() if isinstance(i, _Handle)]:
            self._scene.removeItem(it)
        self._scene.blockSignals(False)
        if self._item is None or self._layout is None:
            return
        self._item.prepareGeometryChange()
        self._item.update()
        chosen = self._chosen or {self._key}
        self._scene.blockSignals(True)
        for key, rect in self._item.text_rects().items():
            handle = _Handle(self, key, self._item.mapRectToScene(rect), self._layout.text(key).shown)
            self._scene.addItem(handle)
            handle.setSelected(key in chosen)
        self._scene.blockSignals(False)

    def select_text(self, key: str) -> None:
        index = self._text_combo.findData(key)
        if index >= 0:
            self._text_combo.setCurrentIndex(index)

    def handle_pressed(self, key: str) -> None:
        """A handle clicked (Qt has chosen or unchosen it): the form shows that text."""
        self._chosen = {h.key for h in self._scene.selectedItems() if isinstance(h, _Handle)}
        if key in self._chosen or not self._chosen:
            self._show_in_form(key)

    def _on_selection(self) -> None:
        """A box drawn round texts in the preview: they are the chosen ones."""
        chosen = {h.key for h in self._scene.selectedItems() if isinstance(h, _Handle)}
        self._chosen = chosen
        if chosen and self._key not in chosen:
            self._show_in_form(sorted(chosen)[0])

    def _show_in_form(self, key: str) -> None:
        index = self._text_combo.findData(key)
        if index >= 0 and key != self._key:
            self._loading = True
            self._text_combo.setCurrentIndex(index)
            self._loading = False
            self._key = key
            self._load_form()

    def move_text(self, key: str, dx: float, dy: float) -> None:
        """One text moved by (dx, dy) scene mm (see move_texts)."""
        self.move_texts({key: (dx, dy)})
        self._key = key
        self._load_form()

    def move_texts(self, moves: dict[str, tuple[float, float]]) -> None:
        """
        Handles dragged by (dx, dy) scene mm, as one undo step: the preview
        symbol is unturned, so that is its own frame. A text that takes an
        anchor is then placed from the symbol's point nearest to it.
        """
        if self._layout is None or not moves:
            return
        for key, (dx, dy) in moves.items():
            style = self._layout.text(key)
            moved = replace(style, dx=round(style.dx + dx, 2), dy=round(style.dy + dy, 2))
            if self._anchored(key):
                moved = self._symbol().rebased(key, moved)
            self._layout.texts[key] = moved
        if len(moves) > 1:
            self._chosen = set(moves)
        self._save()
        self._load_form()

    def nudge(self, dx: float, dy: float) -> None:
        """The arrow keys: the chosen texts (or the one in the form) move by (dx, dy) mm."""
        keys = self._chosen or ({self._key} if self._key else set())
        self.move_texts({k: (dx, dy) for k in keys})

    def _symbol(self):
        """The preview's connector or device (the symbols whose texts take an anchor)."""
        from app.canvas.items.placement_item import PlacementItem
        assert isinstance(self._item, PlacementItem)
        return self._item

    def _anchored(self, key: str) -> bool:
        return (self.symbol_type, key) in sl.ANCHORED_TEXTS and self._item is not None

    def _anchor_old_moves(self) -> None:
        """
        Texts moved before anchors existed were measured from their standard
        place, which moves with the pin count; they are anchored as they appear
        on the sample symbol, the one they were placed on.
        """
        if self._layout is None:
            return
        changed = False
        for key, style in list(self._layout.texts.items()):
            if self._anchored(key) and not style.anchor and (style.dx or style.dy):
                self._layout.texts[key] = self._symbol().rebased(key, style)
                changed = True
        if changed:
            with undo.step(STEP):
                sl.save_texts(self._layout.id, self._layout.texts)
            self._place_handles()
            self._notify.start()

    # ── The text's form ───────────────────────────────────────────────────────

    def _on_text_chosen(self, _index: int) -> None:
        if self._loading:
            return
        self._key = self._text_combo.currentData() or ""
        self._chosen = {self._key}
        self._load_form()
        self._scene.blockSignals(True)
        for it in self._scene.items():
            if isinstance(it, _Handle):
                it.setSelected(it.key == self._key)
        self._scene.blockSignals(False)

    def _load_form(self) -> None:
        if self._layout is None or not self._key:
            return
        style = self._layout.text(self._key)
        self._loading = True
        self._shown.setChecked(style.shown)
        self._anchor.setEnabled(self._anchored(self._key))
        self._anchor.setCurrentIndex(max(self._anchor.findData(style.anchor), 0))
        self._dx.setValue(style.dx)
        self._dy.setValue(style.dy)
        self._size.setValue(round(style.size * 100))
        self._align.setCurrentIndex(max(self._align.findData(style.align), 0))
        self._loading = False

    def _on_form(self, *_args) -> None:
        if self._loading or self._layout is None or not self._key:
            return
        old = self._layout.text(self._key)
        new = sl.TextStyle(shown=self._shown.isChecked(), dx=self._dx.value(), dy=self._dy.value(),
                           size=self._size.value() / 100.0, align=self._align.currentData() or "",
                           anchor=self._anchor.currentData() or "")
        if self._anchored(self._key):
            new = self._keep_in_place(old, new)
        self._store(self._key, new)
        self._load_form()

    def _keep_in_place(self, old: sl.TextStyle, new: sl.TextStyle) -> sl.TextStyle:
        """
        A text with an anchor: another anchor chosen — the text stays where it
        is, measured from the new point ("its standard place" puts it back
        there); resized while above its anchor — it grows upwards, its bottom
        staying put.
        """
        if new.anchor != old.anchor:
            if not new.anchor:
                return replace(new, dx=0.0, dy=0.0)
            return self._symbol().rebased(self._key, replace(new, anchor=old.anchor, dx=old.dx, dy=old.dy),
                                      anchor=new.anchor)
        if new.anchor and new.size != old.size:
            symbol = self._symbol()
            before, after = symbol.visible_rect(self._key, old), symbol.visible_rect(self._key, new)
            body = symbol.anchor_body(self._key)
            if before is not None and after is not None and body is not None:
                from app.canvas.text_layout import anchor_point
                if before.bottom() <= anchor_point(body, new.anchor).y() + 0.01:
                    new = replace(new, dy=round(new.dy - (after.bottom() - before.bottom()), 2))
        if not new.anchor and (new.dx or new.dy):
            new = self._symbol().rebased(self._key, new)
        return new

    def _reset_text(self) -> None:
        if self._layout is not None and self._key:
            self._store(self._key, sl.TextStyle())
            self._load_form()

    def _store(self, key: str, style: sl.TextStyle) -> None:
        """Save the text's style at once; the preview and (shortly) the open sheets follow."""
        assert self._layout is not None
        self._layout.texts[key] = style
        self._save()

    def _save(self) -> None:
        assert self._layout is not None
        with undo.step(STEP):
            sl.save_texts(self._layout.id, self._layout.texts)
        self._place_handles()
        self._notify.start()

    # ── Layouts ───────────────────────────────────────────────────────────────

    def _ask_name(self, title: str, text: str = "") -> str | None:
        name, ok = QInputDialog.getText(self, title, "Name:", text=text)
        return name.strip() if ok and name.strip() else None

    def _selected_type(self) -> str:
        item = self._tree.currentItem()
        data = item.data(0, _ROLE) if item is not None else None
        return data[1] if data and data[0] == "type" else self.symbol_type

    def _new(self) -> None:
        symbol_type = self._selected_type()
        title = sl.SYMBOL_TYPES[symbol_type][0]
        name = self._ask_name(f"New {title} Layout")
        if name:
            self._apply(lambda: sl.create_layout(symbol_type, name))

    def _duplicate(self) -> None:
        if self._layout is not None:
            layout = self._layout
            name = self._ask_name("Duplicate Layout", f"{layout.name} copy")
            if name:
                self._apply(lambda: sl.duplicate_layout(layout.id, name))

    def _rename(self) -> None:
        if self._layout is not None:
            layout = self._layout
            name = self._ask_name("Rename Layout", layout.name)
            if name and name != layout.name:
                self._apply(lambda: sl.rename_layout(layout.id, name) or layout.id)

    def _delete(self) -> None:
        if self._layout is None:
            return
        layout = self._layout
        if QMessageBox.question(self, "Delete Layout", f"Delete the layout '{layout.name}'?") \
                != QMessageBox.StandardButton.Yes:
            return
        self._layout = None
        self._apply(lambda: sl.delete_layout(layout.id), fallback=layout)

    def _set_default(self) -> None:
        if self._layout is not None:
            layout = self._layout
            self._apply(lambda: sl.set_default(layout.id) or layout.id)

    def _apply(self, action, fallback: sl.SymbolLayout | None = None) -> None:
        try:
            with undo.step(STEP):
                new_id = action()
        except ValueError as exc:
            if fallback is not None:
                self._layout = fallback
            QMessageBox.warning(self, "Symbol Layouts", str(exc))
            return
        self._reload_tree(select=new_id if isinstance(new_id, int) else None)
        self._notify.start()
