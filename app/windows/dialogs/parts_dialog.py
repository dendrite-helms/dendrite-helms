# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Parts dialog (Phase 8c-3, design log §141): what a library
device, cable assembly or device assembly is made of (models/device_parts).

- Device: built-in connectors (slot → connector) and attached cables (slot,
  library cable, fixed length, end connector with its slot or flying leads),
  with each conductor's device pin and end pin.
- Cable assembly: its cable, fixed length, End A / End B (a connector or
  flying leads) and each conductor's End A and End B pins.
- Device assembly: its device and the connectors fitted to its open-end
  cables — one or several per cable (§145) — each with its slot and the
  cavity of each conductor going into it.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.database import component_queries as cq
from app.models import cable as cm
from app.models import device_parts as dp
from app.models.component import Component
from app.utils.constants import APP_NAME

LEADS = "Flying leads"


def _combo(items: Sequence[tuple[str, Any]], current=None, width: int = 0) -> QComboBox:
    combo = QComboBox()
    for text, data in items:
        combo.addItem(text, data)
    idx = combo.findData(current) if current is not None else -1
    combo.setCurrentIndex(idx if idx >= 0 else 0)
    if width:
        combo.setMinimumWidth(width)
    return combo


def _connectors() -> list[tuple[str, int]]:
    return [(c.name, c.id) for c in cq.get_all_components("connector")]


def _cables() -> list[tuple[str, int]]:
    return [(c.name, c.id) for c in cq.get_all_components() if c.component_type == cm.CTYPE_CABLE]


def _pins(component_id: int | None) -> list[str]:
    return [p.pin_number for p in cq.get_pins(component_id)] if component_id else []


def _conductors(cable_id: int | None) -> list[dict]:
    comp = cq.get_component(cable_id) if cable_id else None
    return cm.conductors(comp.attributes) if comp is not None else []


def _table(headers: list[str], stretch: int = 1) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    return t


def _cell(table: QTableWidget, row: int, col: int) -> str:
    """A cell's text, stripped ('' when the cell is empty)."""
    item = table.item(row, col)
    return item.text().strip() if item is not None else ""


def _cell_data(table: QTableWidget, row: int, col: int):
    item = table.item(row, col)
    return item.data(Qt.ItemDataRole.UserRole) if item is not None else None


def _text_item(text: str, editable: bool = True) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if not editable:
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


class _LeadsTable(QTableWidget):
    """A cable's conductors: Conductor | first pin | second pin (drop-downs; '' = none / loose)."""

    def __init__(self, first: str, second: str) -> None:
        super().__init__(0, 3)
        self.setHorizontalHeaderLabels(["Conductor", first, second])
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

    def fill(self, conductors: list[dict], leads: list[dp.Lead], first_pins: list[str],
             second_pins: list[str] | None) -> None:
        """second_pins None: the second end is loose (flying leads), not chosen."""
        by_no = {ld.no: ld for ld in leads}
        self.setRowCount(len(conductors))
        for r, c in enumerate(conductors):
            first = _text_item(cm.conductor_text(c), editable=False)
            first.setData(Qt.ItemDataRole.UserRole, c["no"])
            self.setItem(r, 0, first)
            lead = by_no.get(c["no"], dp.Lead(c["no"]))
            self.setCellWidget(r, 1, _combo([("—", "")] + [(p, p) for p in first_pins], lead.start_pin))
            if second_pins is None:
                self.removeCellWidget(r, 2)
                self.setItem(r, 2, _text_item("loose end", editable=False))
            else:
                self.setCellWidget(r, 2, _combo([("—", "")] + [(p, p) for p in second_pins], lead.end_pin))

    def leads(self) -> list[dp.Lead]:
        out = []
        for r in range(self.rowCount()):
            no = _cell_data(self, r, 0)
            if no is None:
                continue
            first = cast(QComboBox, self.cellWidget(r, 1)).currentData() or ""
            w = self.cellWidget(r, 2)
            second = (cast(QComboBox, w).currentData() or "") if isinstance(w, QComboBox) else ""
            if first or second:
                out.append(dp.Lead(int(no), str(first), str(second)))
        return out


class PartsDialog(QDialog):
    """Edit what a device / cable assembly / device assembly is made of."""

    def __init__(self, component: Component, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._comp = component
        self.setWindowTitle(f"{APP_NAME} — Parts: {component.name}")
        self.setMinimumSize(720, 560)
        layout = QVBoxLayout(self)
        kind = component.component_type
        if kind == "device":
            self._build_device(layout)
        elif kind == "cable_assembly":
            self._build_cable_assembly(layout)
        elif kind == dp.CTYPE_DEVICE_ASSEMBLY:
            self._build_device_assembly(layout)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── Device ───────────────────────────────────────────────────────────────

    def _build_device(self, layout: QVBoxLayout) -> None:
        parts = dp.device_parts(self._comp.attributes)
        self._device_pins = _pins(self._comp.id)
        info = QLabel("Built-in connectors are drawn as their own symbols tied to the device (A1-X1). An attached "
                      "cable runs from the device's pins to an end connector (its slot: A1-X2) or ends in "
                      "flying leads. Configuration (Appendix B) follows from what it has.")
        info.setWordWrap(True)
        info.setStyleSheet("color: grey;")
        layout.addWidget(info)

        box = QGroupBox("Built-in connectors")
        v = QVBoxLayout(box)
        self._builtin = _table(["Slot", "Connector"])
        for b in parts.builtin:
            self._add_builtin(b)
        v.addWidget(self._builtin)
        v.addLayout(self._add_remove(self._add_builtin, self._builtin))
        layout.addWidget(box)

        box = QGroupBox("Attached cables")
        v = QVBoxLayout(box)
        self._cables_t = _table(["Slot", "Cable", "Length (mm)", "End", "End slot"], stretch=1)
        self._cable_leads: list[list[dp.Lead]] = []
        for c in parts.cables:
            self._add_cable(c)
        self._cables_t.itemSelectionChanged.connect(self._cable_selected)
        v.addWidget(self._cables_t)
        v.addLayout(self._add_remove(self._add_cable, self._cables_t, self._cable_leads))
        self._leads_title = QLabel("Conductors — select a cable above")
        v.addWidget(self._leads_title)
        self._leads = _LeadsTable("Device pin", "End pin")
        v.addWidget(self._leads)
        layout.addWidget(box, 1)
        self._lead_row: int | None = None
        if self._cables_t.rowCount():
            self._cables_t.selectRow(0)
        if not self._device_pins:
            warn = QLabel("This device has no pins yet: attached cables start at its pins (Pin Table).")
            warn.setStyleSheet("color: #AA6600;")
            layout.addWidget(warn)

    def _add_remove(self, add, table: QTableWidget, extra: list | None = None) -> QHBoxLayout:
        row = QHBoxLayout()
        a = QPushButton("Add")
        a.clicked.connect(lambda: add(None))
        r = QPushButton("Remove")

        def remove() -> None:
            sel = table.currentRow()
            if sel < 0:
                return
            if table is getattr(self, "_cables_t", None):
                self._flush_leads()
                self._lead_row = None
            table.removeRow(sel)
            if extra is not None and sel < len(extra):
                extra.pop(sel)
            if table is getattr(self, "_cables_t", None):
                self._cable_selected()
        r.clicked.connect(remove)
        row.addWidget(a)
        row.addWidget(r)
        row.addStretch()
        return row

    def _next_slot(self, prefix: str) -> str:
        used = self._slots()
        n = 1
        while f"{prefix}{n}" in used:
            n += 1
        return f"{prefix}{n}"

    def _slots(self) -> list[str]:
        out = self._taken_by_assemblies()
        if hasattr(self, "_builtin"):
            out += [_cell(self._builtin, r, 0) for r in range(self._builtin.rowCount())
                    if self._builtin.item(r, 0)]
        if hasattr(self, "_cables_t"):
            for r in range(self._cables_t.rowCount()):
                for col in (0, 4):
                    item = self._cables_t.item(r, col)
                    if item is not None and item.text().strip():
                        out.append(item.text().strip())
        return out

    def _taken_by_assemblies(self) -> list[str]:
        """Slots the device assemblies of this device give their fitted connectors (not to be reused)."""
        if self._comp.component_type != "device":
            return []
        return [f.slot for c in cq.get_all_components(dp.CTYPE_DEVICE_ASSEMBLY)
                for f in dp.device_assembly(c.attributes).fitted
                if dp.device_assembly(c.attributes).device_id == self._comp.id and f.slot]

    def _add_builtin(self, b: dp.BuiltinConnector | None) -> None:
        b = b or dp.BuiltinConnector(self._next_slot("X"), None)
        r = self._builtin.rowCount()
        self._builtin.insertRow(r)
        self._builtin.setItem(r, 0, _text_item(b.slot))
        self._builtin.setCellWidget(r, 1, _combo([("— choose —", None)] + _connectors(), b.connector_id))

    def _add_cable(self, c: dp.AttachedCable | None) -> None:
        if c is None:
            c = dp.AttachedCable(self._next_slot("W"), None, 500.0, None, "")
        r = self._cables_t.rowCount()
        self._cables_t.insertRow(r)
        self._cable_leads.append(list(c.leads))
        self._cables_t.setItem(r, 0, _text_item(c.slot))
        cable = _combo([("— choose —", None)] + _cables(), c.cable_id)
        self._cables_t.setCellWidget(r, 1, cable)
        length = QDoubleSpinBox()
        length.setRange(0, 100000)
        length.setDecimals(0)
        length.setValue(c.length_mm)
        self._cables_t.setCellWidget(r, 2, length)
        end = _combo([(LEADS, None)] + _connectors(), c.end_connector_id)
        self._cables_t.setCellWidget(r, 3, end)
        self._cables_t.setItem(r, 4, _text_item(c.end_slot or (self._next_slot("X") if c.end_connector_id else "")))
        for combo in (cable, end):
            combo.currentIndexChanged.connect(lambda _i, w=combo: self._cable_changed(self._row_of(w)))
        self._cables_t.selectRow(r)

    def _row_of(self, widget: QWidget) -> int:
        """The attached-cable row a drop-down is in now (rows shift when one is removed)."""
        for r in range(self._cables_t.rowCount()):
            if widget in (self._cables_t.cellWidget(r, 1), self._cables_t.cellWidget(r, 3)):
                return r
        return -1

    def _cable_changed(self, row: int) -> None:
        if row < 0:
            return
        end = cast(QComboBox, self._cables_t.cellWidget(row, 3)).currentData()
        slot_item = self._cables_t.item(row, 4)
        if end and slot_item is not None and not slot_item.text().strip():
            slot_item.setText(self._next_slot("X"))
        if row == self._lead_row:
            self._flush_leads()
            self._show_leads(row)

    def _flush_leads(self) -> None:
        if self._lead_row is not None and self._lead_row < len(self._cable_leads):
            self._cable_leads[self._lead_row] = self._leads.leads()

    def _cable_selected(self) -> None:
        self._flush_leads()
        row = self._cables_t.currentRow()
        self._lead_row = None
        if row < 0 or row >= len(self._cable_leads):
            self._leads.setRowCount(0)
            self._leads_title.setText("Conductors — select a cable above")
            return
        self._show_leads(row)

    def _show_leads(self, row: int) -> None:
        cable = cast(QComboBox, self._cables_t.cellWidget(row, 1)).currentData()
        end = cast(QComboBox, self._cables_t.cellWidget(row, 3)).currentData()
        slot = _cell(self._cables_t, row, 0) or '?'
        self._leads_title.setText(f"Conductors of {slot}" + ("" if cable else " — choose its cable first"))
        self._leads.fill(_conductors(cable), self._cable_leads[row], self._device_pins,
                         _pins(end) if end else None)
        self._lead_row = row

    # ── Cable assembly ───────────────────────────────────────────────────────

    def _build_cable_assembly(self, layout: QVBoxLayout) -> None:
        ca = dp.cable_assembly(self._comp.attributes)
        info = QLabel("A factory-made cable: one part number, a fixed length. Its ends are its own connector "
                      "symbols (W5-X1 = End A, W5-X2 = End B), its conductors drawn already and locked.")
        info.setWordWrap(True)
        info.setStyleSheet("color: grey;")
        layout.addWidget(info)
        form = QFormLayout()
        self._ca_cable = _combo([("— choose —", None)] + _cables(), ca.cable_id)
        self._ca_length = QDoubleSpinBox()
        self._ca_length.setRange(0, 100000)
        self._ca_length.setDecimals(0)
        self._ca_length.setSuffix(" mm")
        self._ca_length.setValue(ca.length_mm)
        self._ca_a = _combo([(LEADS, None)] + _connectors(), ca.end_a_id)
        self._ca_b = _combo([(LEADS, None)] + _connectors(), ca.end_b_id)
        form.addRow("Cable:", self._ca_cable)
        form.addRow("Length:", self._ca_length)
        form.addRow("End A:", self._ca_a)
        form.addRow("End B:", self._ca_b)
        layout.addLayout(form)
        layout.addWidget(QLabel("Conductors"))
        self._ca_leads_t = _LeadsTable("End A pin", "End B pin")
        layout.addWidget(self._ca_leads_t, 1)
        self._ca_kept = list(ca.leads)
        for combo in (self._ca_cable, self._ca_a, self._ca_b):
            combo.currentIndexChanged.connect(self._ca_refresh)
        self._ca_refresh()

    def _ca_refresh(self, *_args) -> None:
        if self._ca_leads_t.rowCount():
            self._ca_kept = self._ca_leads_t.leads()
        a, b = self._ca_a.currentData(), self._ca_b.currentData()
        self._ca_leads_t.fill(_conductors(self._ca_cable.currentData()), self._ca_kept,
                              _pins(a) if a else [], _pins(b) if b else None)
        if not a:                                # End A as flying leads: nothing to choose there either
            for r in range(self._ca_leads_t.rowCount()):
                self._ca_leads_t.setCellWidget(r, 1, _combo([("loose end", "")]))

    # ── Device assembly ──────────────────────────────────────────────────────

    def _build_device_assembly(self, layout: QVBoxLayout) -> None:
        da = dp.device_assembly(self._comp.attributes)
        info = QLabel("A device and the connectors fitted to its open-end attached cables, ordered as separate "
                      "parts and put together in a separate assembly step. Placed as the device, with the "
                      "connectors fitted. The leads of one cable may go into several connectors: a row each.")
        info.setWordWrap(True)
        info.setStyleSheet("color: grey;")
        layout.addWidget(info)
        form = QFormLayout()
        devices = [(c.name, c.id) for c in cq.get_all_components("device")]
        self._da_device = _combo([("— choose —", None)] + devices, da.device_id)
        form.addRow("Device:", self._da_device)
        layout.addLayout(form)
        layout.addWidget(QLabel("Fitted connectors (each on one open-end attached cable of the device)"))
        self._da_fit = _table(["Cable", "Connector", "Slot"])
        layout.addWidget(self._da_fit)
        buttons = QHBoxLayout()
        add, remove = QPushButton("Add"), QPushButton("Remove")
        add.clicked.connect(self._da_add)
        remove.clicked.connect(self._da_remove)
        buttons.addWidget(add)
        buttons.addWidget(remove)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addWidget(QLabel("Conductors → cavities of the selected fitted connector "
                                "(— : the lead goes into another connector, or stays loose)"))
        self._da_cav = _LeadsTable("Device pin", "Cavity")
        layout.addWidget(self._da_cav, 1)
        self._da_list: list[dp.Fitted] = list(da.fitted)
        self._da_row: int | None = None
        self._da_device.currentIndexChanged.connect(self._da_device_changed)
        self._da_fit.itemSelectionChanged.connect(self._da_selected)
        self._da_fill()

    def _da_cables(self) -> list[dp.AttachedCable]:
        dev = cq.get_component(self._da_device.currentData()) if self._da_device.currentData() else None
        return [c for c in dp.device_parts(dev.attributes).cables if c.open_end] if dev is not None else []

    def _da_device_changed(self, *_args) -> None:
        self._da_flush()
        self._da_row = None
        slots = {c.slot for c in self._da_cables()}
        self._da_list = [f for f in self._da_list if f.cable_slot in slots]
        if not self._da_list:
            self._da_list = [dp.Fitted(c.slot, None, f"X{10 + k}") for k, c in enumerate(self._da_cables())]
        self._da_fill()

    def _da_fill(self) -> None:
        self._da_row = None
        cables = [(c.slot, c.slot) for c in self._da_cables()]
        self._da_fit.blockSignals(True)
        self._da_fit.setRowCount(len(self._da_list))
        for r, f in enumerate(self._da_list):
            cable = _combo(cables or [("—", "")], f.cable_slot)
            cable.currentIndexChanged.connect(lambda _i, row=r: self._da_show(row))
            self._da_fit.setCellWidget(r, 0, cable)
            combo = _combo([("— not fitted —", None)] + _connectors(), f.connector_id)
            combo.currentIndexChanged.connect(lambda _i, row=r: self._da_show(row))
            self._da_fit.setCellWidget(r, 1, combo)
            self._da_fit.setItem(r, 2, _text_item(f.slot))
        self._da_fit.blockSignals(False)
        if self._da_list:
            self._da_fit.selectRow(0)
            self._da_show(0)
        else:
            self._da_cav.setRowCount(0)

    def _da_add(self) -> None:
        self._da_flush()
        cables = self._da_cables()
        if not cables:
            return self._refuse("Choose a device with an open-end attached cable first.")
        taken = {f.slot for f in self._da_list}
        n = 10
        while f"X{n}" in taken:
            n += 1
        self._da_list.append(dp.Fitted(cables[0].slot, None, f"X{n}"))
        self._da_fill()
        self._da_fit.selectRow(len(self._da_list) - 1)

    def _da_remove(self) -> None:
        row = self._da_fit.currentRow()
        if 0 <= row < len(self._da_list):
            self._da_flush()
            self._da_list.pop(row)
            self._da_fill()

    def _da_flush(self) -> None:
        r = self._da_row
        if r is None or r >= self._da_fit.rowCount() or r >= len(self._da_list):
            return
        old = self._da_list[r]
        cav = {ld.no: ld.end_pin for ld in self._da_cav.leads() if ld.end_pin}
        slot = cast(QComboBox, self._da_fit.cellWidget(r, 0)).currentData() or ""
        self._da_list[r] = dp.Fitted(str(slot), cast(QComboBox, self._da_fit.cellWidget(r, 1)).currentData(),
                                     _cell(self._da_fit, r, 2), cav,
                                     {k: e for k, e in old.extensions.items() if k in cav})

    def _da_selected(self) -> None:
        self._da_flush()
        row = self._da_fit.currentRow()
        if row >= 0:
            self._da_show(row)

    def _da_show(self, row: int) -> None:
        if row >= len(self._da_list):
            return
        if self._da_row == row:
            self._da_flush()
        slot = cast(QComboBox, self._da_fit.cellWidget(row, 0)).currentData()
        cable = next((c for c in self._da_cables() if c.slot == slot), None)
        if cable is None:
            self._da_cav.setRowCount(0)
            self._da_row = row
            return
        connector = cast(QComboBox, self._da_fit.cellWidget(row, 1)).currentData()
        f = self._da_list[row]
        cav = f.cavities if f.cable_slot == cable.slot else {}
        leads = [dp.Lead(ld.no, ld.start_pin, cav.get(ld.no, "")) for ld in cable.leads]
        self._da_cav.fill(_conductors(cable.cable_id), leads, _pins(self._da_device.currentData()),
                          _pins(connector) if connector else [])
        for r in range(self._da_cav.rowCount()):            # the device pin is the cable's: shown, not chosen
            w = cast(QComboBox, self._da_cav.cellWidget(r, 1))
            w.setEnabled(False)
            ext = f.extensions.get(int(_cell_data(self._da_cav, r, 0) or 0))
            if ext is not None:
                item = self._da_cav.item(r, 0)
                if item is not None:
                    item.setText(item.text() + "  + extension" + (f" {ext.length_mm:g} mm" if ext.length_mm else ""))
        self._da_row = row

    # ── Save ─────────────────────────────────────────────────────────────────

    def _refuse(self, text: str) -> None:
        QMessageBox.warning(self, "Parts", text)

    def _save(self) -> None:
        kind = self._comp.component_type
        attrs = dict(self._comp.attributes)
        if kind == "device":
            self._flush_leads()
            parts = dp.DeviceParts()
            for r in range(self._builtin.rowCount()):
                slot = _cell(self._builtin, r, 0)
                conn = cast(QComboBox, self._builtin.cellWidget(r, 1)).currentData()
                if not slot or not conn:
                    return self._refuse(f"Built-in connector row {r + 1}: give it a slot and a connector.")
                parts.builtin.append(dp.BuiltinConnector(slot, conn))
            for r in range(self._cables_t.rowCount()):
                slot = _cell(self._cables_t, r, 0)
                cable = cast(QComboBox, self._cables_t.cellWidget(r, 1)).currentData()
                length = cast(QDoubleSpinBox, self._cables_t.cellWidget(r, 2)).value()
                end = cast(QComboBox, self._cables_t.cellWidget(r, 3)).currentData()
                end_slot = _cell(self._cables_t, r, 4)
                if not slot or not cable:
                    return self._refuse(f"Attached cable row {r + 1}: give it a slot and choose its cable.")
                if length <= 0:
                    return self._refuse(f"Attached cable {slot}: its fixed length is missing.")
                if end and not end_slot:
                    return self._refuse(f"Attached cable {slot}: give its end connector a slot (e.g. X2).")
                parts.cables.append(dp.AttachedCable(slot, cable, length, end, end_slot if end else "",
                                                     self._cable_leads[r]))
            slots = [b.slot for b in parts.builtin] + [c.slot for c in parts.cables] + \
                    [c.end_slot for c in parts.cables if c.end_slot]
            dup = sorted({s for s in slots if slots.count(s) > 1})
            if dup:
                return self._refuse(f"Each slot once: {', '.join(dup)} is used twice.")
            clash = sorted(set(slots) & set(self._taken_by_assemblies()))
            if clash:
                return self._refuse(f"{', '.join(clash)} is the slot of a fitted connector in a device assembly "
                                    "of this device: choose another.")
            attrs.update(dp.device_parts_attrs(parts))
            if parts.builtin and not attrs.get("pin_sides"):
                # The library's default layout (§142): the device's own pins (where its
                # cables start) on the left, the built-in connectors on the right edge.
                attrs["pin_sides"] = {num: "left" for num in self._device_pins}
        elif kind == "cable_assembly":
            cable = self._ca_cable.currentData()
            if not cable:
                return self._refuse("Choose the cable.")
            if self._ca_length.value() <= 0:
                return self._refuse("Give its fixed length.")
            attrs.update(dp.cable_assembly_attrs(dp.CableAssembly(
                cable, self._ca_length.value(), self._ca_a.currentData(), self._ca_b.currentData(),
                self._ca_leads_t.leads())))
        elif kind == dp.CTYPE_DEVICE_ASSEMBLY:
            self._da_flush()
            device = self._da_device.currentData()
            if not device:
                return self._refuse("Choose the device.")
            open_slots = {c.slot for c in self._da_cables()}
            fitted = [f for f in self._da_list if f.cable_slot in open_slots and f.connector_id]
            if any(not f.slot for f in fitted):
                return self._refuse("Give each fitted connector a slot (e.g. X3).")
            seen: dict[tuple[str, int], str] = {}
            for f in fitted:
                for no in f.cavities:
                    other = seen.setdefault((f.cable_slot, no), f.slot)
                    if other != f.slot:
                        return self._refuse(f"Conductor {no} of {f.cable_slot} goes into {other} and {f.slot}: "
                                            "a lead goes into one connector.")
            dev = cq.get_component(device)
            parts = dp.device_parts(dev.attributes) if dev is not None else dp.DeviceParts()
            used = {b.slot for b in parts.builtin} | {c.slot for c in parts.cables} | \
                {c.end_slot for c in parts.cables if c.end_slot}
            fitted_slots = [f.slot for f in fitted]
            clash = sorted((set(fitted_slots) & used) | {s for s in fitted_slots if fitted_slots.count(s) > 1})
            if clash:
                return self._refuse(f"Slot {', '.join(clash)} is taken already (by the device or another "
                                    "fitted connector): choose another.")
            attrs.update(dp.device_assembly_attrs(dp.DeviceAssembly(device, fitted)))
        self._comp.attributes = attrs
        cq.update_component(self._comp)
        self.accept()
