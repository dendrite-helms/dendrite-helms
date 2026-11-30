# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Terminal Group dialog.
Create or edit a terminal group with entries and seals.
"""

from __future__ import annotations

from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLineEdit, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.utils import theme
from app.database.component_queries import (
    create_terminal_group, get_all_components,
    terminal_group_name_exists, update_terminal_group,
)
from app.models.component import (
    CTYPE_TERMINAL,
    TerminalGroup, TerminalGroupEntry, TerminalGroupSeal,
)
from app.utils.constants import APP_NAME


class TerminalGroupDialog(QDialog):
    """Modal dialog for creating or editing a terminal group."""

    def __init__(
        self,
        parent: QWidget | None = None,
        group: TerminalGroup | None = None,
    ) -> None:
        super().__init__(parent)
        self._editing = group is not None
        self._group   = group or TerminalGroup()

        title = "Edit Terminal Group" if self._editing else "New Terminal Group"
        self.setWindowTitle(f"{APP_NAME} — {title}")
        self.setMinimumSize(620, 540)
        self.setModal(True)

        # Load terminal components for the entry combo
        self._terminal_components = get_all_components(CTYPE_TERMINAL)

        self._build_ui()
        if self._editing:
            self._populate()

    @property
    def group(self) -> TerminalGroup:
        return self._group

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # ── Basic info ────────────────────────────────────────────────────────
        form_box = QGroupBox("Group Information")
        form = QFormLayout(form_box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._name_edit    = QLineEdit()
        self._desc_edit    = QLineEdit()
        self._family_edit  = QLineEdit()
        self._family_edit.setPlaceholderText("e.g. MQS, JPT, HSD")
        self._plug_pn_edit = QLineEdit()
        self._plug_pn_edit.setPlaceholderText("Part number for cavity plug")
        form.addRow("Name *:",               self._name_edit)
        form.addRow("Description:",          self._desc_edit)
        form.addRow("Connector family ref:", self._family_edit)
        form.addRow("Cavity plug P/N:",      self._plug_pn_edit)
        layout.addWidget(form_box)

        # ── Entries (terminal ↔ cross-section range) ──────────────────────────
        entry_box = QGroupBox("Terminal Entries  (cross section ranges must not overlap)")
        entry_layout = QVBoxLayout(entry_box)
        self._entry_table = QTableWidget()
        self._entry_table.setColumnCount(3)
        self._entry_table.setHorizontalHeaderLabels(["Terminal", "Min (mm²)", "Max (mm²)"])
        self._entry_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self._entry_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._entry_table.setAlternatingRowColors(True)
        entry_layout.addWidget(self._entry_table)

        entry_btns = QHBoxLayout()
        add_entry = QPushButton(theme.plus("Add Entry"))
        add_entry.clicked.connect(self._add_entry_row)
        rem_entry = QPushButton("− Remove")
        rem_entry.clicked.connect(lambda: self._remove_row(self._entry_table))
        entry_btns.addWidget(add_entry)
        entry_btns.addWidget(rem_entry)
        entry_btns.addStretch()
        entry_layout.addLayout(entry_btns)
        layout.addWidget(entry_box)

        # ── Seals ─────────────────────────────────────────────────────────────
        seal_box = QGroupBox("Seals  (wire outer diameter ranges)")
        seal_layout = QVBoxLayout(seal_box)
        self._seal_table = QTableWidget()
        self._seal_table.setColumnCount(3)
        self._seal_table.setHorizontalHeaderLabels(
            ["Min wire dia (mm)", "Max wire dia (mm)", "Seal Part Number"]
        )
        self._seal_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self._seal_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._seal_table.setAlternatingRowColors(True)
        seal_layout.addWidget(self._seal_table)

        seal_btns = QHBoxLayout()
        add_seal = QPushButton(theme.plus("Add Seal"))
        add_seal.clicked.connect(self._add_seal_row)
        rem_seal = QPushButton("− Remove")
        rem_seal.clicked.connect(lambda: self._remove_row(self._seal_table))
        seal_btns.addWidget(add_seal)
        seal_btns.addWidget(rem_seal)
        seal_btns.addStretch()
        seal_layout.addLayout(seal_btns)
        layout.addWidget(seal_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── Entry rows ────────────────────────────────────────────────────────────

    def _add_entry_row(
        self,
        terminal_id: int = 0,
        min_xs: float = 0.35,
        max_xs: float = 1.5,
    ) -> None:
        row = self._entry_table.rowCount()
        self._entry_table.insertRow(row)

        combo = QComboBox()
        combo.addItem("— select terminal —", 0)
        for tc in self._terminal_components:
            label = f"{tc.name}"
            if tc.part_number:
                label += f"  [{tc.part_number}]"
            combo.addItem(label, tc.id)
        if terminal_id:
            for i in range(combo.count()):
                if combo.itemData(i) == terminal_id:
                    combo.setCurrentIndex(i)
                    break
        self._entry_table.setCellWidget(row, 0, combo)

        min_spin = QDoubleSpinBox()
        min_spin.setRange(0.01, 240); min_spin.setSuffix(" mm²"); min_spin.setValue(min_xs)
        self._entry_table.setCellWidget(row, 1, min_spin)

        max_spin = QDoubleSpinBox()
        max_spin.setRange(0.01, 240); max_spin.setSuffix(" mm²"); max_spin.setValue(max_xs)
        self._entry_table.setCellWidget(row, 2, max_spin)

    def _add_seal_row(
        self,
        min_d: float = 0.0,
        max_d: float = 0.0,
        pn: str = "",
    ) -> None:
        row = self._seal_table.rowCount()
        self._seal_table.insertRow(row)

        min_spin = QDoubleSpinBox()
        min_spin.setRange(0, 50); min_spin.setSuffix(" mm"); min_spin.setValue(min_d)
        self._seal_table.setCellWidget(row, 0, min_spin)

        max_spin = QDoubleSpinBox()
        max_spin.setRange(0, 50); max_spin.setSuffix(" mm"); max_spin.setValue(max_d)
        self._seal_table.setCellWidget(row, 1, max_spin)

        self._seal_table.setItem(row, 2, QTableWidgetItem(pn))

    def _remove_row(self, table: QTableWidget) -> None:
        rows = sorted(
            {idx.row() for idx in table.selectedIndexes()},
            reverse=True,
        )
        for r in rows:
            table.removeRow(r)

    # ── Populate ──────────────────────────────────────────────────────────────

    def _populate(self) -> None:
        g = self._group
        self._name_edit.setText(g.name)
        self._desc_edit.setText(g.description)
        self._family_edit.setText(g.connector_family_ref)
        self._plug_pn_edit.setText(g.cavity_plug_part_num)
        for e in g.entries:
            self._add_entry_row(e.terminal_component_id, e.min_cross_section_mm2, e.max_cross_section_mm2)
        for s in g.seals:
            self._add_seal_row(s.min_wire_diameter_mm, s.max_wire_diameter_mm, s.seal_part_number)

    # ── Save ──────────────────────────────────────────────────────────────────

    def _accept(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Required", "Terminal group name is required.")
            return
        if terminal_group_name_exists(name, exclude_id=self._group.id):
            QMessageBox.warning(self, "Duplicate", f"A group named '{name}' already exists.")
            return

        entries: list[TerminalGroupEntry] = []
        for row in range(self._entry_table.rowCount()):
            combo   = self._entry_table.cellWidget(row, 0)
            min_w   = cast(QDoubleSpinBox, self._entry_table.cellWidget(row, 1))
            max_w   = cast(QDoubleSpinBox, self._entry_table.cellWidget(row, 2))
            tid     = cast(QComboBox, combo).currentData() if combo else 0
            if not tid:
                QMessageBox.warning(self, "Validation",
                    f"Entry row {row+1}: please select a terminal component.")
                return
            entries.append(TerminalGroupEntry(
                terminal_component_id=tid,
                min_cross_section_mm2=min_w.value(),
                max_cross_section_mm2=max_w.value(),
            ))

        seals: list[TerminalGroupSeal] = []
        for row in range(self._seal_table.rowCount()):
            min_w = cast(QDoubleSpinBox, self._seal_table.cellWidget(row, 0))
            max_w = cast(QDoubleSpinBox, self._seal_table.cellWidget(row, 1))
            pn_it = self._seal_table.item(row, 2)
            pn    = pn_it.text().strip() if pn_it else ""
            if not pn:
                QMessageBox.warning(self, "Validation",
                    f"Seal row {row+1}: seal part number cannot be empty.")
                return
            seals.append(TerminalGroupSeal(
                min_wire_diameter_mm=min_w.value(),
                max_wire_diameter_mm=max_w.value(),
                seal_part_number=pn,
            ))

        g = self._group
        g.name                = name
        g.description         = self._desc_edit.text().strip()
        g.connector_family_ref = self._family_edit.text().strip()
        g.cavity_plug_part_num = self._plug_pn_edit.text().strip()
        g.entries             = entries
        g.seals               = seals

        if self._editing:
            update_terminal_group(g)
        else:
            create_terminal_group(g)

        self.accept()
