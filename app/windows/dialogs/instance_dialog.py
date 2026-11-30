# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Instance Dialog.
Shown when a component is placed on a sheet.
Sets designation, assignment (vehicle section OR harness), and location.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from app.utils import theme
from app.database.instance_queries import (
    all_used_designations, auto_designate,
    get_all_harnesses, get_all_vehicle_sections,
)
from app.models.instance import InstanceData, STATE_UNPLACED
from app.utils.constants import APP_NAME


class InstanceDialog(QDialog):
    """
    Shown when placing a component on a sheet.
    Creates a new InstanceData on accept; does NOT write to DB itself —
    the caller writes both instance and placement.
    """

    def __init__(
        self,
        component_id: int,
        component_name: str,
        component_type: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._component_id   = component_id
        self._component_name = component_name
        self._component_type = component_type

        self.setWindowTitle(f"{APP_NAME} — Place {component_name}")
        self.setMinimumWidth(360)
        self.setModal(True)

        # Pre-compute auto designation
        self._auto_desig = auto_designate(component_id)

        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Designation
        self._desig_edit = QLineEdit(self._auto_desig)
        self._desig_edit.setToolTip(
            "IEC 81346 designation — auto-generated, editable.\n"
            "Must be unique within the project."
        )
        form.addRow("Designation *:", self._desig_edit)

        # Assignment — a vehicle section or a harness, never both
        self._assign_combo = QComboBox()
        populate_assignment_combo(self._assign_combo, harnesses_too=self._component_type != "busbar")
        form.addRow("Assigned to:", self._assign_combo)

        # A test contact set: how many contacts (§169)
        self._contacts = None
        if self._component_type == "test_contact":
            from PySide6.QtWidgets import QSpinBox
            self._contacts = QSpinBox()
            self._contacts.setRange(1, 99)
            self._contacts.setValue(4)
            self._contacts.setToolTip("How many contacts the set has: TP1.1, TP1.2 … each drawn and moved on its "
                                      "own, its tip snapping onto any connector pin.")
            form.addRow("How many?:", self._contacts)

        # Location
        self._location_edit = QLineEdit()
        self._location_edit.setPlaceholderText("e.g. Engine bay, left side")
        form.addRow("Location note:", self._location_edit)

        layout.addLayout(form)

        hint = QLabel(
            "<i>The designation and assignment can be changed later\n"
            "via the Properties panel.</i>"
        )
        hint.setTextFormat(Qt.TextFormat.RichText)
        hint.setStyleSheet("color: grey;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── Result ────────────────────────────────────────────────────────────────

    def _accept(self) -> None:
        desig = self._desig_edit.text().strip()
        if not desig:
            self._desig_edit.setFocus()
            return
        # Warn on duplicate (non-blocking — engineer may intentionally reuse)
        used = all_used_designations()
        if desig in used:
            from PySide6.QtWidgets import QMessageBox
            reply = QMessageBox.question(
                self, "Duplicate Designation",
                f"'{desig}' is already used in this project.\n"
                "Use it anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        self.accept()

    def contact_count(self) -> int:
        """A test contact set: how many contacts were asked for (0 for any other item)."""
        return self._contacts.value() if self._contacts is not None else 0

    def build_instance(self) -> InstanceData:
        """Call after accepted() to get the configured InstanceData."""
        section_id, harness_id = assignment_from_combo(self._assign_combo)
        return InstanceData(
            component_id=self._component_id,
            component_name=self._component_name,
            component_type=self._component_type,
            designation=self._desig_edit.text().strip(),
            vehicle_section_id=section_id,
            harness_id=harness_id,
            location_description=self._location_edit.text().strip(),
            state=STATE_UNPLACED,
        )


# ── Assignment combo (shared with the Properties panel) ───────────────────────

def populate_assignment_combo(
    combo: QComboBox,
    section_id: int | None = None,
    harness_id: int | None = None,
    harnesses_too: bool = True,
) -> None:
    """
    Fill one combo with every vehicle section and harness. An instance belongs
    to exactly one of them (or neither), so a single choice is the whole
    assignment. Item data is ("section"|"harness", id), or None for unassigned.
    harnesses_too=False: sections only (a busbar is never in a harness, §136).
    """
    combo.clear()
    combo.addItem("— Unassigned —", None)
    sections  = get_all_vehicle_sections()
    harnesses = get_all_harnesses() if harnesses_too else []
    if sections:
        combo.insertSeparator(combo.count())
        for s in sections:
            combo.addItem(theme.tree_text("🏗", s.name), ("section", s.id))
            if s.id == section_id:
                combo.setCurrentIndex(combo.count() - 1)
    if harnesses:
        combo.insertSeparator(combo.count())
        for h in harnesses:
            combo.addItem(theme.tree_text("🔌", h.name), ("harness", h.id))
            if h.id == harness_id:
                combo.setCurrentIndex(combo.count() - 1)


def assignment_from_combo(combo: QComboBox) -> tuple[int | None, int | None]:
    """Return (vehicle_section_id, harness_id) — at most one is set."""
    data = combo.currentData()
    if not data:
        return None, None
    kind, ident = data
    return (ident, None) if kind == "section" else (None, ident)
