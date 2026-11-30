# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — markups on a sheet: the tools, moving, editing, the menu (design log §182).

One MarkupLayer per SheetScene, the same on logical and harness sheets:

    load()                  the sheet's markups as items (with every sheet build)
    press / drag / release  the Markup tool (SceneMode.MARKUP, `kind` = line, arrow, rect, ellipse
                            or text): a shape is dragged out from its first corner (Shift: 45°
                            steps / a true square or circle); a text is typed where clicked
    store_moved()           after a drag: the markups that moved are stored (one step with the rest)
    delete_selected(), turn_selected(), set_colour(), menu(), edit_text()

Every change is one named undo step ("Draw Arrow", "Move Markup", …); the window
rebuilds the sheet after undo / redo, which reloads them.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QGraphicsItem, QGraphicsTextItem, QMenu

from app.canvas.items.markup_item import MarkupItem, text_font, text_scale
from app.database import markup_queries as mq
from app.database.markup_queries import Markup
from app.database.undo import undo

if TYPE_CHECKING:
    from app.canvas.sheet_scene import SheetScene

_MIN_MM = 1.0           # a shape smaller than this when released is not kept
COLOUR_WORDS = {name: name.capitalize() for name in mq.COLOURS}
colour_listeners: list[Callable[[str], None]] = []     # the tool strip's colour button follows


def current_colour() -> str:
    """The colour new markups get (the tool strip's colour button), kept per user."""
    from app.utils.settings import app_settings
    value = str(app_settings("Markups").value("colour", mq.DEFAULT_COLOUR) or mq.DEFAULT_COLOUR)
    return value if value in mq.COLOURS else mq.DEFAULT_COLOUR


def save_colour(colour: str) -> None:
    from app.utils.settings import app_settings
    app_settings("Markups").setValue("colour", colour)
    for listener in list(colour_listeners):
        listener(colour)


def swatch(colour: str, size: int = 16) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(QColor(mq.COLOURS.get(colour, "#000000")))
    return QIcon(pm)


class _TextEditor(QGraphicsTextItem):
    """Typing a text markup in place: Enter a new line; a click elsewhere or Esc finishes."""

    def __init__(self, layer: MarkupLayer, text: str, text_mm: float, bold: bool, colour: str) -> None:
        super().__init__()
        self._layer = layer
        self.setFont(text_font(bold))
        self.setDefaultTextColor(QColor(mq.COLOURS[colour]))
        self.setPlainText(text)
        self.document().setDocumentMargin(0)
        self.setScale(text_scale(text_mm))
        self.setZValue(10_000)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)

    def focusOutEvent(self, event) -> None:  # type: ignore[override]
        super().focusOutEvent(event)
        if self._layer.editor is self:
            self._layer.finish_text()


class MarkupLayer:
    def __init__(self, scene: SheetScene) -> None:
        self.scene = scene
        self.items: dict[int, MarkupItem] = {}
        self.kind = "line"                       # the Markup tool's shape
        self.shown = True
        self._preview: MarkupItem | None = None
        self.editor: _TextEditor | None = None
        self._editing: MarkupItem | None = None  # the text being changed (None: a new one)
        self._editor_at = QPointF()

    # ── Loading and showing ───────────────────────────────────────────────────

    def load(self) -> None:
        for item in self.items.values():
            self.scene.removeItem(item)
        self.items.clear()
        sheet_id = self.scene.sheet_id
        if not sheet_id:
            return
        self.shown = mq.shown(sheet_id)
        for m in mq.get_markups(sheet_id):
            self._add_item(m)

    def _add_item(self, m: Markup) -> MarkupItem:
        item = MarkupItem(m)
        item.reshaped = self._on_reshaped
        item.setVisible(self.shown)
        self.scene.addItem(item)
        self.items[m.id] = item
        return item

    def set_shown(self, on: bool) -> None:
        """View → Markups for this sheet: hidden ones are neither shown nor printed."""
        if self.scene.sheet_id:
            with undo.step("Show Markups" if on else "Hide Markups"):
                mq.set_shown(self.scene.sheet_id, on)
        self.shown = on
        for item in self.items.values():
            item.setVisible(on)
            if not on:
                item.setSelected(False)

    def selected(self) -> list[MarkupItem]:
        return [it for it in self.scene.selectedItems() if isinstance(it, MarkupItem)]

    # ── The Markup tool ───────────────────────────────────────────────────────

    @property
    def drawing(self) -> bool:
        return self._preview is not None

    @property
    def editing(self) -> bool:
        return self.editor is not None

    def _snap(self, p: QPointF) -> QPointF:
        g = self.scene.snap_grid_mm or 0
        return QPointF(round(p.x() / g) * g, round(p.y() / g) * g) if g > 0 else QPointF(p)

    def _style(self) -> dict:
        return {"colour": current_colour()}

    def press(self, pos: QPointF) -> None:
        if not self.shown:
            self.set_shown(True)
            self.scene.status_message.emit("Markups are shown again on this sheet (View → Markups).")
        p = self._snap(pos)
        if self.kind == "text":
            self.start_text(p)
            return
        self._preview = MarkupItem(Markup(id=0, sheet_id=self.scene.sheet_id, kind=self.kind, x1=p.x(), y1=p.y(),
                                          x2=p.x(), y2=p.y(), **self._style()))
        self._preview.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.scene.addItem(self._preview)

    def drag(self, pos: QPointF, keep: bool) -> None:
        if self._preview is None:
            return
        grip = 1 if self.kind in ("line", "arrow") else 4      # the line's end, the box's far corner
        self._preview.reshape(grip, pos, keep)

    def release(self, pos: QPointF, keep: bool) -> None:
        if self._preview is None:
            return
        self.drag(pos, keep)
        preview, self._preview = self._preview, None
        x1, y1, x2, y2 = preview.geometry()
        self.scene.removeItem(preview)
        if max(abs(x2 - x1), abs(y2 - y1)) < _MIN_MM:
            self.scene.status_message.emit("Drag to draw it: press where it starts, release where it ends.")
            return
        with undo.step(f"Draw {mq.KIND_WORDS[self.kind]}"):
            m = mq.add(self.scene.sheet_id, self.kind, x1, y1, x2, y2, **self._style())
        self._add_item(m)

    def cancel(self) -> None:
        """The tool is left (Esc, another tool): a shape half drawn is dropped, a text being typed kept."""
        if self._preview is not None:
            self.scene.removeItem(self._preview)
            self._preview = None
        if self.editor is not None:
            self.finish_text()

    # ── Text ──────────────────────────────────────────────────────────────────

    def start_text(self, p: QPointF, item: MarkupItem | None = None) -> None:
        if self.editor is not None:
            self.finish_text()
        m = item.markup if item is not None else None
        self.editor = _TextEditor(self, m.text if m else "", m.text_mm if m else 3.5, m.bold if m else False,
                                  m.colour if m else current_colour())
        self._editing = item
        self._editor_at = QPointF(p)
        self.editor.setPos(p)
        if item is not None:
            self.editor.setRotation(item.rotation())
            item.setVisible(False)
        self.scene.addItem(self.editor)
        self.editor.setFocus(Qt.FocusReason.MouseFocusReason)
        cursor = self.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.editor.setTextCursor(cursor)
        self.scene.status_message.emit("Type the text — Enter starts a new line; click elsewhere or Esc to finish.")

    def finish_text(self) -> None:
        editor, item = self.editor, self._editing
        if editor is None:
            return
        self.editor, self._editing = None, None
        text = editor.toPlainText().rstrip()
        self.scene.removeItem(editor)
        if item is not None:
            item.setVisible(self.shown)
            if text == item.markup.text:
                return
            if not text.strip():                       # emptied: the text goes
                self._delete([item])
                return
            with undo.step("Edit Text"):
                mq.update(item.markup_id, text=text)
            self._refresh(item)
            return
        if not text.strip():
            return
        p = self._editor_at
        with undo.step("Draw Text"):
            m = mq.add(self.scene.sheet_id, "text", p.x(), p.y(), p.x(), p.y(), text=text, **self._style())
        self._add_item(m)

    def edit_text(self, item: MarkupItem) -> None:
        self.start_text(item.pos(), item)

    # ── Changing what is there ────────────────────────────────────────────────

    def _refresh(self, item: MarkupItem) -> None:
        fresh = mq.get_markup(item.markup_id)
        if fresh is not None:
            item.set_markup(fresh)

    def store_moved(self) -> int:
        """Markups dragged (alone or with items): store where they are now. One step with the drag."""
        moved = [it for it in self.items.values() if it.moved()]
        if not moved:
            return 0
        with undo.step("Move Markup"):
            for it in moved:
                x1, y1, x2, y2 = it.geometry()
                mq.update(it.markup_id, x1=x1, y1=y1, x2=x2, y2=y2)
                it.markup.x1, it.markup.y1, it.markup.x2, it.markup.y2 = x1, y1, x2, y2
        return len(moved)

    def nudge(self, dx: float, dy: float) -> bool:
        chosen = self.selected()
        for it in chosen:
            it.setPos(it.pos() + QPointF(dx, dy))
        return bool(chosen) and self.store_moved() > 0

    def _on_reshaped(self, item: MarkupItem) -> None:
        x1, y1, x2, y2 = item.geometry()
        with undo.step("Resize Markup"):
            mq.update(item.markup_id, x1=x1, y1=y1, x2=x2, y2=y2)
        self._refresh(item)

    def _delete(self, chosen: list[MarkupItem]) -> None:
        with undo.step("Delete Markup"):
            mq.delete([it.markup_id for it in chosen])
        for it in chosen:
            self.items.pop(it.markup_id, None)
            self.scene.removeItem(it)

    def delete_selected(self) -> int:
        chosen = self.selected()
        if chosen:
            self._delete(chosen)
        return len(chosen)

    def turn_selected(self) -> int:
        """R: selected texts turn 90° clockwise."""
        texts = [it for it in self.selected() if it.is_text]
        if not texts:
            return 0
        with undo.step("Turn Text"):
            for it in texts:
                mq.update(it.markup_id, angle=(it.markup.angle + 90) % 360)
        for it in texts:
            self._refresh(it)
        return len(texts)

    def restyle(self, chosen: list[MarkupItem], name: str, **fields) -> None:
        """Colour, line, dash, fill, text size or bold for these markups (fields not for a kind are skipped)."""
        targets = []
        for it in chosen:
            own = dict(fields)
            if it.is_text:
                own = {k: v for k, v in own.items() if k in ("colour", "text_mm", "bold")}
            else:
                own = {k: v for k, v in own.items() if k in ("colour", "line", "dashed", "fill")}
                if it.markup.kind in ("line", "arrow"):
                    own.pop("fill", None)
            if own:
                targets.append((it, own))
        if not targets:
            return
        with undo.step(name):
            for it, own in targets:
                mq.update(it.markup_id, **own)
        for it, _own in targets:
            self._refresh(it)

    def set_colour(self, colour: str) -> None:
        """The colour button: the colour for new markups — and the selected ones take it."""
        save_colour(colour)
        chosen = self.selected()
        if chosen:
            self.restyle(chosen, "Recolour Markup", colour=colour)

    def stack(self, chosen: list[MarkupItem], front: bool) -> None:
        with undo.step("Bring Markup to Front" if front else "Send Markup to Back"):
            (mq.to_front if front else mq.to_back)([it.markup_id for it in chosen])
        for it in self.items.values():
            self._refresh(it)

    # ── Right-click ───────────────────────────────────────────────────────────

    def menu(self, item: MarkupItem, screen_pos) -> None:
        if not item.isSelected():
            self.scene.clearSelection()
            item.setSelected(True)
        chosen = self.selected() or [item]
        menu = QMenu()
        acts: dict = {}
        colour = menu.addMenu("Colour")
        for name, word in COLOUR_WORDS.items():
            act = colour.addAction(swatch(name), word)
            act.setCheckable(True)
            act.setChecked(all(it.markup.colour == name for it in chosen))
            acts[act] = ("Recolour Markup", {"colour": name})
        shapes = [it for it in chosen if not it.is_text]
        texts = [it for it in chosen if it.is_text]
        if shapes:
            line = menu.addMenu("Line")
            for name in mq.WIDTHS:
                act = line.addAction(name.capitalize())
                act.setCheckable(True)
                act.setChecked(all(it.markup.line == name for it in shapes))
                acts[act] = ("Change Markup Line", {"line": name})
            line.addSeparator()
            dashed = line.addAction("Dashed")
            dashed.setCheckable(True)
            on = all(it.markup.dashed for it in shapes)
            dashed.setChecked(on)
            acts[dashed] = ("Change Markup Line", {"dashed": not on})
        boxes = [it for it in shapes if it.markup.kind in ("rect", "ellipse")]
        if boxes:
            fill = menu.addMenu("Fill")
            filled = all(it.markup.fill for it in boxes)
            for word, value in (("None", False), ("Light Fill", True)):
                act = fill.addAction(word)
                act.setCheckable(True)
                act.setChecked(filled == value)
                acts[act] = ("Change Markup Fill", {"fill": value})
        if texts:
            size = menu.addMenu("Text Size")
            for mm in mq.TEXT_SIZES:
                act = size.addAction(f"{mm:g} mm")
                act.setCheckable(True)
                act.setChecked(all(abs(it.markup.text_mm - mm) < 1e-6 for it in texts))
                acts[act] = ("Change Text Size", {"text_mm": mm})
            size.addSeparator()
            bold = size.addAction("Bold")
            bold.setCheckable(True)
            on = all(it.markup.bold for it in texts)
            bold.setChecked(on)
            acts[bold] = ("Change Text Size", {"bold": not on})
        edit = turn = None
        if len(chosen) == 1 and texts:
            edit = menu.addAction("Edit Text")
            turn = menu.addAction("Turn 90°\tR")
        menu.addSeparator()
        front = menu.addAction("Bring to Front")
        back = menu.addAction("Send to Back")
        menu.addSeparator()
        delete = menu.addAction("Delete")
        picked = menu.exec(screen_pos)
        if picked is None:
            return
        if picked in acts:
            name, fields = acts[picked]
            if "colour" in fields:
                save_colour(fields["colour"])
            self.restyle(chosen, name, **fields)
        elif picked is edit:
            self.edit_text(texts[0])
        elif picked is turn:
            self.turn_selected()
        elif picked is front:
            self.stack(chosen, True)
        elif picked is back:
            self.stack(chosen, False)
        elif picked is delete:
            self._delete(chosen)
