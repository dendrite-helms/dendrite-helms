# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Assign to Cable dialog (Phase 8a, design log §107).

Selected wires → right-click → Assign to Cable…: choose a new cable of a
library cable type, or an existing cable with free conductors; each wire gets
a conductor (suggested by colour and cross section, else the next free one).
The wires keep their IDs and take the conductor's core as their wire type.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLabel, QMessageBox, QRadioButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.database import cable_queries as cq
from app.database.connection import db
from app.models import cable as cm
from app.utils.constants import APP_NAME


@dataclass
class WireChoice:
    connection_id: int
    label: str          # W001
    net: str
    ends: str           # "X1:1 → X2:1"
    colour: str = ""
    cross_section: float = 0.0


class CableAssignDialog(QDialog):
    def __init__(self, wires: list[WireChoice], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Assign to Cable")
        self.setMinimumWidth(620)
        self._wires = wires
        self.cable_id: int | None = None          # set on OK: the cable used (new or existing)
        self.created = False

        types = db.fetchall("SELECT id, name, sub_type, attributes_json FROM components "
                            "WHERE component_type = ? ORDER BY name", (cm.CTYPE_CABLE,))
        self._types = {r["id"]: r for r in types}
        self._new = QRadioButton("New cable of type:")
        self._type = QComboBox()
        for r in types:
            n = len(cm.conductors(self._attrs(r)))
            self._type.addItem(f"{r['name']}  ({n} conductor{'s' if n != 1 else ''}"
                               + (", HV" if cm.is_hv(r["sub_type"]) else "") + ")", r["id"])
        self._existing = QRadioButton("Add to existing cable:")
        self._cable = QComboBox()
        for c in cq.get_cables():
            free = len(c.free_conductors())
            if free:
                self._cable.addItem(f"{c.label}  {c.type_name}  ({free} free)", c.id)
        self._existing.setEnabled(self._cable.count() > 0)
        self._new.setChecked(True)
        for w in (self._new, self._existing):
            w.toggled.connect(lambda _on: self._fill())
        self._type.currentIndexChanged.connect(lambda _i: self._fill())
        self._cable.currentIndexChanged.connect(lambda _i: self._fill())

        form = QFormLayout()
        form.addRow(self._new, self._type)
        form.addRow(self._existing, self._cable)

        self._table = QTableWidget(len(wires), 4)
        self._table.setHorizontalHeaderLabels(["Wire", "Net", "From → To", "Conductor"])
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._combos: list[QComboBox] = []
        for i, w in enumerate(wires):
            for col, text in enumerate((w.label, w.net, w.ends)):
                self._table.setItem(i, col, QTableWidgetItem(text))
            combo = QComboBox()
            self._table.setCellWidget(i, 3, combo)
            self._combos.append(combo)
        self._note = QLabel("")
        self._note.setStyleSheet("color: grey;")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        self._ok = buttons.button(QDialogButtonBox.StandardButton.Ok)

        layout = QVBoxLayout(self)
        if not types:
            layout.addWidget(QLabel("The library has no cable types yet: Database Editor → New Component → "
                                    "Multi-Core Cable."))
        layout.addLayout(form)
        layout.addWidget(self._table)
        layout.addWidget(self._note)
        layout.addWidget(buttons)
        self._fill()

    @staticmethod
    def _attrs(row) -> dict:
        import json
        try:
            return json.loads(row["attributes_json"] or "{}")
        except (TypeError, ValueError):
            return {}

    # ── Conductors offered ────────────────────────────────────────────────────

    def _conductors(self) -> list[dict]:
        """The conductors the wires can take: all of a new cable's, the free ones of an existing one."""
        if self._existing.isChecked():
            cable = cq.get_cable(self._cable.currentData()) if self._cable.currentData() else None
            return cable.free_conductors() if cable else []
        row = self._types.get(self._type.currentData())
        return cm.conductors(self._attrs(row)) if row is not None else []

    def _fill(self) -> None:
        offered = self._conductors()
        taken: set[int] = set()
        for w, combo in zip(self._wires, self._combos):
            combo.blockSignals(True)
            combo.clear()
            for c in offered:
                combo.addItem(cm.conductor_text(c), c["no"])
            # A conductor of the wire's own colour and size, else the next free one.
            match = next((c for c in offered if c["no"] not in taken and w.colour
                          and c["colour"].upper() == w.colour.upper()
                          and abs(c["cross_section_mm2"] - w.cross_section) < 1e-6), None)
            match = match or next((c for c in offered if c["no"] not in taken), None)
            if match is not None:
                combo.setCurrentIndex(combo.findData(match["no"]))
                taken.add(match["no"])
            combo.blockSignals(False)
        enough = len(offered) >= len(self._wires)
        self._ok.setEnabled(bool(offered) and enough)
        self._note.setText(
            "Each wire keeps its ID and takes the conductor's core as its wire type (terminals follow)."
            if enough else f"Not enough conductors: {len(self._wires)} wires, {len(offered)} conductors.")

    def mapping(self) -> list[tuple[int, int]]:
        return [(w.connection_id, combo.currentData()) for w, combo in zip(self._wires, self._combos)]

    def choose(self, existing: bool, ident: int) -> None:
        """For tests and scripts: pick a cable type (new) or an existing cable."""
        (self._existing if existing else self._new).setChecked(True)
        combo = self._cable if existing else self._type
        combo.setCurrentIndex(combo.findData(ident))
        self._fill()

    def set_conductor(self, row: int, no: int) -> None:
        self._combos[row].setCurrentIndex(self._combos[row].findData(no))

    # ── OK ────────────────────────────────────────────────────────────────────

    def _accept(self) -> None:
        mapping = self.mapping()
        numbers = [no for _cid, no in mapping]
        if len(set(numbers)) != len(numbers):
            QMessageBox.warning(self, "Assign to Cable", "Each wire needs its own conductor.")
            return
        created = False
        if self._existing.isChecked():
            cable_id = self._cable.currentData()
        else:
            cable_id = cq.create_cable(self._type.currentData())
            created = True
        try:
            cq.assign(cable_id, mapping)
        except cq.CableError as exc:
            if created:
                cq.delete_cable(cable_id)
            QMessageBox.warning(self, "Assign to Cable", str(exc))
            return
        self.cable_id, self.created = cable_id, created
        self.accept()
