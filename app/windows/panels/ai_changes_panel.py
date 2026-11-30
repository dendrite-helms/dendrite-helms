# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the Claude Code Changes panel (Phase 10b, design log §152).

Every change set Claude Code made, the latest on top: its title, when, and
whether it is kept, undone, or no longer in the undo history; under it what
it added (green), changed, removed (red), and the rule check's new findings
(amber). Undo takes the latest change set back as one step; an older one
only with everything after it ("Undo Back to Here…", which says what else
goes). Undo / redo go through the window's undo history (§147).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from app.database.undo import undo

_ADD, _REMOVE, _FINDING = QColor("#2E7D32"), QColor("#B00020"), QColor("#B36B00")
_ROLE = Qt.ItemDataRole.UserRole


PICTURE_PX = 64


def change_icon(picture) -> QIcon | None:
    """A change's picture (§163): the symbol it made or chose, or the part's top view — as the library has it now."""
    if not picture:
        return None
    kind, name = picture
    from app.database.connection import db
    if not db.is_open:
        return None
    if kind == "symbol":
        from app.canvas.symbol_drawing import symbol_image
        from app.database import drawn_symbols as ds
        sym = ds.by_name(name)
        return QIcon(QPixmap.fromImage(symbol_image(sym.data, PICTURE_PX * 2))) if sym is not None else None
    if kind == "views":
        from app.canvas.view_drawing import view_image
        from app.database import part_views as pv
        row = db.fetchone("SELECT id FROM components WHERE name = ?", (name,))
        found = pv.views(row["id"]) if row is not None else []
        if not found:
            return None
        v = found[0]
        return QIcon(QPixmap.fromImage(view_image(v.lines, v.w, v.h, PICTURE_PX * 2)))
    return None


@dataclass
class ChangeSet:
    number: int
    step_name: str                    # its undo step's name: "Claude Code #3: <title>"
    title: str
    when: float
    changes: list = field(default_factory=list)      # operations.Change
    new_findings: list = field(default_factory=list)  # {"sheet", "severity", "rule", "message"}

    def state(self) -> str:
        if self.step_name in undo.undo_names():
            return "kept"
        if self.step_name in undo.redo_names():
            return "undone"
        return "gone"


class AiChangesPanel(QWidget):
    undo_requested = Signal(int)          # how many steps back
    show_requested = Signal(list)         # names to show on the canvas (double-click a line, §153)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.change_sets: list[ChangeSet] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setWordWrap(True)
        self._tree.setIconSize(QSize(PICTURE_PX, PICTURE_PX))     # views and symbols beside their lines (§163)
        self._tree.itemSelectionChanged.connect(self._update_buttons)
        self._tree.itemDoubleClicked.connect(self._double_clicked)
        lay.addWidget(self._tree)
        row = QHBoxLayout()
        self._undo = QPushButton("Undo")
        self._undo.setToolTip("Take this change set back as one step (it is the latest step)")
        self._undo.clicked.connect(self._undo_selected)
        self._back = QPushButton("Undo Back to Here…")
        self._back.setToolTip("Undo this change set and every step made after it")
        self._back.clicked.connect(self._undo_selected)
        row.addWidget(self._undo)
        row.addWidget(self._back)
        row.addStretch(1)
        lay.addLayout(row)
        self._empty = QLabel("Changes Claude Code makes are listed here: keep them by carrying on, "
                             "or Undo them as one step.")
        self._empty.setWordWrap(True)
        self._empty.setStyleSheet("color: gray;")
        lay.addWidget(self._empty)
        self.reload()

    def add(self, cs: ChangeSet) -> None:
        self.change_sets.append(cs)
        self.reload()
        top = self._tree.topLevelItem(0)
        if top is not None:
            self._tree.setCurrentItem(top)
            top.setExpanded(True)

    def clear(self) -> None:
        """The project closed: its change sets go with its undo history."""
        self.change_sets = []
        self.reload()

    def reload(self) -> None:
        tops = [self._tree.topLevelItem(i) for i in range(self._tree.topLevelItemCount())]
        expanded = {t.data(0, _ROLE) for t in tops if t is not None and t.isExpanded()}
        selected = self._selected()
        self._tree.clear()
        words = {"kept": "kept", "undone": "undone — Edit → Redo brings it back", "gone": "no longer in the history"}
        for cs in reversed(self.change_sets):
            state = cs.state()
            stamp = time.strftime("%H:%M", time.localtime(cs.when))
            top = QTreeWidgetItem([f"#{cs.number}  {cs.title}   {stamp} · {words[state]}"])
            top.setData(0, _ROLE, cs.number)
            if state != "kept":
                top.setForeground(0, QBrush(QColor("gray")))
            font = top.font(0)
            font.setBold(state == "kept")
            top.setFont(0, font)
            for ch in cs.changes:
                child = QTreeWidgetItem([ch.text])
                icon = change_icon(getattr(ch, "picture", None)) if state == "kept" else None
                if icon is not None:
                    child.setIcon(0, icon)
                if ch.show and state == "kept":
                    child.setData(0, _ROLE, list(ch.show))
                    child.setToolTip(0, "Double-click to show it on the canvas")
                if state == "kept" and ch.kind in ("add", "remove"):
                    child.setForeground(0, QBrush(_ADD if ch.kind == "add" else _REMOVE))
                top.addChild(child)
            for f in cs.new_findings:
                child = QTreeWidgetItem([f"New {f['severity']}: {f['rule']} — {f['message']}"])
                child.setForeground(0, QBrush(_FINDING))
                child.setToolTip(0, f"{f['sheet']}: {f['message']}")
                top.addChild(child)
            if not cs.changes:
                top.addChild(QTreeWidgetItem(["(nothing changed)"]))
            self._tree.addTopLevelItem(top)
            top.setExpanded(cs.number in expanded)
            if cs.number == selected:
                self._tree.setCurrentItem(top)
        self._empty.setVisible(not self.change_sets)
        self._update_buttons()

    def _double_clicked(self, item, _column: int) -> None:
        names = item.data(0, _ROLE) if item is not None and item.parent() is not None else None
        if isinstance(names, list) and names:
            self.show_requested.emit(names)

    def _selected(self) -> int | None:
        it = self._tree.currentItem()
        while it is not None and it.parent() is not None:
            it = it.parent()
        return it.data(0, _ROLE) if it is not None else None

    def _selected_set(self) -> ChangeSet | None:
        number = self._selected()
        return next((cs for cs in self.change_sets if cs.number == number), None)

    def steps_back(self, cs: ChangeSet) -> int:
        """How many undo steps go back to before this change set (0: it is not in the history)."""
        names = undo.undo_names()                  # the latest first
        return names.index(cs.step_name) + 1 if cs.step_name in names else 0

    def _update_buttons(self) -> None:
        cs = self._selected_set()
        back = self.steps_back(cs) if cs is not None else 0
        self._undo.setEnabled(back == 1)
        self._back.setEnabled(back > 1)

    def _undo_selected(self) -> None:
        cs = self._selected_set()
        if cs is None:
            return
        back = self.steps_back(cs)
        if back > 1:
            later = undo.undo_names()[:back - 1]
            listed = "\n".join(f"• {n}" for n in later[:8]) + (f"\n• … {len(later) - 8} more" if len(later) > 8 else "")
            if QMessageBox.question(
                    self, "Undo Back to Here",
                    f"Undo goes back in order: undoing #{cs.number} also undoes the {len(later)} "
                    f"step{'s' if len(later) != 1 else ''} made after it:\n\n{listed}\n\n"
                    "Edit → Redo brings them back.") != QMessageBox.StandardButton.Yes:
                return
        if back:
            self.undo_requested.emit(back)
