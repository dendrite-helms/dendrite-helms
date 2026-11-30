# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Properties Panel.
Right dock — shows detail for the currently selected placement or instance.
Allows inline editing of designation, assignment (vehicle section OR
harness), and location.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)

from app.database.instance_queries import (
    get_instance, get_placements_for_instance, update_instance,
)
from app.windows.dialogs.instance_dialog import (
    assignment_from_combo, populate_assignment_combo,
)
from app.windows.panels.net_tables import PinsBox, WiresPage


class PropertiesPanel(QWidget):
    """Shows and allows editing of the selected instance's properties."""

    instance_updated = Signal(int)   # instance_id — reload device tree entry
    # Assigned to changed, for one item or several (§134): (instance ids, section id, harness id).
    # The main window moves them under the harness rules.
    assign_requested = Signal(list, object, object)
    # Nets renamed or joined here (§138): a status note; the main window redraws the sheet.
    nets_changed = Signal(str)
    wires_changed = Signal(list, str)          # wire_connection ids changed on the Wires page, a note
    wire_properties_requested = Signal(int)    # wire_segments id
    # The item now shown (None: nothing, wires, several): the 3D Model panel follows it (§163).
    shown_instance = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._instance_id: int | None = None
        self._instance_ids: list[int] = []
        # The open sheet's id (set by the main window): its nets are shown first.
        self.current_sheet: Callable[[], int | None] = lambda: None
        self._build_ui()
        self._show_empty()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self._stack = QStackedWidget()

        # Page 0 — empty
        empty = QLabel("Select a component or wires on the canvas, or an item in the Device Tree.")
        empty.setWordWrap(True)
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setStyleSheet("color: grey; font-style: italic;")
        self._stack.addWidget(empty)

        # Page 1 — instance detail
        self._stack.addWidget(self._build_detail_page())

        # Page 2 — selected wires (§138)
        self._wires_page = WiresPage()
        self._wires_page.renamed.connect(lambda old, new: self._renamed(old, new))
        self._wires_page.joined.connect(
            lambda name, n: self.nets_changed.emit(f"{n} wires now on net {name}, on every sheet."))
        self._wires_page.wires_changed.connect(self.wires_changed)
        self._wires_page.properties_requested.connect(self.wire_properties_requested)
        self._stack.addWidget(self._wires_page)

        layout.addWidget(self._stack)

    def _build_detail_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(4, 4, 4, 4)

        # Header
        self._icon_lbl  = QLabel()
        self._icon_lbl.setStyleSheet("font-size: 20px;")
        self._type_lbl  = QLabel()
        self._type_lbl.setStyleSheet("color: grey;")
        self._name_lbl  = QLabel()
        self._name_lbl.setStyleSheet("font-weight: bold; font-size: 13px;")

        layout.addWidget(self._icon_lbl)
        layout.addWidget(self._type_lbl)
        layout.addWidget(self._name_lbl)

        # Editable fields
        edit_box = QGroupBox("Item Properties")
        form = QFormLayout(edit_box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._desig_edit    = QLineEdit()
        self._assign_combo  = QComboBox()
        self._location_edit = QLineEdit()

        # Narrow panel: labels go above their fields, drop-downs shrink (§138).
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for combo in (self._assign_combo,):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
        form.addRow("Designation:",   self._desig_edit)
        form.addRow("Assigned to:",   self._assign_combo)
        form.addRow("Location note:", self._location_edit)
        # Busbars (§136): also listed in a harness's BOM, when delivered with it.
        self._bom_label = QLabel("Also in harness BOM:")
        self._bom_combo = QComboBox()
        self._bom_combo.setToolTip("A busbar delivered with a harness is listed in that harness's BOM too.")
        self._bom_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._bom_combo.setMinimumContentsLength(8)
        form.addRow(self._bom_label, self._bom_combo)
        # A device's value and rating (§175): empty = its part's, shown in grey.
        self._value_label = QLabel("Value:")
        self._value_edit = QLineEdit()
        self._value_edit.setToolTip("This item's value, drawn under its designation and listed in the BOM. "
                                    "Empty: the component's value (shown in grey).")
        self._rating_label = QLabel("Rating:")
        self._rating_edit = QLineEdit()
        self._rating_edit.setToolTip("This item's rating, listed in the BOM. Empty: the component's.")
        self._show_value = QCheckBox("Show value")
        self._show_value.setToolTip("Draw the value on the sheet. Off: hidden on this item, still in the BOM.")
        form.addRow(self._value_label, self._value_edit)
        form.addRow(self._rating_label, self._rating_edit)
        form.addRow("", self._show_value)
        # A test contact's pin (§176): any terminal from the library, for one or several contacts at once.
        self._pin_label = QLabel("Pin:")
        self._pin_combo = QComboBox()
        self._pin_combo.setToolTip("The pin (terminal) used for this test contact, e.g. a Molex female pin or a "
                                   "Faston. Counted in the BOM under Terminals; checked against its wire's size.")
        self._pin_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._pin_combo.setMinimumContentsLength(8)
        self._show_pin = QCheckBox("Show pin")
        self._show_pin.setToolTip("Write the pin's part number under the test contact on the sheet.")
        form.addRow(self._pin_label, self._pin_combo)
        form.addRow("", self._show_pin)

        apply_btn = QPushButton("Apply Changes")
        apply_btn.clicked.connect(self._apply_changes)
        # Enter in a field applies, like the button (hand test, §147).
        self._desig_edit.returnPressed.connect(self._apply_changes)
        self._location_edit.returnPressed.connect(self._apply_changes)
        self._value_edit.returnPressed.connect(self._apply_changes)
        self._rating_edit.returnPressed.connect(self._apply_changes)
        form.addRow("", apply_btn)

        layout.addWidget(edit_box)

        # Placement summary
        place_box = QGroupBox("Instances")
        place_layout = QVBoxLayout(place_box)
        self._placement_label = QLabel("—")
        self._placement_label.setWordWrap(True)
        place_layout.addWidget(self._placement_label)
        layout.addWidget(place_box)

        # Its pins and their nets, renamed by typing (§138)
        self._pins_box = PinsBox()
        self._pins_box.renamed.connect(lambda old, new: self._renamed(old, new))
        layout.addWidget(self._pins_box)

        layout.addStretch()
        scroll.setWidget(inner)
        return scroll

    # ── Public API ────────────────────────────────────────────────────────────

    def show_instances(self, instance_ids: list[int]) -> None:
        """
        Several items: only "Assigned to", one choice for all ("— several —"
        while they differ, which Apply leaves as it is). Design log §134.
        """
        insts = [i for i in (get_instance(iid) for iid in instance_ids) if i is not None]
        if len(insts) < 2:
            if insts:
                self.show_instance(insts[0].id)
            else:
                self._show_empty()
            return
        self._instance_id = None
        self._instance_ids = [i.id for i in insts]
        self.shown_instance.emit(None)
        self._icon_lbl.setText("")
        self._type_lbl.setText(f"{len(insts)} items selected")
        names = ", ".join(i.designation or "?" for i in insts[:8]) + (" …" if len(insts) > 8 else "")
        self._name_lbl.setText(names)
        for edit in (self._desig_edit, self._location_edit):
            edit.clear()
            edit.setEnabled(False)
        self._bom_label.setVisible(False)
        self._bom_combo.setVisible(False)
        self._show_value_rows(None)
        self._show_pin_rows([i.id for i in insts])
        assignments = {(i.vehicle_section_id, i.harness_id) for i in insts}
        section, harness = next(iter(assignments)) if len(assignments) == 1 else (None, None)
        self._several_assignment = (section, harness) if len(assignments) == 1 else None
        populate_assignment_combo(self._assign_combo, section, harness)
        if len(assignments) > 1:
            self._assign_combo.insertItem(0, "— several —", "keep")
            self._assign_combo.setCurrentIndex(0)
        self._placement_label.setText(f"{len(insts)} items — select one to see where it is drawn.")
        self._pins_box.show_pins(self._instance_ids, self.current_sheet())
        self._stack.setCurrentIndex(1)

    def refresh_instance(self, instance_id: int) -> None:
        """Show this item afresh if it is the one shown (it was renamed elsewhere, §165)."""
        if self._instance_id == instance_id:
            self.show_instance(instance_id)

    def show_instance(self, instance_id: int) -> None:
        inst = get_instance(instance_id)
        if not inst:
            self._show_empty()
            return

        self._instance_id = instance_id
        self._instance_ids = [instance_id]
        self.shown_instance.emit(instance_id)
        for edit in (self._desig_edit, self._location_edit):
            edit.setEnabled(True)

        self._icon_lbl.setText(inst.icon_char)
        self._type_lbl.setText(inst.component_type.capitalize() +
                               (f" / {inst.sub_type}" if inst.sub_type else ""))
        self._name_lbl.setText(inst.component_name)
        self._desig_edit.setText(inst.designation)
        self._location_edit.setText(inst.location_description)

        busbar = inst.component_type == "busbar"
        populate_assignment_combo(
            self._assign_combo, inst.vehicle_section_id, inst.harness_id, harnesses_too=not busbar
        )
        self._bom_label.setVisible(busbar)
        self._bom_combo.setVisible(busbar)
        if busbar:
            from app.database.busbars import bom_harness
            from app.database.instance_queries import get_all_harnesses
            self._bom_combo.clear()
            self._bom_combo.addItem("— no —", None)
            for h in get_all_harnesses():
                self._bom_combo.addItem(h.name, h.id)
            self._bom_combo.setCurrentIndex(max(self._bom_combo.findData(bom_harness(instance_id)), 0))

        from app.database import item_values
        self._show_value_rows(item_values.of_item(instance_id))
        self._show_pin_rows([instance_id])

        # Placement summary
        placements = get_placements_for_instance(instance_id)
        from app.models.project import project
        sheets = {s["id"]: s["name"] for s in project.get_sheets()}
        if placements:
            lines = []
            for pl in placements:
                sname = sheets.get(pl.sheet_id, f"Sheet {pl.sheet_id}")
                main  = " ★" if pl.is_main else ""
                lines.append(f"• {sname}  ({pl.x_mm:.1f}, {pl.y_mm:.1f} mm){main}")
            self._placement_label.setText("\n".join(lines))
        else:
            self._placement_label.setText("Not placed on any sheet.")

        self._pins_box.show_pins([instance_id], self.current_sheet())
        self._stack.setCurrentIndex(1)

    def show_wires(self, segment_ids: list[int]) -> None:
        """Selected wires on a logical sheet: their nets and properties (§138)."""
        self._instance_id = None
        self._instance_ids = []
        self.shown_instance.emit(None)
        self._wires_page.show_wires(segment_ids)
        self._stack.setCurrentIndex(2)

    def _renamed(self, old: str, new: str) -> None:
        self.nets_changed.emit(f"Net {old} renamed to {new} on every sheet.")
        self.refresh_nets()

    def refresh_nets(self) -> None:
        """Nets may have changed (renamed here or elsewhere): the tables show them again."""
        if self._stack.currentIndex() == 2:
            self._wires_page.refresh()
        elif self._stack.currentIndex() == 1:
            self._pins_box.refresh()

    def clear(self) -> None:
        self._show_empty()

    # ── Private ───────────────────────────────────────────────────────────────

    def _show_value_rows(self, values) -> None:
        """The Value / Rating rows and the Show value tick, for a device (values: item_values.ItemValue)."""
        for w in (self._value_label, self._value_edit, self._rating_label, self._rating_edit, self._show_value):
            w.setVisible(values is not None)
        if values is None:
            return
        self._value_edit.setText(values.own_value or "")
        self._value_edit.setPlaceholderText(values.part_value or "none")
        self._rating_edit.setText(values.own_rating or "")
        self._rating_edit.setPlaceholderText(values.part_rating or "none")
        self._show_value.setChecked(values.show)

    def _contacts(self, ids: list[int]) -> list[int]:
        """These items if every one of them is a test contact (TP1.1 …), else []."""
        from app.database.connection import db
        from app.database.contacts import ROLE_CONTACT
        if not ids:
            return []
        marks = ",".join("?" * len(ids))
        row = db.fetchone(f"SELECT COUNT(*) AS n FROM component_instances ci JOIN components c "
                          f"ON c.id = ci.component_id WHERE ci.id IN ({marks}) AND c.component_type = 'test_contact' "
                          f"AND ci.part_role = ?", (*ids, ROLE_CONTACT))
        return list(ids) if row is not None and row["n"] == len(set(ids)) else []

    def _show_pin_rows(self, ids: list[int]) -> None:
        """The Pin drop-down and Show pin tick (§176) for test contacts; "— several —" / partly ticked when they differ."""
        from app.database import contacts as tc
        from app.database.component_queries import get_all_components
        contacts = self._contacts(ids)
        for w in (self._pin_label, self._pin_combo, self._show_pin):
            w.setVisible(bool(contacts))
        if not contacts:
            return
        pins = {tc.pin_of(i)[0] for i in contacts}
        shows = {tc.pin_of(i)[1] for i in contacts}
        self._pin_combo.clear()
        if len(pins) > 1:
            self._pin_combo.addItem("— several —", "keep")
        self._pin_combo.addItem("— none —", None)
        for t in sorted(get_all_components("terminal"), key=lambda c: c.name.lower()):
            self._pin_combo.addItem(t.name + (f"  ({t.part_number})" if t.part_number else ""), t.id)
        current = "keep" if len(pins) > 1 else next(iter(pins))
        self._pin_combo.setCurrentIndex(max(self._pin_combo.findData(current), 0))
        self._show_pin.setTristate(len(shows) > 1)
        self._show_pin.setCheckState(Qt.CheckState.PartiallyChecked if len(shows) > 1 else
                                     Qt.CheckState.Checked if True in shows else Qt.CheckState.Unchecked)

    def _apply_pins(self, ids: list[int]) -> bool:
        """Store the Pin and Show pin choices for these test contacts; whether they are test contacts."""
        from app.database import contacts as tc
        contacts = self._contacts(ids)
        if not contacts or not self._pin_combo.isVisibleTo(self):
            return False
        pin = self._pin_combo.currentData()
        state = self._show_pin.checkState()
        tc.set_pin(contacts, pin=tc.KEEP if pin == "keep" else pin,
                   show=tc.KEEP if state == Qt.CheckState.PartiallyChecked else state == Qt.CheckState.Checked)
        return True

    def _show_empty(self) -> None:
        self._instance_id = None
        self._instance_ids = []
        self._stack.setCurrentIndex(0)
        self.shown_instance.emit(None)

    def _apply_changes(self) -> None:
        if self._instance_id is None:
            ids = list(self._instance_ids)
            if len(ids) > 1 and self._apply_pins(ids):     # several test contacts' pins at once (§176)
                self.instance_updated.emit(ids[0])
            if len(ids) > 1 and self._assign_combo.currentData() != "keep":
                section, harness = assignment_from_combo(self._assign_combo)
                if (section, harness) != getattr(self, "_several_assignment", None):   # only when changed
                    self.assign_requested.emit(ids, section, harness)
            return
        inst = get_instance(self._instance_id)
        if not inst:
            return
        new = self._desig_edit.text().strip()
        if new != inst.designation:
            # The same rule as the AI's rename_item (§152): not empty, no spaces, not another item's.
            from PySide6.QtWidgets import QMessageBox

            from app.database.operations import OperationRefused, check_designation
            try:
                new = check_designation(inst.id, new)
            except OperationRefused as exc:
                QMessageBox.warning(self, "Designation", str(exc))
                self._desig_edit.setText(inst.designation)
                return
        inst.designation         = new
        inst.location_description = self._location_edit.text().strip()
        update_instance(inst)
        if inst.component_type == "busbar":
            from app.database.busbars import set_bom_harness
            set_bom_harness(inst.id, self._bom_combo.currentData())
        if inst.component_type == "device":
            from app.database import item_values
            item_values.set_item(inst.id, value=self._value_edit.text(), rating=self._rating_edit.text(),
                                 show=self._show_value.isChecked())
        self._apply_pins([inst.id])
        self.instance_updated.emit(self._instance_id)
        section, harness = assignment_from_combo(self._assign_combo)
        if (section, harness) != (inst.vehicle_section_id, inst.harness_id):
            # Another section or harness: moved under the harness rules (§134).
            self.assign_requested.emit([self._instance_id], section, harness)
