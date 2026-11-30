# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Rename / Renumber wires or cables (design log §111), and
Renumber Sheets (§120: sheets in the Sheet tree's order, numbers unique in
the project).

Device Tree: right-click a harness → Rename Wires… (all its wires except
cable conductors) / Rename Cables…, or selected wires → Rename n Wires….

Pattern: prefix, start, step, digits, suffix ("W", 1, 1, 3 → W001 …).
Order: as they are now (default), by connector and cavity, or by net;
"Start with" a connector puts its wires first. Rows can be dragged in the
preview to fine-tune. A new ID clashing with another wire of the same harness
is shown red and blocks Rename (IDs are unique per harness).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QRadioButton, QSpinBox, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from app.database.connection import db
from app.utils.constants import APP_NAME

WIRES, CABLES, SHEETS = "wires", "cables", "sheets"
ORDER_CURRENT, ORDER_CONNECTOR, ORDER_NET = "current", "connector", "net"
_CLASH = QColor("#C62828")
_ROLE_KEY = Qt.ItemDataRole.UserRole


@dataclass
class RenameItem:
    key: int                       # a wire's connection id, or a cable id
    old: str                       # its ID now
    text: str                      # "A1:3 → X1:1" / "CABLE-2C-0.5mm²  (W001, W002)"
    harness_id: int | None
    own: bool = False              # has an ID of its own (typed, not automatic)
    conductor: bool = False        # a cable's conductor (wires only)
    ends: list[tuple[str, str]] = field(default_factory=list)   # (designation, cavity)
    net: str = ""
    number: int = 0                # wire number (wires) — for the clash check


# ═══════════════════════════════════════════════════════════════════
# ITEMS AND ORDER (no Qt)
# ═══════════════════════════════════════════════════════════════════

def natural(text: str) -> list:
    """'X10' after 'X2': digits compare as numbers."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", text or "")]


def _ends_of(groups) -> dict[int, list[tuple[str, str]]]:
    from app.database.wires import pin_ends
    desig = {r["id"]: r["designation"] or "?" for r in db.fetchall("SELECT id, designation FROM component_instances")}
    pins = {r["id"]: r["pin_number"] for r in db.fetchall("SELECT id, pin_number FROM pins")}
    return {g[0].id: [(desig.get(i, "?"), str(pins.get(p, "?"))) for i, p in pin_ends(g)] for g in groups}


def wire_items(harness_id: int | None = None, connection_ids: list[int] | None = None) -> list[RenameItem]:
    """The wires of a harness, or the physical wires of these connections."""
    from app.database import cable_queries as cabq
    from app.database.wires import custom_wire_names, ensure_wire_numbers, group_harness, physical_wire_groups, wire_label
    groups = physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    if connection_ids is not None:
        wanted = set(connection_ids)
        chosen = [g for g in groups if wanted & {c.id for c in g}]
    else:
        chosen = [g for g in groups if group_harness(g) == harness_id]
    conductors = cabq.conductor_map()
    names = custom_wire_names()
    ends = _ends_of(chosen)
    nets = {r["id"]: r["name"] for r in db.fetchall("SELECT id, name FROM nets")}
    out = []
    for g in chosen:
        number = numbers.get(g[0].id) or 0
        e = ends.get(g[0].id, [])
        out.append(RenameItem(
            key=g[0].id, old=wire_label(number), number=number,
            text=" → ".join(f"{d}:{c}" for d, c in e) or "(no pin)",
            harness_id=group_harness(g), own=number in names,
            conductor=any(c.id in conductors for c in g), ends=e, net=nets.get(g[0].net_id, "")))
    return out


def cable_items(harness_id: int | None = None, cable_ids: list[int] | None = None) -> list[RenameItem]:
    from app.database import cable_queries as cabq
    from app.database.wires import ensure_wire_numbers, physical_wire_groups, wire_label
    groups = physical_wire_groups()
    numbers = ensure_wire_numbers(groups)
    ends = _ends_of(groups)
    by_part = {c.id: g[0].id for g in groups for c in g}
    out = []
    for cable in cabq.get_cables():
        if cable_ids is not None and cable.id not in cable_ids:
            continue
        if cable_ids is None and cabq.cable_harness(cable) != harness_id:
            continue
        reps = sorted({by_part.get(ids[0], ids[0]) for ids in cable.assigned.values() if ids})
        wires = ", ".join(sorted(wire_label(numbers.get(r)) for r in reps))
        out.append(RenameItem(
            key=cable.id, old=cable.label, text=f"{cable.type_name}  ({wires})",
            harness_id=cabq.cable_harness(cable), own=bool(cable.name),
            ends=[e for r in reps for e in ends.get(r, [])]))
    return out


def sheet_items(sheet_ids: list[int] | None = None) -> list[RenameItem]:
    """All sheets, or these, in the Sheet tree's order (§120)."""
    from app.models.project import project
    wanted = set(sheet_ids) if sheet_ids is not None else None
    return [RenameItem(key=s["id"], old=s.get("number") or "", text=s["name"], harness_id=None)
            for s in project.get_sheets() if wanted is None or s["id"] in wanted]


def order_items(items: list[RenameItem], order: str = ORDER_CURRENT, start_with: str = "") -> list[RenameItem]:
    def connector_key(it: RenameItem):
        if not it.ends:
            return [[2], []]
        return [[0], min((natural(d), natural(c)) for d, c in it.ends)]

    def key(it: RenameItem):
        if order == ORDER_CONNECTOR:
            return connector_key(it)
        if order == ORDER_NET:
            return [natural(it.net), connector_key(it)]
        return natural(it.old)
    ordered = sorted(items, key=key)
    if start_with:
        ordered.sort(key=lambda it: 0 if any(d == start_with for d, _c in it.ends) else 1)   # stable
    return ordered


def pattern_names(count: int, prefix: str, start: int, step: int, digits: int, suffix: str) -> list[str]:
    return [f"{prefix}{start + i * step:0{max(1, digits)}d}{suffix}" for i in range(count)]


def clashes(kind: str, renamed: list[tuple[RenameItem, str]]) -> set[int]:
    """Keys of the renamed items whose new ID another of the same harness would also have."""
    if kind == SHEETS:                   # unique in the project, whatever the case
        from app.database.sheet_numbers import sheet_numbers
        moving = {it.key for it, _n in renamed}
        kept = {n.casefold() for sid, n in sheet_numbers().items() if sid not in moving and n}
        bad: set[int] = set()
        first: dict[str, int] = {}
        for it, name in renamed:
            k = name.casefold()
            if k in kept:
                bad.add(it.key)
            if k in first:
                bad |= {it.key, first[k]}
            first[k] = it.key
        return bad
    if kind == WIRES:
        from app.database.wires import harness_by_number, wire_label
        harness = harness_by_number()
        moving = {it.number for it, _n in renamed}
        taken = {(h, wire_label(n)) for n, h in harness.items() if n not in moving}
    else:
        from app.database import cable_queries as cabq
        moving = {it.key for it, _n in renamed}
        taken = {(cabq.cable_harness(c), c.label) for c in cabq.get_cables() if c.id not in moving}
    out: set[int] = set()
    seen: dict[tuple, int] = {}
    for it, name in renamed:
        k = (it.harness_id, name)
        if k in taken:
            out.add(it.key)
        if k in seen:
            out |= {it.key, seen[k]}
        seen[k] = it.key
    return out


# ═══════════════════════════════════════════════════════════════════
# DIALOG
# ═══════════════════════════════════════════════════════════════════

class RenameIdsDialog(QDialog):
    def __init__(self, kind: str, items: list[RenameItem], title: str, parent: QWidget | None = None,
                 chosen: bool = False) -> None:
        """chosen: the user selected these items — own IDs and conductors are included too."""
        super().__init__(parent)
        self.kind = kind
        self._all = items
        self.renamed: list[tuple[int, str]] = []
        self.setWindowTitle(f"{APP_NAME} — {title}")
        self.setMinimumSize(640, 520)
        self._manual: list[int] | None = None        # keys in the order dragged into the preview

        # ── Pattern ───────────────────────────────────────────────────────────
        self._prefix = QLineEdit({WIRES: "W", CABLES: "C"}.get(kind, ""))
        self._prefix.setMaximumWidth(90)
        self._start = QSpinBox()
        self._start.setRange(0, 999999)
        self._start.setValue(1)
        self._step = QSpinBox()
        self._step.setRange(1, 1000)
        self._digits = QSpinBox()
        self._digits.setRange(1, 6)
        self._digits.setValue(1 if kind == SHEETS else 3)
        self._suffix = QLineEdit("")
        self._suffix.setMaximumWidth(90)
        pattern = QHBoxLayout()
        for label, w in (("Prefix", self._prefix), ("Start", self._start), ("Step", self._step),
                         ("Digits", self._digits), ("Suffix", self._suffix)):
            pattern.addWidget(QLabel(label))
            pattern.addWidget(w)
        pattern.addStretch()
        self._example = QLabel("")
        self._example.setStyleSheet("color: grey;")

        # ── Order ─────────────────────────────────────────────────────────────
        self._order = QButtonGroup(self)
        order_row = QVBoxLayout()
        self._order_buttons: dict[str, QRadioButton] = {}
        options = [(ORDER_CURRENT, "as they are now (by current ID)"),
                   (ORDER_CONNECTOR, "by connector and cavity")]
        if kind == WIRES:
            options.append((ORDER_NET, "by net"))
        for i, (key, text) in enumerate(options):
            b = QRadioButton(text)
            b.setProperty("order", key)
            self._order.addButton(b, i)
            self._order_buttons[key] = b
            order_row.addWidget(b)
        self._order_buttons[ORDER_CURRENT].setChecked(True)
        self._start_with = QComboBox()
        self._start_with.addItem("(none)", "")
        for d in sorted({d for it in items for d, _c in it.ends}, key=natural):
            self._start_with.addItem(d, d)
        start_row = QHBoxLayout()
        start_row.addWidget(QLabel("Start with:"))
        start_row.addWidget(self._start_with)
        start_row.addWidget(QLabel("(its wires first, then the rest)" if kind == WIRES else "(its cables first)"))
        start_row.addStretch()

        self._own = QCheckBox("also those with an ID of their own (e.g. ENG-12)")
        self._own.setChecked(chosen)
        self._conductors = QCheckBox("also multi-core cable conductors")
        self._conductors.setChecked(chosen)
        self._conductors.setVisible(kind == WIRES and any(it.conductor for it in items))

        # ── Preview ───────────────────────────────────────────────────────────
        self._tree = QTreeWidget()
        if kind == SHEETS:
            self._tree.setHeaderLabels(["Sheet", "Number now", "New number"])
        else:
            self._tree.setHeaderLabels(["From → To" if kind == WIRES else "Cable", "Old ID", "New ID"])
        self._tree.setRootIsDecorated(False)
        self._tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._tree.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._tree.model().rowsMoved.connect(lambda *_a: self._on_dragged())
        self._note = QLabel("")
        hint = QLabel("Drag rows to change the order.")
        hint.setStyleSheet("color: grey;")

        self._buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._ok = self._buttons.addButton("Renumber" if kind == SHEETS else "Rename",
                                           QDialogButtonBox.ButtonRole.AcceptRole)
        self._ok.clicked.connect(self._accept)
        self._buttons.rejected.connect(self.reject)

        form = QFormLayout()
        form.addRow("Pattern:", pattern)
        form.addRow("", self._example)
        if kind != SHEETS:                # sheets: the Sheet tree's order (drag to change)
            form.addRow("Order:", order_row)
            form.addRow("", start_row)
        else:
            for b in self._order_buttons.values():
                b.setVisible(False)
            self._start_with.setVisible(False)
            self._own.setVisible(False)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._own)
        layout.addWidget(self._conductors)
        layout.addWidget(self._tree, 1)
        layout.addWidget(hint)
        layout.addWidget(self._note)
        layout.addWidget(self._buttons)

        for w in (self._prefix, self._suffix):
            w.textChanged.connect(lambda _t: self._refresh())
        for w in (self._start, self._step, self._digits):
            w.valueChanged.connect(lambda _v: self._refresh())
        self._order.buttonToggled.connect(lambda _b, on: on and self._reorder())
        self._start_with.currentIndexChanged.connect(lambda _i: self._reorder())
        self._own.toggled.connect(lambda _on: self._reorder())
        self._conductors.toggled.connect(lambda _on: self._reorder())
        self._reorder()
        self._start.setValue(self._free_start())

    def _free_start(self) -> int:
        """
        1, unless that clashes with IDs kept in the same harness(es) (e.g. wires
        renumbered before, or with their own IDs): then the next free number —
        so renaming only the new wires continues the sequence.
        """
        items = self.items()
        if not items or not clashes(self.kind, list(zip(items, self.names(len(items))))):
            return 1
        prefix, suffix = re.escape(self._prefix.text().strip()), re.escape(self._suffix.text().strip())
        pattern = re.compile(rf"^{prefix}(\d+){suffix}$")
        moving = {it.key for it in items}
        harnesses = {it.harness_id for it in items}
        if self.kind == SHEETS:
            from app.database.sheet_numbers import sheet_numbers
            labels = [n for sid, n in sheet_numbers().items() if sid not in moving]
        elif self.kind == WIRES:
            from app.database.wires import harness_by_number, wire_label
            numbers = {it.number for it in self._all if it.key in moving}
            labels = [wire_label(n) for n, h in harness_by_number().items() if h in harnesses and n not in numbers]
        else:
            from app.database import cable_queries as cabq
            labels = [c.label for c in cabq.get_cables() if cabq.cable_harness(c) in harnesses and c.id not in moving]
        used = [int(m.group(1)) for lbl in labels if (m := pattern.match(lbl))]
        return (max(used) + 1) if used else 1

    # ── State ─────────────────────────────────────────────────────────────────

    def items(self) -> list[RenameItem]:
        """The items renamed, in their order (the preview's, if rows were dragged)."""
        chosen = [it for it in self._all if (self._own.isChecked() or not it.own)
                  and (self._conductors.isChecked() or not it.conductor)]
        if self._manual is not None:
            by_key = {it.key: it for it in chosen}
            return [by_key[k] for k in self._manual if k in by_key]
        if self.kind == SHEETS:
            return chosen                        # as given: the Sheet tree's order
        button = self._order.checkedButton()
        order = str(button.property("order")) if button is not None else ORDER_CURRENT
        return order_items(chosen, order, self._start_with.currentData() or "")

    def names(self, count: int) -> list[str]:
        return pattern_names(count, self._prefix.text().strip(), self._start.value(), self._step.value(),
                             self._digits.value(), self._suffix.text().strip())

    def set_order(self, order: str, start_with: str = "") -> None:
        self._order_buttons[order].setChecked(True)
        self._start_with.setCurrentIndex(max(0, self._start_with.findData(start_with)))
        self._reorder()

    def move_row(self, old: int, new: int) -> None:
        """As a drag in the preview (tests)."""
        item = self._tree.takeTopLevelItem(old)
        if item is not None:
            self._tree.insertTopLevelItem(new, item)
        self._on_dragged()

    # ── Preview ───────────────────────────────────────────────────────────────

    def _rows(self) -> list[QTreeWidgetItem]:
        return [row for i in range(self._tree.topLevelItemCount()) if (row := self._tree.topLevelItem(i))]

    def _reorder(self) -> None:
        self._manual = None
        self._fill(self.items())

    def _on_dragged(self) -> None:
        self._manual = [row.data(0, _ROLE_KEY) for row in self._rows()]
        self._refresh()

    def _fill(self, items: list[RenameItem]) -> None:
        self._tree.clear()
        for it in items:
            row = QTreeWidgetItem([it.text, it.old, ""])
            row.setData(0, _ROLE_KEY, it.key)
            row.setFlags((row.flags() | Qt.ItemFlag.ItemIsDragEnabled) & ~Qt.ItemFlag.ItemIsDropEnabled)
            self._tree.addTopLevelItem(row)
        self._refresh()

    def _refresh(self) -> None:
        items = self.items()
        names = self.names(len(items))
        rows = {row.data(0, _ROLE_KEY): row for row in self._rows()}
        bad = clashes(self.kind, list(zip(items, names)))
        for it, name in zip(items, names):
            row = rows.get(it.key)
            if row is None:
                continue
            row.setText(2, name)
            for col in range(3):
                row.setForeground(col, QBrush(_CLASH) if it.key in bad else QBrush())
        for col in range(3):
            self._tree.resizeColumnToContents(col)
        sample = names[:3] if names else self.names(3)
        self._example.setText("→ " + ", ".join(sample) + (" …" if len(names) > 3 else ""))
        what = {WIRES: "wire", CABLES: "cable"}.get(self.kind, "sheet")
        if not items:
            self._note.setText(f"No {what}s to rename (tick the options above to include more).")
        elif bad and self.kind == SHEETS:
            self._note.setText("Shown red: another sheet already has that number. Change the pattern.")
        elif bad:
            self._note.setText(f"Shown red: the new ID is already used by another {what} of the same "
                               "harness. Change the pattern or the order.")
        else:
            left = len(self._all) - len(items)
            verb = "renumbered" if self.kind == SHEETS else "renamed"
            self._note.setText(f"{len(items)} {what}{'s' if len(items) != 1 else ''} {verb}"
                               + (f"; {left} kept (own IDs or cable conductors)." if left else "."))
        self._note.setStyleSheet("color: #C62828;" if bad else "color: grey;")
        self._ok.setEnabled(bool(items) and not bad)

    # ── Rename ────────────────────────────────────────────────────────────────

    def _accept(self) -> None:
        if not self._ok.isEnabled():          # a clash is shown (red): nothing to do
            return
        items = self.items()
        renames = list(zip((it.key for it in items), self.names(len(items))))
        try:
            if self.kind == SHEETS:
                from app.database.sheet_numbers import rename_sheet_numbers
                rename_sheet_numbers(renames)
            elif self.kind == WIRES:
                from app.database.wires import rename_wires
                rename_wires(renames)
            else:
                from app.database import cable_queries as cabq
                cabq.rename_cables(renames)
        except ValueError as exc:
            QMessageBox.warning(self, "Rename", str(exc))
            return
        self.renamed = renames
        self.accept()
