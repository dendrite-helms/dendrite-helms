# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Add / Edit Component dialog.
Presents a form that adapts to the selected component type.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFormLayout, QGroupBox, QHeaderView, QLabel, QLineEdit, QMessageBox, QScrollArea, QSpinBox,
    QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from app.database.component_queries import (
    component_name_exists, create_component, update_component,
)
from app.models.component import (
    BROWSER_TYPES, CTYPE_BUSBAR, CTYPE_CONNECTOR, CTYPE_DEVICE, CTYPE_SPLICE,
    CTYPE_TERMINAL, CTYPE_TEST_CONTACT, CTYPE_WIRE, LIBRARY_TYPES, STUD_SIZES,
    SUB_TERMINAL_RING, Component,
)
from app.models import accessory as acc
from app.models import cable as cm
from app.utils.constants import APP_NAME


class ComponentDialog(QDialog):
    """Modal dialog for creating or editing a component."""

    def __init__(
        self,
        parent: QWidget | None = None,
        component: Component | None = None,
    ) -> None:
        super().__init__(parent)
        self._editing = component is not None
        self._component = component or Component()

        title = "Edit Component" if self._editing else "New Component"
        self.setWindowTitle(f"{APP_NAME} — {title}")
        self.setMinimumWidth(520)
        self.setModal(True)

        self._build_ui()
        if self._editing:
            self._populate()

    # ── Public ────────────────────────────────────────────────────────────────

    @property
    def component(self) -> Component:
        return self._component

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), "General")
        tabs.addTab(self._build_attributes_tab(), "Attributes")
        layout.addWidget(tabs)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── General tab ───────────────────────────────────────────────────────────

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Type selector (disabled when editing)
        self._type_combo = QComboBox()
        # Editing: every type there is (a core made by the program too); new: the creatable ones.
        for ct in (BROWSER_TYPES if self._editing else LIBRARY_TYPES):
            label = f"{ct['icon']}  {ct['label']}"
            self._type_combo.addItem(label, (ct["type"], ct["sub_type"]))
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        if self._editing:
            self._type_combo.setEnabled(False)

        self._name_edit  = QLineEdit()
        self._mfr_edit   = QLineEdit()
        self._pn_edit    = QLineEdit()
        self._ipn_edit   = QLineEdit()
        self._ipn_edit.setPlaceholderText("optional — your company's own")
        self._ipn_edit.setToolTip("Your company's own part number (e.g. from the ERP); unique in the library.")
        self._desc_edit  = QLineEdit()
        self._ds_edit    = QLineEdit()
        self._ds_edit.setPlaceholderText("file path or web address")
        self._ds_edit.setToolTip("The datasheet this component was taken from (§155); shown as a link")

        form.addRow("Component type:", self._type_combo)
        form.addRow("Name *:",         self._name_edit)
        form.addRow("Manufacturer:",   self._mfr_edit)
        form.addRow("Part number:",    self._pn_edit)
        form.addRow("Internal part number:", self._ipn_edit)
        form.addRow("Description:",    self._desc_edit)
        form.addRow("Datasheet:",      self._ds_edit)

        return w

    # ── Attributes tab ────────────────────────────────────────────────────────

    def _build_attributes_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        self._attr_stack = QStackedWidget()

        self._page_device    = self._build_device_attrs()
        self._page_connector = self._build_connector_attrs()
        self._page_wire      = self._build_wire_attrs()
        self._page_splice    = self._build_splice_attrs()
        self._page_terminal  = self._build_terminal_attrs()

        self._attr_stack.addWidget(self._page_device)
        self._attr_stack.addWidget(self._page_connector)
        self._attr_stack.addWidget(self._page_wire)
        self._attr_stack.addWidget(self._page_splice)
        self._attr_stack.addWidget(self._page_terminal)
        self._page_accessory = QWidget()        # filled per accessory sub-type
        self._acc_form = QFormLayout(self._page_accessory)
        self._acc_fields: dict[str, QWidget] = {}
        self._acc_sub: str | None = None
        self._attr_stack.addWidget(self._page_accessory)
        self._page_cable = self._build_cable_attrs()     # fields depend on LV / HV
        self._attr_stack.addWidget(self._page_cable)
        self._page_busbar = self._build_busbar_attrs()   # §136
        self._attr_stack.addWidget(self._page_busbar)
        self._page_test = self._build_test_contact_attrs()   # §169
        self._attr_stack.addWidget(self._page_test)

        layout.addWidget(self._attr_stack)
        layout.addStretch()

        # Trigger correct page for current type combo selection
        self._on_type_changed(self._type_combo.currentIndex())
        return w

    # ── Device attrs ──────────────────────────────────────────────────────────

    def _build_device_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._dev_prefix    = QLineEdit()
        self._dev_prefix.setMaxLength(8)
        self._dev_prefix.setPlaceholderText("e.g. K, X, A")
        self._dev_voltage   = QDoubleSpinBox()
        self._dev_voltage.setRange(0, 1000); self._dev_voltage.setSuffix(" V"); self._dev_voltage.setDecimals(0)
        self._dev_current   = QDoubleSpinBox()
        self._dev_current.setRange(0, 10000); self._dev_current.setSuffix(" A"); self._dev_current.setDecimals(1)
        self._dev_ip        = QLineEdit()
        self._dev_ip.setPlaceholderText("e.g. IP67")

        # The value drawn under the designation and listed in the BOM (§175); kept as typed.
        self._dev_value = QLineEdit()
        self._dev_value.setPlaceholderText("e.g. 2.2 kΩ, 2N3904, 10 A")
        self._dev_value.setToolTip("Drawn under the item's designation on the sheet and given its own BOM "
                                   "column. An item can have its own value (Properties).")
        self._dev_rating = QLineEdit()
        self._dev_rating.setPlaceholderText("e.g. 1/4 W, 32 V")
        self._dev_rating.setToolTip("Listed in the BOM. Drawn on the sheet only where the device's drawn "
                                    "symbol has a {RATING} field.")
        form.addRow("Designation prefix:", self._dev_prefix)
        form.addRow("Value:",              self._dev_value)
        form.addRow("Rating:",             self._dev_rating)
        form.addRow("Voltage rating:",     self._dev_voltage)
        form.addRow("Current rating:",     self._dev_current)
        form.addRow("IP rating:",          self._dev_ip)
        self._dev_no_terminals = QCheckBox("Wires end on its pins without terminals")
        self._dev_no_terminals.setToolTip("Soldered, screwed or PCB pins: its pins do not ask for a Terminal Group "
                                          "(no \"no Terminal Group assigned\" warning). Leave it off for a part "
                                          "whose wires need terminals, e.g. ring terminals on studs.")
        form.addRow("", self._dev_no_terminals)
        self._dev_inner_names = QCheckBox("Show built-in connector pin names")
        self._dev_inner_names.setToolTip("Write each built-in connector pin's name inside the device's box, beside "
                                         "its pin (3V3, IO23, GND …); long names are cut at the box's middle (§172).")
        form.addRow("", self._dev_inner_names)
        return w

    # ── Test contact attrs (§169) ─────────────────────────────────────────────

    def _build_test_contact_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._tc_prefix = QLineEdit()
        self._tc_prefix.setMaxLength(8)
        self._tc_prefix.setPlaceholderText("TC")
        form.addRow("Designation prefix:", self._tc_prefix)
        self._tc_gender = QComboBox()
        for text, key in (("Female", "female"), ("Male", "male"), ("Unspecified (clip, probe)", "unspecified")):
            self._tc_gender.addItem(text, key)
        self._tc_gender.setToolTip("Drawn as a connector's female half-circle or male bar (§171); unspecified: an "
                                   "arrow tip. Only drawn — any contact snaps onto any pin.")
        form.addRow("Gender:", self._tc_gender)
        note = QLabel("A test pin, Faston, alligator clip or banana jack — one contact, no length.\n"
                      "Placed as a set: Dendrite asks how many (TP1.1, TP1.2 …). Each contact is\n"
                      "dragged on its own and snaps onto any pin of any connector; its wire joins\n"
                      "that pin's net. In a harness it is listed in the BOM under Test contacts.")
        note.setStyleSheet("color: gray;")
        form.addRow(note)
        return w

    # ── Busbar attrs (Phase 8c-1, §136) ───────────────────────────────────────

    def _build_busbar_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._bb_holes = QSpinBox()
        self._bb_holes.setRange(1, 60)
        self._bb_stud = QComboBox()
        self._bb_stud.addItems(STUD_SIZES)
        self._bb_current = QDoubleSpinBox()
        self._bb_current.setRange(0, 10000); self._bb_current.setSuffix(" A"); self._bb_current.setDecimals(0)
        self._bb_material = QLineEdit()
        self._bb_material.setPlaceholderText("e.g. Cu, tinned")
        self._bb_xs = QDoubleSpinBox()
        self._bb_xs.setRange(0, 5000); self._bb_xs.setSuffix(" mm²"); self._bb_xs.setDecimals(1)
        # The calculated rating (§137): used when no datasheet rating is entered.
        self._bb_current.setSpecialValueText("— use the calculated rating")
        self._bb_mounting = QComboBox()
        self._bb_mounting.addItem("Open air", "open_air")
        self._bb_mounting.addItem("Enclosed", "enclosed")
        self._bb_factor = QDoubleSpinBox()
        self._bb_factor.setRange(0.1, 1.0); self._bb_factor.setSingleStep(0.05); self._bb_factor.setDecimals(2)
        self._bb_factor.setValue(0.8)
        self._bb_factor.setToolTip("Enclosed: the open-air current × this factor.")
        self._bb_tmax = QDoubleSpinBox()
        self._bb_tmax.setRange(40, 250); self._bb_tmax.setSuffix(" °C"); self._bb_tmax.setDecimals(0)
        self._bb_tmax.setValue(105)
        self._bb_tmax.setToolTip("The bar's highest allowed temperature; the project's ambient "
                                 "temperature is below it.")
        self._bb_calc = QLabel()
        self._bb_calc.setStyleSheet("color: grey;")
        for widget in (self._bb_xs, self._bb_factor, self._bb_tmax):
            widget.valueChanged.connect(self._update_busbar_calc)
        self._bb_mounting.currentIndexChanged.connect(self._update_busbar_calc)
        self._bb_material.textChanged.connect(self._update_busbar_calc)
        note = QLabel("<i>Its holes are its pins (Hole 1, 2 …), made when it is created; each hole's\n"
                      "stud size, position and purpose are set in the Pin Table. A busbar belongs to\n"
                      "a vehicle section. A datasheet rating is used before the calculated one.</i>")
        note.setStyleSheet("color: grey;")
        form.addRow("Number of holes:", self._bb_holes)
        form.addRow("Stud size (new holes):", self._bb_stud)
        form.addRow("Material:", self._bb_material)
        form.addRow("Cross section:", self._bb_xs)
        form.addRow("Mounting:", self._bb_mounting)
        form.addRow("Enclosed factor:", self._bb_factor)
        form.addRow("Max. temperature:", self._bb_tmax)
        form.addRow("", self._bb_calc)
        form.addRow("Current rating (datasheet):", self._bb_current)
        form.addRow("", note)
        self._update_busbar_calc()
        return w

    def _busbar_values(self) -> dict:
        return {
            "num_holes":         self._bb_holes.value(),
            "stud_size":         self._bb_stud.currentText(),
            "current_rating_a":  self._bb_current.value(),
            "material":          self._bb_material.text().strip(),
            "cross_section_mm2": self._bb_xs.value(),
            "mounting":          self._bb_mounting.currentData(),
            "enclosed_factor":   self._bb_factor.value(),
            "max_temperature_c": self._bb_tmax.value(),
        }

    def _update_busbar_calc(self, *_args) -> None:
        from app.database.busbars import calculated_text
        from app.database.connection import db
        ambient = float(db.get_project_setting("ambient_temp_c", 85.0)) if db.is_open else 85.0
        self._bb_factor.setEnabled(self._bb_mounting.currentData() == "enclosed")
        self._bb_calc.setText(calculated_text(self._busbar_values(), ambient))

    # ── Connector attrs ───────────────────────────────────────────────────────

    def _build_connector_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._conn_cavities = QSpinBox()
        self._conn_cavities.setRange(1, 500)
        self._conn_pitch    = QDoubleSpinBox()
        self._conn_pitch.setRange(0, 50); self._conn_pitch.setSuffix(" mm"); self._conn_pitch.setDecimals(2)
        self._conn_ip       = QLineEdit()
        self._conn_ip.setPlaceholderText("e.g. IP67")
        self._conn_gender   = QComboBox()
        self._conn_gender.addItems(["female", "male", "unspecified"])
        self._conn_mating   = QLineEdit()
        self._conn_mating.setPlaceholderText("e.g. push-to-lock, screw")
        note = QLabel(
            "<i>Pin table is set after saving,\nvia the Pin Table button.</i>"
        )
        note.setStyleSheet("color: grey;")
        form.addRow("Number of cavities:", self._conn_cavities)
        form.addRow("Pitch:",              self._conn_pitch)
        form.addRow("Gender:",             self._conn_gender)
        form.addRow("IP rating:",          self._conn_ip)
        form.addRow("Mating system:",      self._conn_mating)
        form.addRow("",                    note)
        # HV connectors (spec §18, §131): shown for Connector (HV) only
        self._hv_box = QGroupBox("HV connector")
        hv_form = QFormLayout(self._hv_box)
        hv_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        from app.database.hv_assembly import HV_FIELDS
        suffix = {"nm": " Nm", "v": " V", "mohm": " MΩ"}
        self._hv_fields: dict[str, QWidget] = {}
        for key, label, kind, _default in HV_FIELDS:
            if isinstance(kind, tuple):
                widget: QWidget = QComboBox()
                widget.addItems(list(kind))              # type: ignore[attr-defined]
            elif kind == "bool":
                widget = QCheckBox()
            elif kind == "text":
                widget = QLineEdit()
                widget.setPlaceholderText("e.g. crimp tool, torque wrench")   # type: ignore[attr-defined]
            else:
                widget = QDoubleSpinBox()
                widget.setRange(0, 100000)               # type: ignore[attr-defined]
                widget.setDecimals(1)                    # type: ignore[attr-defined]
                widget.setSuffix(suffix.get(str(kind), ""))   # type: ignore[attr-defined]
            self._hv_fields[key] = widget
            hv_form.addRow(f"{label}:", widget)
        self._set_hv_values({})
        hv_note = QLabel("<i>Its parts are listed on its page → Assembly.</i>")
        hv_note.setStyleSheet("color: grey;")
        hv_form.addRow("", hv_note)
        form.addRow(self._hv_box)
        return w

    def _set_hv_values(self, attrs: dict) -> None:
        from app.database.hv_assembly import HV_FIELDS
        for key, _label, _kind, default in HV_FIELDS:
            widget, value = self._hv_fields[key], attrs.get(key, default)
            if isinstance(widget, QComboBox):
                widget.setCurrentText(str(value))
            elif isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, QLineEdit):
                widget.setText(str(value or ""))
            elif isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value or 0))

    def _hv_values(self) -> dict:
        out: dict = {}
        for key, widget in self._hv_fields.items():
            if isinstance(widget, QComboBox):
                out[key] = widget.currentText()
            elif isinstance(widget, QCheckBox):
                out[key] = widget.isChecked()
            elif isinstance(widget, QLineEdit):
                out[key] = widget.text().strip()
            elif isinstance(widget, QDoubleSpinBox):
                out[key] = widget.value()
        return out

    # ── Wire attrs ────────────────────────────────────────────────────────────

    def _build_wire_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._wire_xs       = QDoubleSpinBox()
        self._wire_xs.setRange(0.01, 240); self._wire_xs.setSuffix(" mm²"); self._wire_xs.setDecimals(2)
        self._wire_insul    = QLineEdit()
        self._wire_insul.setPlaceholderText("e.g. PVC, XLPE, PTFE")
        self._wire_vrating  = QDoubleSpinBox()
        self._wire_vrating.setRange(0, 5000); self._wire_vrating.setSuffix(" V"); self._wire_vrating.setDecimals(0)
        self._wire_temp     = QDoubleSpinBox()
        self._wire_temp.setRange(-40, 260); self._wire_temp.setSuffix(" °C"); self._wire_temp.setDecimals(0)
        self._wire_od       = QDoubleSpinBox()
        self._wire_od.setRange(0, 50); self._wire_od.setSuffix(" mm"); self._wire_od.setDecimals(2)
        self._wire_color    = QLineEdit()
        self._wire_color.setPlaceholderText("e.g. BK, RD, BU/WH (Level 1 storage)")

        form.addRow("Cross section:",      self._wire_xs)
        form.addRow("Insulation:",         self._wire_insul)
        form.addRow("Voltage rating:",     self._wire_vrating)
        form.addRow("Temp. rating:",       self._wire_temp)
        form.addRow("Outer diameter:",     self._wire_od)
        form.addRow("Color code:",         self._wire_color)
        return w

    # ── Splice attrs ──────────────────────────────────────────────────────────

    def _build_splice_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._spl_max_xs    = QDoubleSpinBox()
        self._spl_max_xs.setRange(0, 500); self._spl_max_xs.setSuffix(" mm²"); self._spl_max_xs.setDecimals(1)
        self._spl_max_ports = QSpinBox()
        self._spl_max_ports.setRange(2, 20)
        self._spl_waterproof = QCheckBox("Waterproof")

        form.addRow("Max total cross section:", self._spl_max_xs)
        form.addRow("Max port count:",          self._spl_max_ports)
        form.addRow("",                         self._spl_waterproof)
        return w

    # ── Terminal attrs ────────────────────────────────────────────────────────

    def _build_terminal_attrs(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._term_min_xs   = QDoubleSpinBox()
        self._term_min_xs.setRange(0.01, 240); self._term_min_xs.setSuffix(" mm²"); self._term_min_xs.setDecimals(2)
        self._term_max_xs   = QDoubleSpinBox()
        self._term_max_xs.setRange(0.01, 240); self._term_max_xs.setSuffix(" mm²"); self._term_max_xs.setDecimals(2)
        self._term_crimp_tool = QLineEdit()
        self._term_crimp_h  = QDoubleSpinBox()
        self._term_crimp_h.setRange(0, 10); self._term_crimp_h.setSuffix(" mm"); self._term_crimp_h.setDecimals(2)
        self._term_seal_req = QCheckBox("Seal required")
        self._term_extract  = QLineEdit()
        self._term_inner_d  = QDoubleSpinBox()
        self._term_inner_d.setRange(0, 50); self._term_inner_d.setSuffix(" mm"); self._term_inner_d.setDecimals(1)
        self._term_inner_d_row_label = QLabel("Inner diameter (ring):")

        form.addRow("Min cross section:",  self._term_min_xs)
        form.addRow("Max cross section:",  self._term_max_xs)
        form.addRow("Crimp tool ref:",     self._term_crimp_tool)
        form.addRow("Crimp height:",       self._term_crimp_h)
        form.addRow("Extraction tool:",    self._term_extract)
        form.addRow("",                    self._term_seal_req)
        form.addRow(self._term_inner_d_row_label, self._term_inner_d)
        return w

    # ── Type-switch logic ─────────────────────────────────────────────────────

    _TYPE_TO_PAGE = {
        CTYPE_DEVICE:    0,
        CTYPE_CONNECTOR: 1,
        CTYPE_WIRE:      2,
        CTYPE_SPLICE:    3,
        CTYPE_TERMINAL:  4,
        acc.CTYPE_ACCESSORY: 5,
        cm.CTYPE_CABLE: 6,
        CTYPE_BUSBAR: 7,
        CTYPE_TEST_CONTACT: 8,
    }

    def _on_type_changed(self, _index: int) -> None:
        data = self._type_combo.currentData()
        if not data:
            return
        ctype, sub = data
        page = self._TYPE_TO_PAGE.get(ctype, 0)
        self._attr_stack.setCurrentIndex(page)
        self._hv_box.setVisible(ctype == CTYPE_CONNECTOR and sub == "hv_connector")
        if ctype == acc.CTYPE_ACCESSORY:
            self._build_accessory_fields(sub)
        if ctype == cm.CTYPE_CABLE:
            self._build_cable_fields(sub)

        # Show/hide ring terminal inner diameter row
        if ctype == CTYPE_TERMINAL:
            is_ring = (sub == SUB_TERMINAL_RING)
            self._term_inner_d.setVisible(is_ring)
            self._term_inner_d_row_label.setVisible(is_ring)

    # ── Accessory attrs (fields depend on the sub-type, app/models/accessory) ──

    def _build_accessory_fields(self, sub: str | None, values: dict | None = None) -> None:
        if sub == self._acc_sub and values is None:
            return
        while self._acc_form.rowCount():
            self._acc_form.removeRow(0)
        self._acc_fields = {}
        self._acc_sub = sub
        values = values if values is not None else acc.default_attributes(sub)
        for key, label, kind, default in acc.FIELDS.get(sub or "", []):
            value = values.get(key, default)
            if isinstance(kind, tuple):
                w: QWidget = QComboBox()
                w.addItems(list(kind))           # type: ignore[attr-defined]
                w.setCurrentText(str(value))     # type: ignore[attr-defined]
            elif kind == "text":
                w = QLineEdit(str(value or ""))
            else:
                w = QDoubleSpinBox()
                w.setRange(0, 100000 if kind == "mm" else 1000)   # type: ignore[attr-defined]
                w.setDecimals(2 if kind == "mm" else 1)           # type: ignore[attr-defined]
                w.setSuffix({"mm": " mm", "pct": " %", "deg": " °"}[kind])   # type: ignore[attr-defined]
                try:
                    w.setValue(float(value or 0))   # type: ignore[attr-defined]
                except (TypeError, ValueError):
                    w.setValue(0.0)                 # type: ignore[attr-defined]
            self._acc_form.addRow(f"{label}:", w)
            self._acc_fields[key] = w
        if sub in acc.SPLITTER_TYPES:
            note = QLabel("One component per configuration: put the port sizes in the part\n"
                          "number, e.g. SPL-Y-16-16-20.")
            note.setStyleSheet("color: grey;")
            self._acc_form.addRow(note)

    def _accessory_values(self) -> dict:
        out: dict = {}
        for key, w in self._acc_fields.items():
            if isinstance(w, QComboBox):
                out[key] = w.currentText()
            elif isinstance(w, QLineEdit):
                out[key] = w.text().strip()
            elif isinstance(w, QDoubleSpinBox):
                out[key] = w.value()
        return out

    # ── Cable attrs (Phase 8a): conductors, construction; HV extras ───────────

    def _build_cable_attrs(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        cond = QFormLayout()
        self._cable_count = QSpinBox()
        self._cable_count.setRange(1, 64)
        self._cable_count.valueChanged.connect(self._resize_conductors)
        cond.addRow("Conductors:", self._cable_count)
        outer.addLayout(cond)
        self._cable_table = QTableWidget(0, 3)
        self._cable_table.setHorizontalHeaderLabels(["No.", "Colour", "Cross section (mm²)"])
        self._cable_table.verticalHeader().setVisible(False)
        self._cable_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._cable_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._cable_table.setMinimumHeight(130)
        outer.addWidget(self._cable_table)
        holder = QWidget()
        self._cable_form = QFormLayout(holder)
        self._cable_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        scroll = QScrollArea()
        scroll.setWidget(holder)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(220)
        outer.addWidget(scroll)
        note = QLabel("Wires on a sheet become its conductors: select them → right-click →\n"
                      "Assign to Cable…  Each conductor's core (CORE-{mm²}mm²-{colour}) is made\n"
                      "in the library the first time it is used.")
        note.setStyleSheet("color: grey;")
        outer.addWidget(note)
        self._cable_fields: dict[str, QWidget] = {}
        self._cable_sub: object = object()       # nothing built yet
        return page

    def _resize_conductors(self, count: int, rows: list[dict] | None = None) -> None:
        table = self._cable_table
        old = self._conductor_values() if rows is None else rows
        table.setRowCount(count)
        for i in range(count):
            data = old[i] if i < len(old) else cm.default_conductors(i + 1)[i]
            no = QTableWidgetItem(str(i + 1))
            no.setFlags(no.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(i, 0, no)
            table.setItem(i, 1, QTableWidgetItem(str(data.get("colour", ""))))
            xs = data.get("cross_section_mm2") or (old[-1].get("cross_section_mm2") if old else 0.5)
            table.setItem(i, 2, QTableWidgetItem(f"{float(xs or 0.5):g}"))

    def _conductor_values(self) -> list[dict]:
        table = self._cable_table
        out = []
        for i in range(table.rowCount()):
            colour = table.item(i, 1)
            xs = table.item(i, 2)
            try:
                value = float((xs.text() if xs else "0").replace(",", "."))
            except ValueError:
                value = 0.0
            out.append({"no": i + 1, "colour": colour.text().strip() if colour else "",
                        "cross_section_mm2": value})
        return out

    def _build_cable_fields(self, sub: str | None, values: dict | None = None) -> None:
        if sub == self._cable_sub and values is None:
            return
        values = values if values is not None else cm.default_attributes(sub)
        while self._cable_form.rowCount():
            self._cable_form.removeRow(0)
        self._cable_fields = {}
        self._cable_sub = sub
        suffix = {"mm": " mm", "c": " °C", "v": " V", "a": " A", "ka": " kA", "pct": " %",
                  "mohm": " mΩ/m", "pf": " pF/m", "uh": " µH/m"}
        for key, label, kind, default in cm.fields(sub):
            value = values.get(key, default)
            if isinstance(kind, tuple):
                w: QWidget = QComboBox()
                w.addItems(list(kind))                    # type: ignore[attr-defined]
                w.setCurrentText(str(value))              # type: ignore[attr-defined]
            elif kind == "text":
                w = QLineEdit(str(value or ""))
            elif kind == "bool":
                w = QCheckBox()
                w.setChecked(bool(value))                 # type: ignore[attr-defined]
            else:
                w = QDoubleSpinBox()
                w.setRange(-60 if kind == "c" else 0, 100000)   # type: ignore[attr-defined]
                w.setDecimals(2)                          # type: ignore[attr-defined]
                w.setSuffix(suffix.get(kind, ""))         # type: ignore[attr-defined]
                try:
                    w.setValue(float(value or 0))         # type: ignore[attr-defined]
                except (TypeError, ValueError):
                    w.setValue(0.0)                       # type: ignore[attr-defined]
            self._cable_form.addRow(f"{label}:", w)
            self._cable_fields[key] = w
        rows = cm.conductors(values)
        self._cable_count.blockSignals(True)
        self._cable_count.setValue(max(1, len(rows)))
        self._cable_count.blockSignals(False)
        self._resize_conductors(max(1, len(rows)), rows)

    def _cable_values(self) -> dict:
        out: dict = {}
        for key, w in self._cable_fields.items():
            if isinstance(w, QComboBox):
                out[key] = w.currentText()
            elif isinstance(w, QLineEdit):
                out[key] = w.text().strip()
            elif isinstance(w, QCheckBox):
                out[key] = w.isChecked()
            elif isinstance(w, QDoubleSpinBox):
                out[key] = w.value()
        out["conductors"] = self._conductor_values()
        return out

    # ── Populate for editing ──────────────────────────────────────────────────

    def _populate(self) -> None:
        c = self._component

        # Select correct type in combo
        for i in range(self._type_combo.count()):
            if self._type_combo.itemData(i) == (c.component_type, c.sub_type):
                self._type_combo.setCurrentIndex(i)
                break

        self._name_edit.setText(c.name)
        self._mfr_edit.setText(c.manufacturer)
        self._pn_edit.setText(c.part_number)
        self._ipn_edit.setText(c.internal_part_number)
        self._desc_edit.setText(c.description)
        self._ds_edit.setText(str(c.attributes.get("datasheet", "") or ""))

        a = c.attributes

        if c.component_type == acc.CTYPE_ACCESSORY:
            self._build_accessory_fields(c.sub_type, {**acc.default_attributes(c.sub_type), **a})
        if c.component_type == cm.CTYPE_CABLE:
            self._build_cable_fields(c.sub_type, {**cm.default_attributes(c.sub_type), **a})

        if c.component_type == CTYPE_DEVICE:
            self._dev_prefix.setText(a.get("designation_prefix", ""))
            self._dev_value.setText(str(a.get("value", "") or ""))
            self._dev_rating.setText(str(a.get("rating", "") or ""))
            self._dev_voltage.setValue(float(a.get("voltage_rating_v", 12)))
            self._dev_current.setValue(float(a.get("current_rating_a", 0)))
            self._dev_ip.setText(a.get("ip_rating", ""))
            self._dev_no_terminals.setChecked(bool(a.get("no_terminals", False)))
            self._dev_inner_names.setChecked(bool(a.get("show_builtin_pin_names", False)))

        elif c.component_type == CTYPE_CONNECTOR:
            self._conn_cavities.setValue(int(a.get("num_cavities", 1)))
            self._conn_pitch.setValue(float(a.get("pitch_mm", 0)))
            self._conn_ip.setText(a.get("ip_rating", ""))
            # A connector made without a gender (Claude Code's not_given) shows none, not "female" (§173).
            idx = self._conn_gender.findText(a.get("gender") or "unspecified")
            if idx >= 0:
                self._conn_gender.setCurrentIndex(idx)
            self._conn_mating.setText(a.get("mating_system", ""))
            self._set_hv_values(a)

        elif c.component_type == CTYPE_WIRE:
            self._wire_xs.setValue(float(a.get("cross_section_mm2", 1.5)))
            self._wire_insul.setText(a.get("insulation_material", ""))
            self._wire_vrating.setValue(float(a.get("voltage_rating_v", 60)))
            self._wire_temp.setValue(float(a.get("temperature_rating_c", 85)))
            self._wire_od.setValue(float(a.get("outer_diameter_mm", 0)))
            self._wire_color.setText(a.get("color", ""))

        elif c.component_type == CTYPE_BUSBAR:
            self._bb_holes.setValue(int(a.get("num_holes", 4)))
            self._bb_stud.setCurrentText(str(a.get("stud_size", "M8")))
            self._bb_current.setValue(float(a.get("current_rating_a", 0) or 0))
            self._bb_material.setText(str(a.get("material", "")))
            self._bb_xs.setValue(float(a.get("cross_section_mm2", 0) or 0))
            self._bb_mounting.setCurrentIndex(max(self._bb_mounting.findData(a.get("mounting", "open_air")), 0))
            self._bb_factor.setValue(float(a.get("enclosed_factor", 0.8) or 0.8))
            self._bb_tmax.setValue(float(a.get("max_temperature_c", 105.0) or 105.0))
            self._update_busbar_calc()

        elif c.component_type == CTYPE_TEST_CONTACT:
            self._tc_prefix.setText(str(a.get("designation_prefix", "")))
            self._tc_gender.setCurrentIndex(max(self._tc_gender.findData(a.get("gender", "unspecified")), 0))

        elif c.component_type == CTYPE_SPLICE:
            self._spl_max_xs.setValue(float(a.get("max_total_cross_section_mm2", 25)))
            self._spl_max_ports.setValue(int(a.get("max_port_count", 5)))
            self._spl_waterproof.setChecked(bool(a.get("waterproof", False)))

        elif c.component_type == CTYPE_TERMINAL:
            self._term_min_xs.setValue(float(a.get("min_cross_section_mm2", 0.35)))
            self._term_max_xs.setValue(float(a.get("max_cross_section_mm2", 1.5)))
            self._term_crimp_tool.setText(a.get("crimp_tool_ref", ""))
            self._term_crimp_h.setValue(float(a.get("crimp_height_mm", 0)))
            self._term_seal_req.setChecked(bool(a.get("seal_required", False)))
            self._term_extract.setText(a.get("extraction_tool_ref", ""))
            self._term_inner_d.setValue(float(a.get("inner_diameter_mm", 4.0)))

    # ── Collect + validate ────────────────────────────────────────────────────

    def _accept(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Required", "Component name is required.")
            self._name_edit.setFocus()
            return

        data = self._type_combo.currentData()
        if not data:
            return
        ctype, sub = data

        # Check name uniqueness
        if component_name_exists(name, exclude_id=self._component.id):
            QMessageBox.warning(
                self, "Duplicate Name",
                f"A component named '{name}' already exists.\nChoose a unique name."
            )
            self._name_edit.setFocus()
            return

        ipn = self._ipn_edit.text().strip()
        from app.database.component_queries import internal_part_number_owner
        owner = internal_part_number_owner(ipn, self._component.id or None)
        if owner is not None:
            QMessageBox.warning(
                self, "Internal Part Number Taken",
                f"The internal part number {ipn} is already used by {owner}.\nChoose another, or leave it empty."
            )
            self._ipn_edit.setFocus()
            return

        c = self._component
        c.internal_part_number = ipn
        c.name             = name
        c.component_type   = ctype
        c.sub_type         = sub
        c.manufacturer     = self._mfr_edit.text().strip()
        c.part_number      = self._pn_edit.text().strip()
        c.description      = self._desc_edit.text().strip()

        # Collect type-specific attributes
        if ctype == acc.CTYPE_ACCESSORY:
            c.attributes = self._accessory_values()
        elif ctype == cm.CTYPE_CABLE:
            values = self._cable_values()
            if any(r["cross_section_mm2"] <= 0 for r in values["conductors"]):
                QMessageBox.warning(self, "Conductors", "Give every conductor a cross section.")
                return
            c.attributes = values
        elif ctype == CTYPE_DEVICE:
            # Merged, never replaced: a device's built-in connectors and attached cables (§141), its pin
            # sides and the like are set elsewhere — replacing the attributes deleted them (found 2026-11-18).
            c.attributes = {**c.attributes,
                "designation_prefix": self._dev_prefix.text().strip(),
                "value":              self._dev_value.text().strip(),    # §175
                "rating":             self._dev_rating.text().strip(),
                "voltage_rating_v":   self._dev_voltage.value(),
                "current_rating_a":   self._dev_current.value(),
                "ip_rating":          self._dev_ip.text().strip(),
                "no_terminals":       self._dev_no_terminals.isChecked(),   # §170
                "show_builtin_pin_names": self._dev_inner_names.isChecked(),   # §172
            }
        elif ctype == CTYPE_CONNECTOR:
            c.attributes = {**c.attributes,
                "num_cavities":  self._conn_cavities.value(),
                "pitch_mm":      self._conn_pitch.value(),
                "gender":        self._conn_gender.currentText(),
                "ip_rating":     self._conn_ip.text().strip(),
                "mating_system": self._conn_mating.text().strip(),
            }
            if sub == "hv_connector":
                c.attributes.update(self._hv_values())
        elif ctype == CTYPE_WIRE:
            c.attributes = {**c.attributes,
                "cross_section_mm2":    self._wire_xs.value(),
                "insulation_material":  self._wire_insul.text().strip(),
                "voltage_rating_v":     self._wire_vrating.value(),
                "temperature_rating_c": self._wire_temp.value(),
                "outer_diameter_mm":    self._wire_od.value(),
                "color":                self._wire_color.text().strip(),
            }
        elif ctype == CTYPE_BUSBAR:
            c.attributes = {**c.attributes, **self._busbar_values()}
        elif ctype == CTYPE_TEST_CONTACT:
            c.attributes = {**c.attributes, "designation_prefix": self._tc_prefix.text().strip() or "TC",
                            "gender": self._tc_gender.currentData() or "unspecified"}
        elif ctype == CTYPE_SPLICE:
            c.attributes = {**c.attributes,
                "max_total_cross_section_mm2": self._spl_max_xs.value(),
                "max_port_count":              self._spl_max_ports.value(),
                "waterproof":                  self._spl_waterproof.isChecked(),
            }
        elif ctype == CTYPE_TERMINAL:
            c.attributes = {**c.attributes,
                "min_cross_section_mm2": self._term_min_xs.value(),
                "max_cross_section_mm2": self._term_max_xs.value(),
                "crimp_tool_ref":        self._term_crimp_tool.text().strip(),
                "crimp_height_mm":       self._term_crimp_h.value(),
                "seal_required":         self._term_seal_req.isChecked(),
                "extraction_tool_ref":   self._term_extract.text().strip(),
                "inner_diameter_mm":     self._term_inner_d.value(),
            }

        datasheet = self._ds_edit.text().strip()      # kept beside the type's own attributes (§155)
        if datasheet:
            c.attributes["datasheet"] = datasheet
        else:
            c.attributes.pop("datasheet", None)

        # Save to DB
        if self._editing:
            update_component(c)
        else:
            create_component(c)
            # Auto-generate pins for connectors
            if ctype == CTYPE_CONNECTOR:
                from app.database.component_queries import generate_connector_pins
                generate_connector_pins(c.id, c.attributes.get("num_cavities", 1))
            elif ctype == CTYPE_TEST_CONTACT:           # one contact (§169)
                from app.database.component_queries import generate_connector_pins
                generate_connector_pins(c.id, 1)
            elif ctype == CTYPE_BUSBAR:
                from app.database.component_queries import generate_busbar_holes
                generate_busbar_holes(c.id, c.attributes.get("num_holes", 4), c.attributes.get("stud_size", "M8"))

        self.accept()
