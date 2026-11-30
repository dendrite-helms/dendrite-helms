# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Pin Table dialog.
View and edit the full pin list for a component, including which Terminal
Group each cavity takes (the source for automatic terminal assignment).
"""

from __future__ import annotations

from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox,
    QHBoxLayout, QHeaderView, QLabel, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.utils import theme
from app.database.component_queries import (
    count_wire_connections_on_pins, get_all_terminal_groups, get_pins, save_pins,
)
from app.models.component import ComponentPin
from app.utils.constants import APP_NAME

_COL_NUMBER = 0
_COL_NAME   = 1
_COL_GENDER = 2
_COL_TYPE   = 3
_COL_GROUP  = 4
_COL_POS    = 5     # busbars only (§137): position from the bar's end
_COL_PURPOSE = 6    # busbars only: what the hole is for
_COL_SIDE   = 5     # devices only (§142): the side of the box the pin is drawn on
_SIDES      = ["left", "right", "top", "bottom"]
_HEADERS    = ["Pin #", "Pin Name", "Gender", "Type", "Terminal Group"]
_BUSBAR_HEADERS = ["Hole #", "Hole Name", "Stud", "Type", "Terminal Group", "Position from end (mm)", "Purpose"]

_PIN_ID_ROLE = Qt.ItemDataRole.UserRole   # stored on the Pin # cell; 0 = new pin

_GENDERS = ["unspecified", "male", "female"]
_TYPES   = ["signal", "power", "shield", "ground", "hvil"]   # hvil: §131


class PinTableDialog(QDialog):
    """Modal dialog to edit a component's pin table."""

    def __init__(
        self,
        component_id: int,
        component_name: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._component_id = component_id
        from app.database.connection import db
        row = db.fetchone("SELECT component_type FROM components WHERE id = ?", (component_id,))
        # A busbar's holes have a stud size instead of a gender (§136).
        self._busbar = row is not None and row["component_type"] == "busbar"
        # A device's pins: the side of its box each is drawn on, the library's default layout (§142).
        self._device = row is not None and row["component_type"] in ("device", "device_assembly")
        self._sides: dict = {}
        if self._device:
            import json
            attrs = db.fetchone("SELECT attributes_json FROM components WHERE id = ?", (component_id,))
            try:
                self._sides = dict(json.loads(attrs["attributes_json"] or "{}").get("pin_sides") or {}) \
                    if attrs else {}
            except (TypeError, ValueError):
                self._sides = {}
        from app.models.component import STUD_SIZES
        self._second = STUD_SIZES if self._busbar else _GENDERS
        self.setWindowTitle(f"{APP_NAME} — Pin Table: {component_name}")
        self.setMinimumSize(700, 440)
        self.setModal(True)
        self._groups = [(g.id, g.name) for g in get_all_terminal_groups()]
        self._offsets: dict[int, tuple[float, float]] = {}   # pin id → x/y offset

        self._build_ui()
        self._load_pins()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        info = QLabel(
            "Double-click a hole number, name, position or purpose to edit. Positions are measured from "
            "the bar's end; with every hole's position given, the holes are drawn where they are."
            if self._busbar else
            "Double-click a pin number or name to edit. "
            "Rows are saved in the order shown."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: grey; font-style: italic;")
        layout.addWidget(info)

        self._table = QTableWidget()
        headers = _BUSBAR_HEADERS if self._busbar else _HEADERS + ["Side"] if self._device else _HEADERS
        self._table.setColumnCount(len(headers))
        self._table.setHorizontalHeaderLabels(headers)
        self._table.horizontalHeader().setSectionResizeMode(
            _COL_NAME, QHeaderView.ResizeMode.Stretch
        )
        self._table.horizontalHeader().setSectionResizeMode(
            _COL_GROUP, QHeaderView.ResizeMode.ResizeToContents
        )
        self._table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._table.setAlternatingRowColors(True)
        layout.addWidget(self._table)

        # Row controls
        btn_row = QHBoxLayout()
        add_btn = QPushButton(theme.plus("Add Pin"))
        add_btn.clicked.connect(self._add_row)
        del_btn = QPushButton("− Remove Selected")
        del_btn.clicked.connect(self._remove_selected)
        gen_btn = QPushButton("Auto-number")
        gen_btn.setToolTip("Set Pin # = row index (1, 2, 3...)")
        gen_btn.clicked.connect(self._auto_number)
        btn_row.addWidget(add_btn)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(gen_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Bulk gender: a connector's pins almost always share one (glossary D4)
        gender_row = QHBoxLayout()
        gender_row.addWidget(QLabel("Stud for selected holes:" if self._busbar else "Gender for selected pins:"))
        self._bulk_gender = self._choice_combo(self._second, None)
        gender_row.addWidget(self._bulk_gender, 1)
        gender_btn = QPushButton("Apply")
        gender_btn.clicked.connect(self._apply_gender_to_selected)
        gender_row.addWidget(gender_btn)
        layout.addLayout(gender_row)

        # Bulk Terminal Group assignment: one cavity, a range, or any selection
        group_row = QHBoxLayout()
        group_row.addWidget(QLabel("Terminal Group for selected pins:"))
        self._bulk_group = self._group_combo(None)
        group_row.addWidget(self._bulk_group, 1)
        apply_btn = QPushButton("Apply")
        apply_btn.clicked.connect(self._apply_group_to_selected)
        group_row.addWidget(apply_btn)
        layout.addLayout(group_row)
        if not self._groups:
            hint = QLabel("No Terminal Groups exist yet. Create them under Terminal Groups.")
            hint.setStyleSheet("color: grey; font-style: italic;")
            layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── Load ──────────────────────────────────────────────────────────────────

    def _load_pins(self) -> None:
        pins = get_pins(self._component_id)
        if self._device:
            from app.canvas.items.placement_item import default_sides
            self._sides = {**default_sides([p.pin_number for p in pins]), **self._sides}
        self._table.setRowCount(len(pins))
        for row, pin in enumerate(pins):
            self._set_row(row, pin)

    def _set_row(self, row: int, pin: ComponentPin) -> None:
        num_item = QTableWidgetItem(pin.pin_number)
        num_item.setData(_PIN_ID_ROLE, pin.id)
        if pin.id:
            self._offsets[pin.id] = (pin.x_offset_mm, pin.y_offset_mm)
        self._table.setItem(row, _COL_NUMBER, num_item)
        self._table.setItem(row, _COL_NAME,   QTableWidgetItem(pin.pin_name))
        self._table.setCellWidget(row, _COL_GENDER, self._choice_combo(
            self._second, (pin.stud_size or "M8") if self._busbar else pin.gender))
        self._table.setCellWidget(row, _COL_TYPE, self._choice_combo(_TYPES, pin.pin_type))
        self._table.setCellWidget(row, _COL_GROUP, self._group_combo(pin.terminal_group_id))
        if self._busbar:
            self._table.setItem(row, _COL_POS, QTableWidgetItem(
                "" if pin.position_mm is None else f"{pin.position_mm:g}"))
            self._table.setItem(row, _COL_PURPOSE, QTableWidgetItem(pin.purpose))
        if self._device:
            self._table.setCellWidget(row, _COL_SIDE, self._choice_combo(
                _SIDES, self._sides.get(pin.pin_number, "left" if row % 2 == 0 else "right")))

    @staticmethod
    def _choice_combo(choices: list[str], value: str | None) -> QComboBox:
        """Gender and pin type: a fixed list, so a typo cannot silently become the default
        (glossary D11). An unknown stored value shows the first choice."""
        combo = QComboBox()
        combo.addItems(choices)
        combo.setCurrentIndex(max(combo.findText(value or ""), 0))
        return combo

    def _group_combo(self, group_id: int | None) -> QComboBox:
        combo = QComboBox()
        combo.addItem("(none)", None)
        for gid, name in self._groups:
            combo.addItem(name, gid)
        idx = combo.findData(group_id)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        return combo

    def _row_pin_id(self, row: int) -> int:
        item = self._table.item(row, _COL_NUMBER)
        return int(item.data(_PIN_ID_ROLE) or 0) if item else 0

    def _selected_rows(self) -> list[int]:
        return sorted({idx.row() for idx in self._table.selectedIndexes()})

    def _apply_group_to_selected(self) -> None:
        gid = self._bulk_group.currentData()
        for row in self._selected_rows():
            combo = cast(QComboBox, self._table.cellWidget(row, _COL_GROUP))
            combo.setCurrentIndex(max(combo.findData(gid), 0))

    def _apply_gender_to_selected(self) -> None:
        gender = self._bulk_gender.currentText()
        for row in self._selected_rows():
            cast(QComboBox, self._table.cellWidget(row, _COL_GENDER)).setCurrentText(gender)

    # ── Row operations ────────────────────────────────────────────────────────

    def _add_row(self) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        pin = ComponentPin(pin_number=str(row + 1), pin_name=f"{'Hole' if self._busbar else 'Pin'} {row + 1}")
        self._set_row(row, pin)
        self._table.scrollToBottom()
        self._table.setCurrentCell(row, _COL_NAME)

    def _remove_selected(self) -> None:
        rows = sorted(self._selected_rows(), reverse=True)
        if not rows:
            return
        message = f"Remove {len(rows)} pin(s)?"
        wired = count_wire_connections_on_pins([pid for r in rows if (pid := self._row_pin_id(r))])
        if wired:
            message += (
                f"\n\n{wired} wire(s) are connected to these pins. "
                "They will stay on the sheets but no longer be attached to a pin."
            )
        reply = QMessageBox.question(
            self, "Remove Pins", message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            for r in rows:
                self._table.removeRow(r)

    def _auto_number(self) -> None:
        for row in range(self._table.rowCount()):
            item = self._table.item(row, _COL_NUMBER)
            if item is None:
                item = QTableWidgetItem()
                self._table.setItem(row, _COL_NUMBER, item)
            item.setText(str(row + 1))

    # ── Save ──────────────────────────────────────────────────────────────────

    def _save(self) -> None:
        pins: list[ComponentPin] = []
        seen: set[str] = set()
        for row in range(self._table.rowCount()):
            def cell(col: int, row: int = row) -> str:
                item = self._table.item(row, col)
                return item.text().strip() if item else ""

            num = cell(_COL_NUMBER)
            if not num:
                QMessageBox.warning(
                    self, "Validation",
                    f"Row {row + 1}: pin number cannot be empty.",
                )
                return
            if num in seen:
                QMessageBox.warning(
                    self, "Validation",
                    f"Row {row + 1}: pin number {num!r} is used more than once.",
                )
                return
            seen.add(num)

            position, purpose = None, ""
            if self._busbar:
                text = cell(_COL_POS).replace(",", ".")
                try:
                    position = float(text) if text else None
                except ValueError:
                    QMessageBox.warning(self, "Validation",
                                        f"Row {row + 1}: the position {text!r} is not a number (mm).")
                    return
                if position is not None and position < 0:
                    QMessageBox.warning(self, "Validation", f"Row {row + 1}: the position cannot be negative.")
                    return
                purpose = cell(_COL_PURPOSE)

            second = cast(QComboBox, self._table.cellWidget(row, _COL_GENDER)).currentText()
            gender, stud = ("unspecified", second) if self._busbar else (second, "")
            ptype = cast(QComboBox, self._table.cellWidget(row, _COL_TYPE)).currentText()

            pin_id = self._row_pin_id(row)
            ox, oy = self._offsets.get(pin_id, (0.0, 0.0))
            pins.append(
                ComponentPin(
                    id=pin_id,
                    component_id=self._component_id,
                    pin_number=num,
                    pin_name=cell(_COL_NAME),
                    gender=gender,
                    pin_type=ptype,
                    x_offset_mm=ox,
                    y_offset_mm=oy,
                    terminal_group_id=cast(QComboBox, self._table.cellWidget(row, _COL_GROUP)).currentData(),
                    stud_size=stud,
                    position_mm=position,
                    purpose=purpose,
                )
            )

        save_pins(self._component_id, pins)
        if self._device:                                  # the library's pin layout (§142)
            import json

            from app.database.connection import db
            row_ = db.fetchone("SELECT attributes_json FROM components WHERE id = ?", (self._component_id,))
            attrs = json.loads(row_["attributes_json"] or "{}") if row_ else {}
            attrs["pin_sides"] = {
                cast(QTableWidgetItem, self._table.item(r, _COL_NUMBER)).text().strip():
                    cast(QComboBox, self._table.cellWidget(r, _COL_SIDE)).currentText()
                for r in range(self._table.rowCount())}
            db.execute("UPDATE components SET attributes_json = ? WHERE id = ?",
                       (json.dumps(attrs, ensure_ascii=False), self._component_id))
            db.commit()
        self.accept()
