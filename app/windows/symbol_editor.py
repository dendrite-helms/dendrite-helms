# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the symbol editor (Phase 11e part 2, design log §163).

A window with a mm grid where a symbol is drawn: lines, polylines,
rectangles, circles, arcs, texts and fields, and three kinds of points —
pins (where wires attach, with the way the wire leaves), built-in connector
spots, and (the same as pins, named by the part) cable pins. Beside the
drawing a checklist of what the part needs placed, ticked off as placed.

    Tools       click to place: Line (2 clicks), Polyline (clicks; double-click
                or Enter ends, on its first point closes), Rectangle (2 corners),
                Circle (centre, a point on it), Arc (centre, start, end —
                clockwise), Text, Field, Pin, Connector Spot.
    Select      click, Shift+click, drag a box; drag to move; double-click or
                right-click for its properties; Delete; R turns the selection
                90°, M mirrors it; Cmd+D duplicates; Cmd+Z / Shift+Cmd+Z.
    Grid        shapes snap to the drawing grid, pins and spots to the pin grid
                (so the symbol resizes in steps on the sheets' wire grid).

`SymbolEditor.result_data()` is the drawing (app/models/symbol.py) after Save.

**Correcting a view** (`view=True`, design log §163 part 2b): the same window
on a connector's or device's view — its lines only (no texts, fields, pins or
spots). A top view carries one point, **segment**: where the harness segment
ends on it and the way it leaves; it can be moved and turned, not deleted.

**A company frame** (`frame=True`, design log §164): a title block or a
border — lines, texts and fields only; the Field tool lists the title
block's values ({PROJECT}, {TITLE}, {REV1_CHANGE} …), a text can be given
the width it must fit, a rectangle can be marked as the logo's place.

**Import DXF…** adds a DXF drawing's lines, arcs, circles and texts
(app/cad/dxf_import.py) as a starting point, selected, to be moved into place.
"""

from __future__ import annotations

import copy
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QKeySequence, QPainter, QPainterPath, QPainterPathStroker, QPen, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGraphicsItem,
    QGraphicsPathItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMenu, QMessageBox, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from app.canvas import symbol_drawing as sd
from app.models import symbol as sm
from app.utils.constants import APP_NAME

SELECT, LINE, POLYLINE, RECT, CIRCLE, ARC, TEXT, FIELD, PIN, SPOT = (
    "select", "line", "polyline", "rect", "circle", "arc", "text", "field", "pin", "spot")
TOOLS = [(SELECT, "Select", "Select, move and edit (Esc)"),
         (LINE, "Line", "Click its two ends"),
         (POLYLINE, "Polyline", "Click its points; double-click or Enter ends it, on the first point closes it"),
         (RECT, "Rectangle", "Click two opposite corners"),
         (CIRCLE, "Circle", "Click its centre, then a point on it"),
         (ARC, "Arc", "Click its centre, its start and its end (clockwise)"),
         (TEXT, "Text", "Click where a fixed text goes"),
         (FIELD, "Field", "Click where a text filled on the sheet goes: the designation, the part number …"),
         (PIN, "Pin", "Click where a wire attaches"),
         (SPOT, "Connector Spot", "Click where a built-in connector sits")]
DRAW_GRID_MM = 0.5
PIN_GRIDS = (2.5, 5.0, 1.25, 0.5)
_LINE = QColor("#1F2937")
_BODY = QColor("#FFFFFF")
_SELECT = QColor("#2563EB")
_PIN = QColor("#B45309")
_SPOT = QColor("#047857")
_HIT_MM = 1.0


def _snap(v: float, grid: float) -> float:
    return round(round(v / grid) * grid, 3) if grid > 0 else v


def kind_of(elem: dict) -> str:
    return "shape" if "t" in elem else "pin" if "name" in elem else "spot"


class ElemItem(QGraphicsItem):
    """One shape, pin or connector spot of the symbol being drawn."""

    def __init__(self, elem: dict, pin_grid: float) -> None:
        super().__init__()
        self.elem = elem
        self.pin_grid = pin_grid
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue({"shape": 1, "spot": 2, "pin": 3}[kind_of(elem)])

    @property
    def kind(self) -> str:
        return kind_of(self.elem)

    def _spot_path(self) -> QPainterPath:
        """A built-in connector's spot: its spine (6 mm) and an arrow the way it faces."""
        e = self.elem
        dx, dy = sm.DIR_VECTORS[e["facing"]]
        px, py = -dy, dx
        x, y = e["x"], e["y"]
        path = QPainterPath()
        path.moveTo(x - px * 3, y - py * 3)
        path.lineTo(x + px * 3, y + py * 3)
        path.moveTo(x, y)
        path.lineTo(x + dx * 4, y + dy * 4)
        path.lineTo(x + dx * 2.8 + px * 0.9, y + dy * 2.8 + py * 0.9)
        path.moveTo(x + dx * 4, y + dy * 4)
        path.lineTo(x + dx * 2.8 - px * 0.9, y + dy * 2.8 - py * 0.9)
        return path

    def _pin_path(self) -> QPainterPath:
        e = self.elem
        dx, dy = sm.DIR_VECTORS[e["dir"]]
        path = QPainterPath()
        path.addEllipse(QPointF(e["x"], e["y"]), 0.8, 0.8)
        path.moveTo(e["x"] + dx * 0.8, e["y"] + dy * 0.8)
        path.lineTo(e["x"] + dx * 2.6, e["y"] + dy * 2.6)
        return path

    def _label(self) -> tuple[float, float, str, str]:
        e = self.elem
        if self.kind == "pin":
            x, y, align = sd.pin_name_place(e)
            return x, y, e["name"] + ("" if e.get("show", True) else "  (hidden)"), align
        dx, dy = sm.DIR_VECTORS[e["facing"]]
        return e["x"] - dx * 1.2 - (1.0 if dx == 0 else 0), e["y"] - dy * 1.2 - (2.0 if dy == 0 else 0), e["slot"], \
            ("right" if dx > 0 else "left" if dx < 0 else "right")

    def outline(self) -> QPainterPath:
        if self.kind == "pin":
            return self._pin_path()
        if self.kind == "spot":
            return self._spot_path()
        if self.elem["t"] == "text":
            path = QPainterPath()
            path.addRect(sd.text_rect(self.elem))
            return path
        return sd.shape_path(self.elem)

    def boundingRect(self) -> QRectF:
        rect = self.outline().boundingRect()
        if self.kind != "shape":
            x, y, text, align = self._label()
            rect = rect.united(sd.text_rect({"p": [x, y], "h": sd.PIN_NAME_MM, "a": align}, text))
        return rect.adjusted(-1.5, -1.5, 1.5, 1.5)

    def shape(self) -> QPainterPath:  # type: ignore[override]
        path = self.outline()
        if self.kind == "shape" and self.elem["t"] != "text" and not self.elem.get("fill"):
            stroker = QPainterPathStroker()
            stroker.setWidth(2 * _HIT_MM)
            return stroker.createStroke(path)
        if self.kind != "shape":
            stroker = QPainterPathStroker()
            stroker.setWidth(2 * _HIT_MM)
            return stroker.createStroke(path).united(path)
        return path

    def paint(self, painter: QPainter, option, widget=None) -> None:
        sel = self.isSelected()
        if self.kind == "shape":
            sd.paint_shape(painter, self.elem, _SELECT if sel else _LINE, _BODY)
            if sel and self.elem["t"] == "text":
                pen = QPen(_SELECT, 0)
                pen.setStyle(Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(sd.text_rect(self.elem))
            return
        colour = _SELECT if sel else _PIN if self.kind == "pin" else _SPOT
        painter.setPen(QPen(colour, 0.3))
        painter.setBrush(QBrush(QColor("#FFFFFF")) if self.kind == "pin" else Qt.BrushStyle.NoBrush)
        painter.drawPath(self.outline())
        x, y, text, align = self._label()
        sd.paint_text(painter, x, y, text, sd.PIN_NAME_MM, align, colour, bold=True)

    def itemChange(self, change, value):  # type: ignore[override]
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            # Everything dragged together moves by the same step: the pin grid when a
            # pin or spot is among them, so they stay on it.
            scene = self.scene()
            grid = DRAW_GRID_MM
            if scene is not None and any(isinstance(it, ElemItem) and it.kind != "shape"
                                         for it in scene.selectedItems()):
                grid = self.pin_grid
            return QPointF(_snap(value.x(), grid), _snap(value.y(), grid))
        return super().itemChange(change, value)


class EditorScene(QGraphicsScene):
    """The drawing: the tools' clicks, the preview, moving and selecting."""

    changed_by_user = Signal()                 # the drawing changed: take a snapshot
    tool_done = Signal()                       # a one-shot dialog tool placed its element
    edit_requested = Signal(object)            # an ElemItem double-clicked
    place_requested = Signal(str, float, float)  # TEXT / FIELD / PIN / SPOT clicked at x, y
    status = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.tool = SELECT
        self.pin_grid = PIN_GRIDS[0]
        self._clicks: list[QPointF] = []
        self._preview = QGraphicsPathItem()
        pen = QPen(_SELECT, 0)
        pen.setStyle(Qt.PenStyle.DashLine)
        self._preview.setPen(pen)
        self._preview.setZValue(10)
        self.addItem(self._preview)
        self._moved_from: dict = {}
        self.setSceneRect(-150, -150, 300, 300)

    def set_room(self, left: float, top: float, right: float, bottom: float) -> None:
        """Room for a larger drawing (a company frame's border is a whole page)."""
        self.setSceneRect(left - 50, top - 50, right - left + 100, bottom - top + 100)

    # ── Elements ────────────────────────────────────────────────────────────

    def elems(self) -> list[ElemItem]:
        return [it for it in self.items() if isinstance(it, ElemItem)]

    def add_elem(self, elem: dict) -> ElemItem:
        item = ElemItem(elem, self.pin_grid)
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, self.tool == SELECT)
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, self.tool == SELECT)
        self.addItem(item)
        return item

    def load(self, data: dict) -> None:
        for it in self.elems():
            self.removeItem(it)
        for s in data.get("shapes", []):
            self.add_elem(copy.deepcopy(s))
        for s in data.get("spots", []):
            self.add_elem(copy.deepcopy(s))
        for p in data.get("pins", []):
            self.add_elem(copy.deepcopy(p))

    def data(self) -> dict:
        out = sm.empty()
        ordered = [it for it in reversed(self.items()) if isinstance(it, ElemItem)]   # as drawn: oldest first
        for it in ordered:
            out[{"shape": "shapes", "pin": "pins", "spot": "spots"}[it.kind]].append(copy.deepcopy(it.elem))
        return out

    def set_tool(self, tool: str) -> None:
        self.tool = tool
        self._clicks = []
        self._preview.setPath(QPainterPath())
        if tool != SELECT:
            self.clearSelection()
        for it in self.elems():
            it.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, tool == SELECT)
            it.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, tool == SELECT)

    def set_pin_grid(self, grid: float) -> None:
        self.pin_grid = grid
        for it in self.elems():
            it.pin_grid = grid
        self.update()

    # ── Background: the grid ────────────────────────────────────────────────

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # type: ignore[override]
        painter.fillRect(rect, QColor("#FFFFFF"))
        scale = painter.worldTransform().m11()
        step = self.pin_grid
        while step * scale < 8:
            step *= 2
        pen = QPen(QColor("#E5E7EB"), 0)
        painter.setPen(pen)
        x = math.floor(rect.left() / step) * step
        while x <= rect.right():
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += step
        y = math.floor(rect.top() / step) * step
        while y <= rect.bottom():
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += step
        painter.setPen(QPen(QColor("#9CA3AF"), 0))
        painter.drawLine(QPointF(-3, 0), QPointF(3, 0))
        painter.drawLine(QPointF(0, -3), QPointF(0, 3))

    # ── Tools ───────────────────────────────────────────────────────────────

    def _at(self, pos: QPointF) -> QPointF:
        grid = self.pin_grid if self.tool in (PIN, SPOT) else DRAW_GRID_MM
        return QPointF(_snap(pos.x(), grid), _snap(pos.y(), grid))

    def _shape_from(self, pts: list[QPointF], closing: bool = False) -> dict | None:
        """The shape the clicks so far make (with a last, moving point): None when not enough."""
        t = self.tool
        if t == LINE and len(pts) == 2 and pts[0] != pts[1]:
            return {"t": "line", "p": [pts[0].x(), pts[0].y(), pts[1].x(), pts[1].y()]}
        if t == POLYLINE and len(pts) >= 2:
            flat = [v for p in pts for v in (p.x(), p.y())]
            return {"t": "polyline", "p": flat, **({"closed": True} if closing else {})}
        if t == RECT and len(pts) == 2:
            w, h = abs(pts[1].x() - pts[0].x()), abs(pts[1].y() - pts[0].y())
            if w > 0 and h > 0:
                return {"t": "rect", "p": [min(pts[0].x(), pts[1].x()), min(pts[0].y(), pts[1].y()), w, h]}
        if t == CIRCLE and len(pts) == 2:
            r = math.hypot(pts[1].x() - pts[0].x(), pts[1].y() - pts[0].y())
            if r > 0:
                return {"t": "circle", "p": [pts[0].x(), pts[0].y(), round(r, 3)]}
        if t == ARC and len(pts) >= 2:
            c = pts[0]
            r = math.hypot(pts[1].x() - c.x(), pts[1].y() - c.y())
            if r <= 0:
                return None
            a0 = math.degrees(math.atan2(pts[1].y() - c.y(), pts[1].x() - c.x()))
            if len(pts) == 2:
                return {"t": "line", "p": [c.x(), c.y(), pts[1].x(), pts[1].y()]}
            a1 = math.degrees(math.atan2(pts[2].y() - c.y(), pts[2].x() - c.x()))
            if abs((a1 - a0) % 360) < 1e-6:
                return None
            return {"t": "arc", "p": [c.x(), c.y(), round(r, 3), round(a0 % 360, 3), round(a1 % 360, 3)]}
        return None

    def _finish(self, shape: dict | None) -> None:
        self._clicks = []
        self._preview.setPath(QPainterPath())
        if shape is None:
            return
        try:
            tidy = sm.clean({"shapes": [shape]})["shapes"][0]
        except sm.SymbolError as exc:
            self.status.emit(str(exc))
            return
        self.add_elem(tidy)
        self.changed_by_user.emit()

    def finish_polyline(self) -> None:
        if self.tool == POLYLINE and len(self._clicks) >= 2:
            self._finish(self._shape_from(self._clicks))
        else:
            self._clicks = []
            self._preview.setPath(QPainterPath())

    def cancel(self) -> bool:
        """Esc: give up what is half drawn. Returns whether there was something."""
        had = bool(self._clicks)
        self._clicks = []
        self._preview.setPath(QPainterPath())
        return had

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if self.tool == SELECT or event.button() != Qt.MouseButton.LeftButton:
            self._moved_from = {it: QPointF(it.pos()) for it in self.elems()}
            super().mousePressEvent(event)
            return
        p = self._at(event.scenePos())
        if self.tool in (TEXT, FIELD, PIN, SPOT):
            self.place_requested.emit(self.tool, p.x(), p.y())
            event.accept()
            return
        if self.tool == POLYLINE and len(self._clicks) >= 2 and p == self._clicks[0]:
            self._finish(self._shape_from(self._clicks, closing=True))       # back on its first point: closed
            event.accept()
            return
        if self._clicks and p == self._clicks[-1]:
            event.accept()
            return
        self._clicks.append(p)
        need = {LINE: 2, RECT: 2, CIRCLE: 2, ARC: 3}.get(self.tool)
        if need is not None and len(self._clicks) == need:
            self._finish(self._shape_from(self._clicks))
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        if self.tool == POLYLINE:
            self.finish_polyline()
            event.accept()
            return
        if self.tool == SELECT:
            item = next((it for it in self.items(event.scenePos()) if isinstance(it, ElemItem)), None)
            if item is not None:
                self.edit_requested.emit(item)
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self.tool != SELECT and self._clicks:
            shape = self._shape_from(self._clicks + [self._at(event.scenePos())])
            self._preview.setPath(sd.shape_path(shape) if shape else QPainterPath())
        p = self._at(event.scenePos())
        self.status.emit(f"x {p.x():g}  y {p.y():g} mm")
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        super().mouseReleaseEvent(event)
        if self.tool != SELECT:
            return
        moved = False
        for it in self.elems():                       # bake a drag into the elements' own coordinates
            if it.pos() != QPointF(0, 0):
                it.prepareGeometryChange()
                it.elem = sm.moved(it.elem, it.pos().x(), it.pos().y())
                it.setPos(0, 0)
                moved = True
        if moved:
            self.changed_by_user.emit()


class EditorView(QGraphicsView):
    def __init__(self, scene: EditorScene, parent=None) -> None:
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.scale(8, 8)

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        now = self.transform().m11()
        if 0.03 <= now * factor <= 80:
            self.scale(factor, factor)

    def fit(self, rect: QRectF) -> None:
        if rect.width() <= 0 or rect.height() <= 0:
            self.centerOn(0, 0)
            return
        self.resetTransform()
        k = min(self.viewport().width() / (rect.width() + 20), self.viewport().height() / (rect.height() + 20))
        k = min(max(k, 0.04), 16.0)
        self.scale(k, k)
        self.centerOn(rect.center())


# ── Property dialogs ────────────────────────────────────────────────────────

def _form_dialog(parent, title: str) -> tuple[QDialog, QFormLayout, QDialogButtonBox]:
    dlg = QDialog(parent)
    dlg.setWindowTitle(f"{APP_NAME} — {title}")
    lay = QVBoxLayout(dlg)
    form = QFormLayout()
    lay.addLayout(form)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    lay.addWidget(buttons)
    return dlg, form, buttons


def edit_pin(parent, pin: dict, names: list[str]) -> dict | None:
    """Name (one the part still needs, or typed), the way the wire leaves, name shown or not."""
    dlg, form, _b = _form_dialog(parent, "Pin")
    name = QComboBox()
    name.setEditable(True)
    name.addItems(names)
    name.setCurrentText(pin.get("name", names[0] if names else ""))
    direction = QComboBox()
    for d in sm.DIRS:
        direction.addItem({"up": "Up", "down": "Down", "left": "To the left", "right": "To the right"}[d], d)
    direction.setCurrentIndex(sm.DIRS.index(pin.get("dir", "up")))
    show = QCheckBox("Show the pin's name on the sheet")
    show.setChecked(bool(pin.get("show", True)))
    form.addRow("Pin:", name)
    form.addRow("The wire leaves:", direction)
    form.addRow("", show)
    if dlg.exec() != QDialog.DialogCode.Accepted or not name.currentText().strip():
        return None
    return {**pin, "name": name.currentText().strip(), "dir": direction.currentData(), "show": show.isChecked()}


def edit_spot(parent, spot: dict, slots: list[str]) -> dict | None:
    dlg, form, _b = _form_dialog(parent, "Built-in Connector Spot")
    slot = QComboBox()
    slot.setEditable(True)
    slot.addItems(slots)
    slot.setCurrentText(spot.get("slot", slots[0] if slots else "X1"))
    facing = QComboBox()
    for d in sm.DIRS:
        facing.addItem({"up": "Up", "down": "Down", "left": "To the left", "right": "To the right"}[d], d)
    facing.setCurrentIndex(sm.DIRS.index(spot.get("facing", "right")))
    form.addRow("Slot:", slot)
    form.addRow("It faces:", facing)
    note = QLabel("The connector is drawn as on the box: its pin column, with the middle of its line here.")
    note.setWordWrap(True)
    note.setStyleSheet("color: grey;")
    form.addRow(note)
    if dlg.exec() != QDialog.DialogCode.Accepted or not slot.currentText().strip():
        return None
    return {**spot, "slot": slot.currentText().strip(), "facing": facing.currentData()}


def edit_text(parent, shape: dict, field: bool = False, fields: dict[str, str] | None = None) -> dict | None:
    dlg, form, _b = _form_dialog(parent, "Field" if field else "Text")
    text = QLineEdit(shape.get("s", ""))
    pick = QComboBox()
    pick.addItem("— insert a field —", "")
    for key, label in (fields or sm.FIELDS).items():
        pick.addItem(f"{label}  {{{key}}}", key)
    pick.activated.connect(lambda _i: (text.insert("{" + pick.currentData() + "}") if pick.currentData() else None,
                                       pick.setCurrentIndex(0)))
    height = QDoubleSpinBox()
    height.setRange(0.5, 50)
    height.setSingleStep(0.5)
    height.setSuffix(" mm")
    height.setValue(float(shape.get("h", sm.DEFAULT_TEXT_MM)))
    align = QComboBox()
    for a in sm.ALIGNS:
        align.addItem({"left": "Starts here", "center": "Centred here", "right": "Ends here"}[a], a)
    align.setCurrentIndex(sm.ALIGNS.index(shape.get("a", "left")))
    form.addRow("Text:", text)
    form.addRow("", pick)
    form.addRow("Height:", height)
    form.addRow("Alignment:", align)
    fit = None
    if fields is not None:                       # a company frame: the width a value must fit (§164)
        fit = QDoubleSpinBox()
        fit.setRange(0, 2000)
        fit.setSuffix(" mm")
        fit.setSpecialValueText("no limit")
        fit.setValue(float(shape.get("mw", 0.0)))
        fit.setToolTip("A longer value is squeezed sideways (down to 60 %), then cut with …")
        form.addRow("Fits into:", fit)
    note = QLabel("A field in braces is filled on the sheet: {PROJECT} shows the project's name; the revision "
                  "table's rows are {REV1} (the latest), {REV2} … with _DATE, _CHANGE, _BY."
                  if fields is not None else
                  "A field in braces is filled on the sheet: {DESIGNATION} shows K1. Any attribute of the part "
                  "works too, e.g. {current_rating_a}.")
    note.setWordWrap(True)
    note.setStyleSheet("color: grey;")
    form.addRow(note)
    if dlg.exec() != QDialog.DialogCode.Accepted or not text.text().strip():
        return None
    out = {**shape, "t": "text", "s": text.text().strip(), "h": height.value(), "a": align.currentData()}
    out.pop("mw", None)
    if fit is not None and fit.value() > 0:
        out["mw"] = fit.value()
    return out


def edit_shape(parent, shape: dict, frame: bool = False) -> dict | None:
    dlg, form, _b = _form_dialog(parent, "Line")
    width = QDoubleSpinBox()
    width.setRange(0.05, 5)
    width.setSingleStep(0.05)
    width.setSuffix(" mm")
    width.setValue(float(shape.get("w", sm.DEFAULT_WIDTH_MM)))
    form.addRow("Line width:", width)
    colour = QComboBox()
    colours = [("Standard (follows the appearance)", ""), ("Black", "#000000"), ("Red", "#C62828"),
               ("Orange (HV)", "#F07800"), ("Blue", "#1565C0"), ("Green", "#2E7D32"), ("Grey", "#757575")]
    for label, value in colours:
        colour.addItem(label, value)
    current = shape.get("c", "")
    if current and current not in [v for _l, v in colours]:
        colour.addItem(current, current)
    colour.setCurrentIndex(max(colour.findData(current), 0))
    form.addRow("Colour:", colour)
    fill = None
    if shape["t"] in ("rect", "circle") or shape.get("closed"):
        fill = QComboBox()
        for label, value in (("Not filled", ""), ("Filled like a symbol's body", "body"), ("Filled solid", "solid")):
            fill.addItem(label, value)
        fill.setCurrentIndex(max(fill.findData(shape.get("fill", "")), 0))
        form.addRow("Fill:", fill)
    logo = None
    if frame and shape["t"] == "rect":           # a company frame: where the project's logo goes (§164)
        logo = QCheckBox("The project's logo goes into this rectangle")
        logo.setChecked(bool(shape.get("logo")))
        form.addRow("", logo)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None
    out = {k: v for k, v in shape.items() if k not in ("w", "c", "fill", "logo")}
    if logo is not None and logo.isChecked():
        out["logo"] = True
    out["w"] = width.value()
    if colour.currentData():
        out["c"] = colour.currentData()
    if fill is not None and fill.currentData():
        out["fill"] = fill.currentData()
    return out


# ── The window ──────────────────────────────────────────────────────────────

class SymbolEditor(QDialog):
    """Draw or change a symbol. `needs` (drawn_symbols.PartNeeds) fills the checklist for one part."""

    def __init__(self, data: dict, title: str, needs=None, part_name: str = "", parent: QWidget | None = None,
                 view: bool = False, frame: bool = False) -> None:
        super().__init__(parent)
        self._view = view
        self._frame = frame
        self.setWindowTitle(f"{APP_NAME} — {'View' if view else 'Frame' if frame else 'Symbol'} Editor — {title}")
        self.resize(1040, 700)
        self.setModal(True)
        self._needs = needs
        self._part = part_name
        self._result: dict | None = None
        self._history: list[dict] = []
        self._at = -1

        self.scene = EditorScene(self)
        self.view = EditorView(self.scene, self)
        self.scene.changed_by_user.connect(self._snapshot)
        self.scene.edit_requested.connect(self._edit_item)
        self.scene.place_requested.connect(self._place)
        self.scene.selectionChanged.connect(self._update_actions)

        lay = QVBoxLayout(self)
        tools = QHBoxLayout()
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QToolButton] = {}
        for key, label, tip in TOOLS:
            b = QToolButton()
            b.setText(label)
            b.setToolTip(tip)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.set_tool(k))
            self._group.addButton(b)
            self._buttons[key] = b
            tools.addWidget(b)
            b.setVisible(not (view and key in (TEXT, FIELD, PIN, SPOT)) and not (frame and key in (PIN, SPOT)))
            if key in (SELECT, ARC, FIELD):
                tools.addSpacing(10)
        tools.addStretch()
        tools.addWidget(QLabel("Pin grid:"))
        self._grid = QComboBox()
        for g in PIN_GRIDS:
            self._grid.addItem(f"{g:g} mm", g)
        self._grid.setToolTip("Pins and connector spots land on this grid. 2.5 or 5 mm lets the symbol be resized "
                              "in more steps on the sheets.")
        self._grid.currentIndexChanged.connect(lambda _i: self.scene.set_pin_grid(float(self._grid.currentData())))
        tools.addWidget(self._grid)
        if view:                                # the segment point goes anywhere on the drawing grid
            self._grid.setCurrentIndex(PIN_GRIDS.index(0.5))
        lay.addLayout(tools)

        edit = QHBoxLayout()
        self._acts: dict[str, QToolButton] = {}
        for key, label, tip, slot in (
                ("undo", "Undo", "Cmd+Z", self.undo), ("redo", "Redo", "Shift+Cmd+Z", self.redo),
                ("props", "Properties…", "Double-click", self._edit_selected),
                ("turn", "Turn 90°", "R", self.turn_selection), ("mirror", "Mirror", "M", self.mirror_selection),
                ("dup", "Duplicate", "Cmd+D", self.duplicate_selection),
                ("delete", "Delete", "Delete", self.delete_selection), ("fit", "Fit", "Show the whole symbol", self.fit),
                ("dxf", "Import DXF…", "Add a DXF drawing's lines as a starting point", self.import_dxf)):
            b = QToolButton()
            b.setText(label)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            self._acts[key] = b
            edit.addWidget(b)
            if key in ("redo", "props", "delete", "fit"):
                edit.addSpacing(10)
        edit.addStretch()
        self._status = QLabel("")
        self._status.setStyleSheet("color: grey;")
        edit.addWidget(self._status)
        self.scene.status.connect(self._status.setText)
        lay.addLayout(edit)

        body = QHBoxLayout()
        body.addWidget(self.view, 1)
        side = QVBoxLayout()
        side.addWidget(QLabel("<b>The view</b>" if view else "<b>The frame's fields</b>" if frame
                              else f"<b>To place for {part_name}</b>"
                              if needs is not None else "<b>On the symbol</b>"))
        self.checklist = QListWidget()
        self.checklist.setFixedWidth(250)
        self.checklist.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        side.addWidget(self.checklist, 1)
        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        self._summary.setFixedWidth(250)
        side.addWidget(self._summary)
        body.addLayout(side)
        lay.addLayout(body, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        for b in buttons.buttons():                    # Enter ends a polyline; it never saves
            if isinstance(b, QPushButton):
                b.setAutoDefault(False)
                b.setDefault(False)
        lay.addWidget(buttons)

        for seq, slot in ((QKeySequence.StandardKey.Undo, self.undo), (QKeySequence.StandardKey.Redo, self.redo),
                          (QKeySequence("Ctrl+D"), self.duplicate_selection), (QKeySequence("R"), self.turn_selection),
                          (QKeySequence("M"), self.mirror_selection),
                          (QKeySequence(Qt.Key.Key_Delete), self.delete_selection),
                          (QKeySequence(Qt.Key.Key_Backspace), self.delete_selection)):
            QShortcut(seq, self).activated.connect(slot)

        try:
            start = sm.clean(data)
        except sm.SymbolError:
            start = sm.empty()
        if frame:
            left, top, right, bottom = sm.bounds(start)
            self.scene.set_room(min(left, 0.0), min(top, 0.0), max(right, 300.0), max(bottom, 200.0))
            self._grid.setCurrentIndex(PIN_GRIDS.index(0.5))
        self.scene.load(start)
        self._snapshot()
        self.set_tool(SELECT)

    # ── State ───────────────────────────────────────────────────────────────

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.fit()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() == Qt.Key.Key_Escape:           # Esc never closes the editor: it ends the tool
            if not self.scene.cancel():
                self.set_tool(SELECT)
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.scene.finish_polyline()
            return
        super().keyPressEvent(event)

    def reject(self) -> None:  # type: ignore[override]
        if self._at > 0 and QMessageBox.question(
                self, APP_NAME, "Close the editor without saving the changes to the symbol?"
        ) != QMessageBox.StandardButton.Yes:
            return
        super().reject()

    def set_tool(self, tool: str) -> None:
        self.scene.set_tool(tool)
        self._buttons[tool].setChecked(True)
        self.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag if tool == SELECT
                              else QGraphicsView.DragMode.NoDrag)
        self.view.setCursor(Qt.CursorShape.ArrowCursor if tool == SELECT else Qt.CursorShape.CrossCursor)
        self._update_actions()

    def data(self) -> dict:
        return self.scene.data()

    def result_data(self) -> dict:
        return self._result or sm.empty()

    def fit(self) -> None:
        self.view.fit(sd.full_bounds(self.data()) if self.scene.elems() else QRectF())

    def _snapshot(self) -> None:
        self._history = self._history[:self._at + 1][-100:]
        self._history.append(self.data())
        self._at = len(self._history) - 1
        self._refresh()

    def _restore(self, at: int) -> None:
        self._at = at
        self.scene.load(self._history[at])
        self.scene.set_tool(self.scene.tool)
        self._refresh()

    def undo(self) -> None:
        if self.scene.cancel():
            return
        if self._at > 0:
            self._restore(self._at - 1)

    def redo(self) -> None:
        if self._at < len(self._history) - 1:
            self._restore(self._at + 1)

    def _update_actions(self) -> None:
        chosen = self.selected()
        for key in ("turn", "mirror", "dup", "delete"):
            self._acts[key].setEnabled(bool(chosen))
        self._acts["props"].setEnabled(len(chosen) == 1)
        self._acts["undo"].setEnabled(self._at > 0)
        self._acts["redo"].setEnabled(self._at < len(self._history) - 1)

    def selected(self) -> list[ElemItem]:
        try:
            return [it for it in self.scene.selectedItems() if isinstance(it, ElemItem)]
        except RuntimeError:               # the scene is going away
            return []

    # ── The checklist ───────────────────────────────────────────────────────

    def problems(self) -> list[str]:
        if self._needs is None or self._view or self._frame:
            return []
        return sm.check(self.data(), self._needs.pins, self._needs.slots)

    def _refresh(self) -> None:
        data = self.data()
        self.checklist.clear()
        if self._frame:                       # a company frame: the fields it shows; unknown ones in red
            from app.database import company_frames as cf
            used = sorted(sm.fields_in(data), key=lambda k: (cf.known_field(k), k))   # unknown ones first
            for key in used:
                known = cf.known_field(key)
                item = QListWidgetItem(("✓  " if known else "✗  ") + "{" + key + "}"
                                       + ("" if known else "   (not a field Dendrite fills)"))
                item.setForeground(QColor("#15803D") if known else QColor("#B91C1C"))
                self.checklist.addItem(item)
            left, top, right, bottom = sm.bounds({"shapes": data["shapes"]})
            logo = any(s.get("logo") for s in data["shapes"])
            self._summary.setText(f"{right - left:.1f} × {bottom - top:.1f} mm. "
                                  + ("The logo has its place. " if logo else "")
                                  + ("No fields yet — the Field tool places them." if not used else ""))
            self._update_actions()
            return
        if self._view:                        # a view: lines only; a top view's segment point
            lines = len(data["shapes"])
            self.checklist.addItem(f"{lines} line{'s' if lines != 1 else ''}")
            left, top, right, bottom = sm.bounds({"shapes": data["shapes"]})
            self.checklist.addItem(f"{right - left:.1f} × {bottom - top:.1f} mm (real size)")
            if data["pins"]:
                self.checklist.addItem("“segment”: where the harness segment ends")
            self._summary.setText("A view is a picture at real size: move, delete or redraw its lines. "
                                  + ("Drag “segment” to where the segment should end; double-click it "
                                     "for the way it leaves." if data["pins"] else ""))
            self._update_actions()
            return

        def row(done: bool, text: str) -> None:
            item = QListWidgetItem(("✓  " if done else "✗  ") + text)
            item.setForeground(QColor("#15803D") if done else QColor("#B91C1C"))
            self.checklist.addItem(item)

        placed = {p["name"].lower() for p in data["pins"]}
        spots = {s["slot"].lower() for s in data["spots"]}
        if self._needs is not None:
            for number in self._needs.pins:
                cable = self._needs.cable_pins.get(number)
                row(number.lower() in placed, f"Pin {number}" + (f"   (cable {cable} starts here)" if cable else ""))
            for slot in self._needs.slots:
                row(slot.lower() in spots, f"Built-in connector {slot}   ({self._needs.slot_names.get(slot, '')})")
            extra = [p["name"] for p in data["pins"] if p["name"].lower() not in {n.lower() for n in self._needs.pins}]
            for name in extra:
                item = QListWidgetItem(f"•  Pin {name}   (not a pin of {self._part})")
                item.setForeground(QColor("#6B7280"))
                self.checklist.addItem(item)
        else:
            for p in data["pins"]:
                row(True, f"Pin {p['name']}")
            for s in data["spots"]:
                row(True, f"Built-in connector {s['slot']}")
        row("DESIGNATION" in sm.fields_in(data), "A {DESIGNATION} field")
        found = self.problems() if self._needs is not None else \
            ([] if "DESIGNATION" in sm.fields_in(data) else ["no {DESIGNATION} field yet"])
        self._summary.setText("<span style='color:#15803D'>Complete — it can be used.</span>" if not found else
                              "<span style='color:#B91C1C'>Not complete yet. It can be saved, but not used"
                              + (f" by {self._part}" if self._part else "") + " until it is.</span>")
        self._update_actions()

    # ── Placing and editing ─────────────────────────────────────────────────

    def _unplaced_pins(self, keep: str = "") -> list[str]:
        if self._needs is None:
            return []
        placed = {p["name"].lower() for p in self.data()["pins"]} - {keep.lower()}
        return [n for n in self._needs.pins if n.lower() not in placed]

    def _unplaced_slots(self, keep: str = "") -> list[str]:
        if self._needs is None:
            return []
        placed = {s["slot"].lower() for s in self.data()["spots"]} - {keep.lower()}
        return [s for s in self._needs.slots if s.lower() not in placed]

    def _place(self, tool: str, x: float, y: float) -> None:
        elem: dict | None = None
        if tool == PIN:
            elem = edit_pin(self, {"x": x, "y": y, "dir": "up", "show": True}, self._unplaced_pins())
            if elem is not None and elem["name"].lower() in {p["name"].lower() for p in self.data()["pins"]}:
                QMessageBox.warning(self, APP_NAME, f"Pin {elem['name']} is on the symbol already.")
                elem = None
        elif tool == SPOT:
            elem = edit_spot(self, {"x": x, "y": y, "facing": "right"}, self._unplaced_slots())
            if elem is not None and elem["slot"].lower() in {s["slot"].lower() for s in self.data()["spots"]}:
                QMessageBox.warning(self, APP_NAME, f"Connector spot {elem['slot']} is on the symbol already.")
                elem = None
        elif tool == TEXT:
            elem = edit_text(self, {"t": "text", "p": [x, y], "s": "", "h": sm.DEFAULT_TEXT_MM, "a": "left"},
                             fields=self._fields())
        elif tool == FIELD:
            fields = self._fields() or sm.FIELDS
            labels = [f"{label}  {{{key}}}" for key, label in fields.items()]
            label, ok = QInputDialog.getItem(self, APP_NAME, "Field (filled on the sheet):", labels, 0, False)
            if ok:
                key = list(fields)[labels.index(label)]
                elem = {"t": "text", "p": [x, y], "s": "{" + key + "}", "h": sm.DEFAULT_TEXT_MM, "a": "left"}
        if elem is None:
            return
        self.scene.add_elem(elem)
        self.scene.set_tool(self.scene.tool)
        self._snapshot()

    def _fields(self) -> dict[str, str] | None:
        """A company frame's fields (§164); None for a symbol (its own: designation, part number …)."""
        if not self._frame:
            return None
        from app.database import company_frames as cf
        return cf.all_fields()          # with the project's custom fields

    def _edit_selected(self) -> None:
        chosen = self.selected()
        if len(chosen) == 1:
            self._edit_item(chosen[0])

    def _edit_item(self, item: ElemItem) -> None:
        new: dict | None
        if self._view and item.kind == "pin":              # a top view's segment point: only its direction
            ways = {"up": "Up", "down": "Down", "left": "To the left", "right": "To the right"}
            labels = list(ways.values())
            label, ok = QInputDialog.getItem(self, APP_NAME, "The segment leaves the view:", labels,
                                             list(ways).index(item.elem["dir"]), False)
            new = {**item.elem, "dir": list(ways)[labels.index(label)]} if ok else None
        elif item.kind == "pin":
            new = edit_pin(self, item.elem, self._unplaced_pins(item.elem["name"]))
            others = {p["name"].lower() for p in self.data()["pins"]} - {item.elem["name"].lower()}
            if new is not None and new["name"].lower() in others:
                QMessageBox.warning(self, APP_NAME, f"Pin {new['name']} is on the symbol already.")
                return
        elif item.kind == "spot":
            new = edit_spot(self, item.elem, self._unplaced_slots(item.elem["slot"]))
            others = {s["slot"].lower() for s in self.data()["spots"]} - {item.elem["slot"].lower()}
            if new is not None and new["slot"].lower() in others:
                QMessageBox.warning(self, APP_NAME, f"Connector spot {new['slot']} is on the symbol already.")
                return
        elif item.elem["t"] == "text":
            new = edit_text(self, item.elem, fields=self._fields())
        else:
            new = edit_shape(self, item.elem, frame=self._frame)
        if new is None or new == item.elem:
            return
        item.prepareGeometryChange()
        item.elem = new
        item.update()
        self._snapshot()

    def contextMenuEvent(self, event) -> None:  # type: ignore[override]
        if self.scene.tool != SELECT:
            return
        pos = self.view.mapToScene(self.view.mapFromGlobal(event.globalPos()))
        item = next((it for it in self.scene.items(pos) if isinstance(it, ElemItem)), None)
        if item is None:
            return
        if not item.isSelected():
            self.scene.clearSelection()
            item.setSelected(True)
        menu = QMenu(self)
        props = menu.addAction("Properties…")
        turn = menu.addAction("Turn 90°")
        mirror = menu.addAction("Mirror")
        dup = menu.addAction("Duplicate")
        menu.addSeparator()
        delete = menu.addAction("Delete")
        chosen = menu.exec(event.globalPos())
        if chosen is props:
            self._edit_item(item)
        elif chosen is turn:
            self.turn_selection()
        elif chosen is mirror:
            self.mirror_selection()
        elif chosen is dup:
            self.duplicate_selection()
        elif chosen is delete:
            self.delete_selection()

    # ── Selection actions ───────────────────────────────────────────────────

    def _selection_centre(self, items: list[ElemItem]) -> tuple[float, float]:
        """The middle of the selection, on the pin grid — so pins turned about it stay on the grid."""
        part = {"shapes": [it.elem for it in items if it.kind == "shape"],
                "pins": [it.elem for it in items if it.kind == "pin"],
                "spots": [it.elem for it in items if it.kind == "spot"]}
        left, top, right, bottom = sm.bounds(part)
        g = self.scene.pin_grid
        return _snap((left + right) / 2, g), _snap((top + bottom) / 2, g)

    def _apply(self, fn) -> None:
        items = self.selected()
        if not items or self.scene.tool != SELECT:
            return
        for it in items:
            it.prepareGeometryChange()
            it.elem = fn(it.elem)
            it.update()
        self._snapshot()

    def turn_selection(self) -> None:
        items = self.selected()
        if items:
            cx, cy = self._selection_centre(items)
            self._apply(lambda e: sm.turned(e, cx, cy))

    def mirror_selection(self) -> None:
        items = self.selected()
        if items:
            cx, _cy = self._selection_centre(items)
            self._apply(lambda e: sm.mirrored(e, cx))

    def duplicate_selection(self) -> None:
        items = [it for it in self.selected() if it.kind == "shape"]     # a pin or spot is on a symbol once
        if not items or self.scene.tool != SELECT:
            return
        self.scene.clearSelection()
        step = self.scene.pin_grid
        for it in items:
            self.scene.add_elem(sm.moved(it.elem, step, step)).setSelected(True)
        self._snapshot()

    def delete_selection(self) -> None:
        items = self.selected()
        if self._view:                                 # the segment point stays
            items = [it for it in items if it.kind == "shape"]
        if not items or self.scene.tool != SELECT:
            return
        for it in items:
            self.scene.removeItem(it)
        self._snapshot()

    # ── Import DXF (§163 part 2b) ───────────────────────────────────────────

    def import_dxf(self, path: str | None = None) -> None:
        """Add a DXF drawing's shapes, selected (a view takes its lines only)."""
        from PySide6.QtWidgets import QFileDialog

        from app.cad import dxf_import
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Import DXF", "", "DXF drawings (*.dxf *.DXF)")
        if not path:
            return
        try:
            found = dxf_import.read(path)
        except dxf_import.DxfError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        shapes = [s for s in found.shapes if not (self._view and s["t"] == "text")]
        self.set_tool(SELECT)
        self.scene.clearSelection()
        for shape in shapes:
            self.scene.add_elem(shape).setSelected(True)
        self._snapshot()
        self.fit()
        skipped = found.skipped_text()
        QMessageBox.information(
            self, APP_NAME, f"{len(shapes)} shapes imported ({found.size[0]:g} × {found.size[1]:g} mm), selected — "
            "drag them into place." + (f"\n\nLeft out: {skipped}." if skipped else ""))

    # ── Save ────────────────────────────────────────────────────────────────

    def _save(self) -> None:
        try:
            data = sm.clean(self.data())
        except sm.SymbolError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        if self._view and not data["shapes"]:
            QMessageBox.warning(self, APP_NAME, "A view needs at least one line.")
            return
        if self._frame:
            from app.database import company_frames as cf
            odd = cf.unknown_fields(data)
            if odd and QMessageBox.question(
                    self, APP_NAME, "Dendrite does not fill " + ", ".join("{" + f + "}" for f in odd)
                    + " — on the sheets they stay as typed. Save anyway?") != QMessageBox.StandardButton.Yes:
                return
        found = self.problems()
        if found and QMessageBox.question(
                self, APP_NAME, "The symbol is not complete yet:\n\n• " + "\n• ".join(found)
                + f"\n\nSave it anyway? {self._part or 'A part'} keeps its box until the symbol is complete."
        ) != QMessageBox.StandardButton.Yes:
            return
        self._result = data
        self.accept()

    def accept(self) -> None:  # type: ignore[override]
        if self._result is None:            # Enter in the window: not a Save
            return
        super().accept()
