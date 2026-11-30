# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the Properties panel's net tables (design log §138).

- NetTable: a table whose Net column can be typed into; Enter renames that
  net on every sheet at once (rename_net_asking: a name another net has
  asks "connect?" first, §126). A row with no net (no wire) cannot be named.
- PinsBox: the selected items' pins with their nets ("Pins and Nets").
- WiresPage: selected wires with their nets, Same Net for All…, and their
  properties for all of them at once ("— several —" where they differ;
  Apply changes only what was changed).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDoubleValidator
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

_NET_ID = Qt.ItemDataRole.UserRole
_OLD_NAME = Qt.ItemDataRole.UserRole + 1
KEEP = "keep"                      # "— several —": Apply leaves it as it is


class NetTable(QTableWidget):
    """A table with a Net column that renames the net when a name is typed (Enter)."""

    renamed = Signal(str, str)     # old name, new name

    def __init__(self, headers: list[str], net_col: int, parent: QWidget | None = None,
                 narrow_hides: tuple[int, ...] = ()) -> None:
        super().__init__(0, len(headers), parent)
        self._net_col = net_col
        self._narrow_hides = narrow_hides     # columns left out when the panel is narrow
        self._loading = False
        self.setHorizontalHeaderLabels(headers)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                             | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.horizontalHeader().setSectionResizeMode(net_col, QHeaderView.ResizeMode.Stretch)
        self.itemChanged.connect(self._on_item_changed)

    def set_rows(self, rows: list[tuple[list[str], int | None]]) -> None:
        """rows: (cell texts, the net id of the row — None: no net, not editable)."""
        self._loading = True
        try:
            self.setRowCount(len(rows))
            grey = QColor("#888888")
            for r, (cells, net_id) in enumerate(rows):
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    flags = item.flags() & ~Qt.ItemFlag.ItemIsEditable
                    if c == self._net_col:
                        item.setData(_NET_ID, net_id)
                        item.setData(_OLD_NAME, text)
                        if net_id is not None:
                            flags |= Qt.ItemFlag.ItemIsEditable
                            item.setToolTip("Double-click to rename this net on every sheet")
                        else:
                            item.setText("—")
                            item.setForeground(grey)
                            item.setToolTip("No wire here: a net needs a wire")
                    item.setFlags(flags)
                    self.setItem(r, c, item)
            self.resizeColumnsToContents()
            self.horizontalHeader().setSectionResizeMode(self._net_col, QHeaderView.ResizeMode.Stretch)
        finally:
            self._loading = False

    NARROW_PX = 300

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        narrow = self.width() < self.NARROW_PX
        for col in self._narrow_hides:
            if self.isColumnHidden(col) != narrow:
                self.setColumnHidden(col, narrow)

    def _restore(self, item: QTableWidgetItem) -> None:
        self._loading = True
        item.setText(item.data(_OLD_NAME) or "")
        self._loading = False

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or item.column() != self._net_col:
            return
        net_id, old, new = item.data(_NET_ID), item.data(_OLD_NAME) or "", item.text().strip()
        if net_id is None or not new or new == old:
            self._restore(item)
            return
        # After the editor has closed: the rename may ask "connect?".
        QTimer.singleShot(0, lambda: self._rename(item, net_id, old, new))

    def _rename(self, item: QTableWidgetItem, net_id: int, old: str, new: str) -> None:
        from app.windows.net_naming import rename_net_asking
        if rename_net_asking(self.window(), net_id, new, "Rename Net"):
            self.renamed.emit(old, new)
        else:
            self._restore(item)


class PinsBox(QGroupBox):
    """The selected items' pins and their nets."""

    renamed = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Pins and Nets", parent)
        v = QVBoxLayout(self)
        self.table = NetTable(["Pin", "Name", "Net", "Wires"], 2, narrow_hides=(1,))   # the name: a tooltip then
        self.table.setMinimumHeight(240)
        self.table.renamed.connect(self.renamed)
        v.addWidget(self.table)
        hint = QLabel("Double-click a net to rename it.")
        hint.setStyleSheet("color: grey;")
        v.addWidget(hint)
        self._ids: list[int] = []
        self._sheet: int | None = None

    def show_pins(self, instance_ids: list[int], sheet_id: int | None) -> None:
        from app.database.net_editing import pin_nets
        self._ids, self._sheet = list(instance_ids), sheet_id
        rows = pin_nets(self._ids, sheet_id)
        several = len(self._ids) > 1
        self.table.set_rows([
            ([f"{p.designation}:{p.pin_number}" if several else p.pin_number, p.pin_name, p.net_name,
              f"via {p.through}" if p.through else ", ".join(p.wires)], p.net_id)
            for p in rows])
        for r, p in enumerate(rows):
            if p.pin_name and (item := self.table.item(r, 0)) is not None:
                item.setToolTip(p.pin_name)
        self.setVisible(bool(rows))

    def refresh(self) -> None:
        self.show_pins(self._ids, self._sheet)


class WiresPage(QWidget):
    """Selected wires on a logical sheet: their nets, and their properties for all at once."""

    renamed = Signal(str, str)                 # a net renamed
    joined = Signal(str, int)                  # Same Net for All: the name, how many wires
    wires_changed = Signal(list, str)          # wire_connection ids, a status note
    properties_requested = Signal(int)         # wire_segments id: Wire Properties…

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list = []
        # In a scroll area, with drop-downs that shrink and form rows that wrap,
        # so the page never makes the Properties panel wider than it is.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        v = QVBoxLayout(inner)
        v.setContentsMargins(4, 4, 4, 4)
        self._title = QLabel()
        self._title.setWordWrap(True)
        self._title.setStyleSheet("font-weight: bold; font-size: 13px;")
        v.addWidget(self._title)
        self.table = NetTable(["Wire", "Net", "From", "To"], 1, narrow_hides=(3,))
        self.table.setMinimumHeight(140)
        self.table.renamed.connect(self._after_rename)
        v.addWidget(self.table, 1)
        row = QHBoxLayout()
        self._same = QPushButton("Same Net for All…")
        self._same.setToolTip("Put all these wires on one net (joining their nets), with one question")
        self._same.clicked.connect(self._same_net)
        row.addWidget(self._same)
        self._single = QPushButton("Wire Properties…")
        self._single.clicked.connect(lambda: self._rows and self.properties_requested.emit(self._rows[0].segment_id))
        row.addWidget(self._single)
        row.addStretch()
        v.addLayout(row)

        self._box = QGroupBox()
        form = QFormLayout(self._box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._type = QComboBox()
        self._current = QLineEdit()
        self._current.setValidator(QDoubleValidator(0.0, 2000.0, 2))
        self._current.setToolTip("Design load current in A; empty: not set")
        self._terminals = QComboBox()
        self._terminals.addItem("Keep", KEEP)
        self._terminals.addItem("Automatic", "auto")
        self._terminals.setToolTip("Keep: each wire keeps its terminals. Automatic: chosen again from "
                                   "the pins' Terminal Groups.")
        self._harness = QComboBox()
        self._loom = QComboBox()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for combo in (self._type, self._terminals, self._harness, self._loom):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(6)
        form.addRow("Wire type:", self._type)
        form.addRow("Current (A):", self._current)
        form.addRow("Terminals:", self._terminals)
        form.addRow("Harness:", self._harness)
        form.addRow("Loom:", self._loom)
        self._note = QLabel()
        self._note.setWordWrap(True)
        self._note.setStyleSheet("color: grey;")
        form.addRow("", self._note)
        self._apply = QPushButton()
        self._apply.clicked.connect(self.apply)
        self._current.returnPressed.connect(self.apply)     # Enter applies, like the button (§147)
        form.addRow("", self._apply)
        v.addWidget(self._box)
        self._current_start = ""
        self._start: dict = {}
        self._segment_ids: list[int] = []
        self._in_cable: set[int] = set()

    # ── Fill ──────────────────────────────────────────────────────────────────

    def show_wires(self, segment_ids: list[int]) -> None:
        from app.database.net_editing import wire_nets
        self._segment_ids = list(segment_ids)
        self._rows = wire_nets(self._segment_ids)
        n = len(self._rows)
        self._title.setText(f"{n} wires selected" if n != 1 else "1 wire selected")
        self.table.set_rows([([w.wire or "—", w.net_name, w.from_text, w.to_text], w.net_id)
                             for w in self._rows])
        self._same.setVisible(n > 1)
        self._same.setEnabled(len({w.net_id for w in self._rows if w.net_id is not None}) >= 1 and n > 1)
        self._single.setVisible(n == 1)
        self._box.setTitle(f"Properties for all {n} wires" if n > 1 else "Properties")
        self._apply.setText(f"Apply to {n} Wires" if n > 1 else "Apply")
        self._fill_properties()

    def refresh(self) -> None:
        self.show_wires(self._segment_ids)

    def _connections(self) -> list:
        from app.database import wire_type_queries as wtq
        return [c for w in self._rows if w.connection_id and (c := wtq.get_wire_connection(w.connection_id))]

    @staticmethod
    def _keep_first(combo: QComboBox, differ: bool) -> None:
        if differ:
            combo.insertItem(0, "— several —", KEEP)
            combo.setCurrentIndex(0)

    def _fill_properties(self) -> None:
        from app.database import cable_queries as cabq
        from app.database import wire_type_queries as wtq
        from app.database.component_queries import get_all_components
        from app.database.instance_queries import get_all_harnesses
        from app.database.wires import group_harness, loom_memberships, looms_for_harness, physical_wire_of
        from app.models.cable import SUB_CABLE_CONDUCTOR
        conns = self._connections()
        self._in_cable = {c.id for c in conns if cabq.cable_of(c.id) is not None}

        types = {c.wire_type_id for c in conns}
        self._type.clear()
        self._type.addItem("(not set)", None)
        for comp in get_all_components("wire"):
            if comp.sub_type == SUB_CABLE_CONDUCTOR and comp.id not in types:
                continue
            xs = comp.attributes.get("cross_section_mm2")
            self._type.addItem(f"{comp.name}  —  {xs} mm²" if xs is not None else comp.name, comp.id)
        if len(types) == 1:
            self._type.setCurrentIndex(max(self._type.findData(next(iter(types))), 0))
        self._keep_first(self._type, len(types) > 1)

        currents = {c.expected_current_a or None for c in conns}
        self._current.clear()
        if len(currents) == 1 and (value := next(iter(currents))):
            self._current.setText(f"{value:g}")
        self._current.setPlaceholderText("— several —" if len(currents) > 1 else "not set")
        self._current_start = self._current.text()
        self._terminals.setCurrentIndex(0)

        self._harness.clear()
        self._harness.addItem("Automatic (its connectors' harness)", "auto")
        for h in get_all_harnesses():
            self._harness.addItem(h.name, h.id)
        self._harness.addItem("Not in a harness", None)
        choices = {("auto", None) if c.harness_source != "manual" else ("manual", c.harness_id) for c in conns}
        if len(choices) == 1:
            src, hid = next(iter(choices))
            if src == "manual":
                for i in range(1, self._harness.count()):
                    if self._harness.itemData(i) == hid:
                        self._harness.setCurrentIndex(i)
        self._keep_first(self._harness, len(choices) > 1)

        self._loom.clear()
        groups = [physical_wire_of(c.id) or [c] for c in conns]
        harnesses = {group_harness(g) for g in groups}
        self._loom_harness = next(iter(harnesses)) if len(harnesses) == 1 else None
        if self._loom_harness is None:
            self._loom.addItem("—", KEEP)
            self._loom.setEnabled(False)
            self._loom.setToolTip("Looms belong to one harness: these wires are in none, or in several.")
        else:
            self._loom.setEnabled(True)
            self._loom.setToolTip("")
            self._loom.addItem("Not in a loom (standalone)", None)
            for loom_id, name in looms_for_harness(self._loom_harness):
                self._loom.addItem(name, loom_id)
            members = loom_memberships()
            current = {next((members[p.id] for p in g if p.id in members), None) for g in groups}
            if len(current) == 1:
                self._loom.setCurrentIndex(max(self._loom.findData(next(iter(current))), 0))
            self._keep_first(self._loom, len(current) > 1)

        self._start = {combo: combo.currentIndex() for combo in (self._type, self._harness, self._loom)}
        notes = []
        if self._in_cable:
            notes.append(f"{len(self._in_cable)} of them {'are conductors' if len(self._in_cable) > 1 else 'is a conductor'} "
                         "of a cable: their wire type is the cable's and stays.")
        if any(wtq.harness_conflict_message(c) for c in conns):
            notes.append("Wires ending in different harnesses keep theirs (none).")
        self._note.setText(" ".join(notes))
        self._note.setVisible(bool(notes))

    # ── Same Net for All ──────────────────────────────────────────────────────

    def _same_net(self) -> None:
        from app.database import net_editing as ne
        nets = [w.net_id for w in self._rows if w.net_id is not None]
        if not nets:
            return
        names = list(dict.fromkeys(w.net_name for w in self._rows if w.net_id is not None))
        from app.database.net_queries import is_automatic_net_name
        names.sort(key=is_automatic_net_name)               # given names first
        name, ok = QInputDialog.getItem(self, "Same Net for All",
                                        f"Put the {len(self._rows)} wires on one net:", names, 0, True)
        name = name.strip()
        if not ok or not name:
            return
        changing, elsewhere = ne.nets_to_join(nets, name)
        if not changing and not elsewhere:
            return
        text = f"The wires take the net {name}"
        if changing:
            text += f", joining {', '.join(changing)}"
        if elsewhere:
            text += f" — and {name} already exists ({elsewhere})"
        text += ". Connect them?"
        answer = QMessageBox.question(self, "Same Net for All", text,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            ne.join_nets(nets, name)
        except ValueError as exc:
            QMessageBox.warning(self, "Same Net for All", str(exc))
            return
        self.joined.emit(name, len(self._rows))
        self.refresh()

    def _after_rename(self, old: str, new: str) -> None:
        self.renamed.emit(old, new)
        self.refresh()

    # ── Apply ─────────────────────────────────────────────────────────────────

    def apply(self) -> None:
        from app.database import wire_type_queries as wtq
        from app.database.wires import physical_wire_of, set_wire_loom
        def chosen(combo: QComboBox):
            """The combo's choice, or KEEP when left as it was shown."""
            return KEEP if combo.currentIndex() == self._start.get(combo) else combo.currentData()
        type_choice = chosen(self._type)
        current_text = self._current.text().strip().replace(",", ".")
        keep_current = current_text == self._current_start
        new_current = float(current_text) if current_text else None
        auto_terminals = self._terminals.currentData() == "auto"
        harness_choice = chosen(self._harness)
        loom_choice = chosen(self._loom) if self._loom.isEnabled() else KEEP
        conns = [wtq.ensure_segment_connection(w.segment_id) for w in self._rows]
        changed, blocked, loom_refused = [], [], 0
        from app.database.wires import ensure_wire_numbers, wire_label
        numbers = ensure_wire_numbers()
        for conn in conns:
            wire_type = (conn.wire_type_id if type_choice == KEEP or conn.id in self._in_cable else type_choice)
            current = conn.expected_current_a if keep_current else new_current
            if auto_terminals:
                ends: tuple = (None, None)
            else:
                ends = tuple(getattr(conn, f"{e}_terminal_id") if getattr(conn, f"{e}_terminal_source") == "manual"
                             else None for e in ("from", "to"))
            if (wire_type, current) != (conn.wire_type_id, conn.expected_current_a) or auto_terminals:
                _preview, _v, stop = wtq.preview_wire_properties(conn, wire_type, current, *ends)
                if stop:
                    blocked.append(wire_label(numbers.get(conn.id)) or "a wire")
                    continue
                wtq.apply_wire_properties(conn.id, wire_type, current, *ends, note="Properties panel")
                changed.append(conn.id)
            if harness_choice != KEEP and not wtq.harness_conflict_message(conn):
                wtq.set_wire_harness(conn.id, harness_choice)
                changed.append(conn.id)
            if loom_choice != KEEP:
                parts = [c.id for c in physical_wire_of(conn.id)] or [conn.id]
                try:
                    set_wire_loom(parts, loom_choice)
                    changed.append(conn.id)
                except ValueError:
                    loom_refused += 1
        n = len(set(changed))
        note = f"{n} wire{'s' if n != 1 else ''} changed." if n else "Nothing changed."
        if blocked:
            note += (f" Not changed (Strict wire-type enforcement): {', '.join(blocked)} — "
                     "open Wire Properties to see why.")
        if loom_refused:
            note += f" {loom_refused} not put in the loom: a loom belongs to one harness."
        self.wires_changed.emit(sorted(set(changed)), note)
        self.refresh()
