# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Component Detail Panel.
Right side of the Database Editor — shows all fields for the selected component,
plus its pin table and its views from a STEP model (Phase 11e, design log §163).
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea,
    QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)

from app.database.component_queries import get_component, get_pins
from app.models.component import (
    CTYPE_CONNECTOR, CTYPE_DEVICE, CTYPE_SPLICE, CTYPE_TERMINAL, CTYPE_TEST_CONTACT,
    CTYPE_WIRE, Component,
)

# Sentinel used by context menu
_REQUEST_PIN_TABLE = "__pin_table__"


class ComponentDetailPanel(QWidget):
    """
    Displays the selected component's detail.
    Emits signals when sub-dialogs are requested.
    """

    edit_requested      = Signal(int)   # component_id
    pin_table_requested = Signal(int)   # component_id
    views_requested     = Signal(int, str)   # component_id, "import" | "edit" | "rename" | "delete" | "copy" (§163)
    layout_changed      = Signal(int)   # component_id: its symbol layout was chosen (§129)
    symbol_requested    = Signal(int, str)   # component_id, "choose" | "pins" | "draw" | "edit" (§163)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._component_id: int | None = None
        self._build_ui()
        self._show_empty()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self._stack = QStackedWidget()

        # Page 0 — empty state
        empty = QLabel("Select a component from the list\nto view its details.")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setStyleSheet("color: grey; font-style: italic;")
        self._stack.addWidget(empty)

        # Page 1 — component detail
        self._detail_widget = self._build_detail_widget()
        self._stack.addWidget(self._detail_widget)

        layout.addWidget(self._stack)

    def _build_detail_widget(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        # Header row
        header = QHBoxLayout()
        self._icon_label = QLabel()
        self._icon_label.setStyleSheet("font-size: 22px;")
        self._type_label = QLabel()
        self._type_label.setStyleSheet("color: grey;")
        header.addWidget(self._icon_label)
        header.addWidget(self._type_label)
        header.addStretch()
        self._edit_btn = QPushButton("Edit…")
        self._edit_btn.clicked.connect(self._on_edit)
        header.addWidget(self._edit_btn)
        layout.addLayout(header)

        self._name_label = QLabel()
        self._name_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout.addWidget(self._name_label)

        # Where its texts go on the sheets (design log §129)
        self._layout_row = QWidget()
        row = QHBoxLayout(self._layout_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("Symbol layout:"))
        self._layout_combo = QComboBox()
        self._layout_combo.setToolTip("Where this component's texts go on the sheets. "
                                      "Layouts are made in the Symbol Layouts tab.")
        self._layout_combo.activated.connect(self._on_layout_chosen)
        row.addWidget(self._layout_combo)
        row.addStretch()
        layout.addWidget(self._layout_row)

        # A device's symbol on logical sheets: the box, or a drawn symbol (design log §163)
        self._symbol_row = QWidget()
        srow = QHBoxLayout(self._symbol_row)
        srow.setContentsMargins(0, 0, 0, 0)
        srow.addWidget(QLabel("Symbol:"))
        self._symbol_combo = QComboBox()
        self._symbol_combo.setMinimumWidth(220)
        self._symbol_combo.setToolTip("How this device is drawn on logical sheets: the generated box, or a drawn "
                                      "symbol from Library → Symbols…. Every pin needs a place on the symbol.")
        self._symbol_combo.activated.connect(lambda _i: self._symbol_action("choose"))
        srow.addWidget(self._symbol_combo)
        self._symbol_pins_btn = QPushButton("Pins…")
        self._symbol_pins_btn.setToolTip("Which pin of the part sits on which pin of the symbol")
        self._symbol_pins_btn.clicked.connect(lambda: self._symbol_action("pins"))
        srow.addWidget(self._symbol_pins_btn)
        self._symbol_edit_btn = QPushButton("Edit…")
        self._symbol_edit_btn.setToolTip("Open the symbol in the editor, with this part's checklist")
        self._symbol_edit_btn.clicked.connect(lambda: self._symbol_action("edit"))
        srow.addWidget(self._symbol_edit_btn)
        self._symbol_draw_btn = QPushButton("Draw…")
        self._symbol_draw_btn.setToolTip("A new symbol for this part, starting from a box with its pins "
                                         "and built-in connectors")
        self._symbol_draw_btn.clicked.connect(lambda: self._symbol_action("draw"))
        srow.addWidget(self._symbol_draw_btn)
        self._symbol_note = QLabel("")
        self._symbol_note.setStyleSheet("color: #B91C1C;")
        srow.addWidget(self._symbol_note)
        srow.addStretch()
        layout.addWidget(self._symbol_row)

        # Tabs
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_info_tab(),    "Info")
        self._tabs.addTab(self._build_pins_tab(),    "Pins")
        self._tabs.addTab(self._build_views_tab(),   "Views")          # connectors and devices (§163)
        self._tabs.addTab(self._build_assembly_tab(), "Assembly")     # HV connectors only (§131)
        self._tabs.addTab(self._build_mating_tab(), "Mating")         # connectors only (§137)
        self._tabs.addTab(self._build_parts_tab(), "Parts")           # devices, cable / device assemblies (§141)
        layout.addWidget(self._tabs)

        return w

    # ── Info tab ──────────────────────────────────────────────────────────────

    def _build_info_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self._info_form = QFormLayout(inner)
        self._info_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        scroll.setWidget(inner)
        return scroll

    def _populate_info(self, comp: Component) -> None:
        form = self._info_form
        # Clear existing rows
        while form.rowCount():
            form.removeRow(0)

        def row(label: str, value: str) -> None:
            if value:
                form.addRow(f"<b>{label}:</b>" if label else "", QLabel(value))

        row("Manufacturer", comp.manufacturer)
        row("Part number",  comp.part_number)
        row("Internal part number", comp.internal_part_number)
        row("Description",  comp.description)
        datasheet = str((comp.attributes or {}).get("datasheet", "") or "").strip()
        if datasheet:                                    # a link to open it (§155)
            from html import escape

            from PySide6.QtCore import QUrl
            url = datasheet if "://" in datasheet else QUrl.fromLocalFile(datasheet).toString()
            link = QLabel(f'<a href="{escape(url, quote=True)}">{escape(datasheet)}</a>')
            link.setOpenExternalLinks(True)
            link.setToolTip("Open the datasheet")
            link.setWordWrap(True)
            form.addRow("<b>Datasheet:</b>", link)

        a = comp.attributes
        if not a:
            return

        form.addRow(QLabel(""))  # spacer

        if comp.component_type == CTYPE_DEVICE:
            row("Designation prefix", a.get("designation_prefix", ""))
            row("Voltage rating",     f"{a.get('voltage_rating_v', '')} V")
            row("Current rating",     f"{a.get('current_rating_a', '')} A")
            row("IP rating",          a.get("ip_rating", ""))

        elif comp.component_type == CTYPE_CONNECTOR:
            row("Cavities",     str(a.get("num_cavities", "")))
            row("Pitch",        f"{a.get('pitch_mm', '')} mm" if a.get("pitch_mm") else "")
            row("Gender",       a.get("gender", ""))
            row("IP rating",    a.get("ip_rating", ""))
            row("Mating system", a.get("mating_system", ""))     # information only (§137)

        elif comp.component_type == "busbar":            # §136–137
            from app.database import busbars as bbq
            from app.database.wire_type_queries import get_ambient_temp_c
            row("Holes",         str(a.get("num_holes", "")))
            row("Material",      str(a.get("material", "")))
            row("Cross section", f"{a.get('cross_section_mm2', '')} mm²" if a.get("cross_section_mm2") else "")
            row("Mounting",      bbq.MOUNTINGS.get(str(a.get("mounting") or "open_air"), ""))
            row("Max. temperature", f"{a.get('max_temperature_c', 105):g} °C")
            rating, calculated = bbq.rating_of(a)
            row("Current rating", (f"{rating:g} A" + (" (calculated)" if calculated else " (datasheet)"))
                if rating else "—")
            row("", bbq.calculated_text(a, get_ambient_temp_c()))

        elif comp.component_type == CTYPE_WIRE:
            row("Cross section",   f"{a.get('cross_section_mm2', '')} mm²")
            row("Insulation",      a.get("insulation_material", ""))
            row("Voltage rating",  f"{a.get('voltage_rating_v', '')} V")
            row("Temp. rating",    f"{a.get('temperature_rating_c', '')} °C")
            row("Outer diameter",  f"{a.get('outer_diameter_mm', '')} mm" if a.get("outer_diameter_mm") else "")
            row("Color",           a.get("color", ""))

        elif comp.component_type == CTYPE_SPLICE:
            row("Max cross section", f"{a.get('max_total_cross_section_mm2', '')} mm²")
            row("Max ports",         str(a.get("max_port_count", "")))
            row("Waterproof",        "Yes" if a.get("waterproof") else "No")

        elif comp.component_type == CTYPE_TERMINAL:
            row("Min cross section", f"{a.get('min_cross_section_mm2', '')} mm²")
            row("Max cross section", f"{a.get('max_cross_section_mm2', '')} mm²")
            row("Crimp tool",        a.get("crimp_tool_ref", ""))
            row("Crimp height",      f"{a.get('crimp_height_mm', '')} mm" if a.get("crimp_height_mm") else "")
            row("Extraction tool",   a.get("extraction_tool_ref", ""))
            row("Seal required",     "Yes" if a.get("seal_required") else "No")
            if "inner_diameter_mm" in a:
                row("Inner diameter", f"{a['inner_diameter_mm']} mm")

        elif comp.component_type == "cable":
            from app.models import cable as cm
            conductors = cm.conductors(a)
            row("Conductors", "\n".join(cm.conductor_text(c) for c in conductors))
            row("Twisted pairs", "Yes" if a.get("twisted_pairs") else "")
            row("Outer diameter", f"{a.get('outer_diameter_mm', '')} mm" if a.get("outer_diameter_mm") else "")
            row("Shield", a.get("shield", "") if a.get("shield") not in (None, "", "none") else "")
            row("Jacket", " ".join(str(a.get(k) or "") for k in ("jacket_material", "jacket_colour")).strip())
            if cm.is_hv(comp.sub_type):
                row("HV safety class", str(a.get("hv_safety_class", "")))
                row("Nominal voltage", f"{a.get('nominal_voltage_v', '')} V" if a.get("nominal_voltage_v") else "")
                row("Outer shield", str(a.get("outer_shield", "")))

    # ── Pins tab ──────────────────────────────────────────────────────────────

    def _build_pins_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        btn_row = QHBoxLayout()
        self._edit_pins_btn = QPushButton("Edit Pin Table…")
        self._edit_pins_btn.clicked.connect(self._on_edit_pins)
        btn_row.addWidget(self._edit_pins_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self._pin_list = QListWidget()
        self._pin_list.setAlternatingRowColors(True)
        layout.addWidget(self._pin_list)
        return w

    def _populate_pins(self, component_id: int) -> None:
        self._pin_list.clear()
        pins = get_pins(component_id)
        for pin in pins:
            parts = [f"[{pin.pin_number}]"]
            if pin.pin_name:
                parts.append(pin.pin_name)
            if pin.gender != "unspecified":
                parts.append(f"({pin.gender})")
            if pin.pin_type != "signal":
                parts.append(f"— {pin.pin_type}")
            self._pin_list.addItem("  ".join(parts))

        count_label = f"{len(pins)} pin{'s' if len(pins) != 1 else ''}"
        self._tabs.setTabText(1, f"Pins  ({count_label})")

    # ── Views tab (Phase 11e, design log §163) ──────────────────────────────

    def _build_views_tab(self) -> QWidget:
        w = QWidget()
        self._views_tab = w
        layout = QVBoxLayout(w)
        btn_row = QHBoxLayout()
        self._import_views_btn = QPushButton("Import from STEP…")
        self._import_views_btn.setToolTip("Draw the manufacturer's 3D model flat from six directions and "
                                          "name the pictures: Top, Pin side …")
        self._import_views_btn.clicked.connect(lambda: self._views_action("import"))
        self._edit_view_btn = QPushButton("Edit…")
        self._edit_view_btn.setToolTip("Correct the view's lines in the editor; a top view: where its segment ends")
        self._edit_view_btn.clicked.connect(lambda: self._views_action("edit"))
        self._rename_view_btn = QPushButton("Rename…")
        self._rename_view_btn.clicked.connect(lambda: self._views_action("rename"))
        self._delete_view_btn = QPushButton("Delete")
        self._delete_view_btn.clicked.connect(lambda: self._views_action("delete"))
        self._copy_views_btn = QPushButton("Copy Views from…")
        self._copy_views_btn.setToolTip("Take another part's views and 3D model — the same housing "
                                        "under another part number.")
        self._copy_views_btn.clicked.connect(lambda: self._views_action("copy"))
        for b in (self._import_views_btn, self._edit_view_btn, self._rename_view_btn, self._delete_view_btn,
                  self._copy_views_btn):
            btn_row.addWidget(b)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self._view_list = QListWidget()
        self._view_list.setViewMode(QListWidget.ViewMode.IconMode)
        self._view_list.setIconSize(QSize(150, 150))
        self._view_list.setGridSize(QSize(180, 200))
        self._view_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._view_list.setMovement(QListWidget.Movement.Static)
        self._view_list.setWordWrap(True)
        self._view_list.currentItemChanged.connect(lambda *_: self._update_view_buttons())
        self._view_list.itemDoubleClicked.connect(lambda _i: self._views_action("edit"))
        layout.addWidget(self._view_list, 1)

        self._views_note = QLabel("")
        self._views_note.setWordWrap(True)
        self._views_note.setStyleSheet("color: grey;")
        layout.addWidget(self._views_note)
        return w

    def _populate_views(self, comp: Component) -> None:
        from PySide6.QtGui import QIcon, QPixmap

        from app.canvas.view_drawing import view_image
        from app.database import part_views as pv
        self._view_list.clear()
        able = comp.component_type in (CTYPE_CONNECTOR, CTYPE_DEVICE)
        index = self._tabs.indexOf(self._views_tab)
        self._tabs.setTabVisible(index, able)
        if not able:
            return
        found = pv.views(comp.id)
        for v in found:
            item = QListWidgetItem(QIcon(QPixmap.fromImage(view_image(v.lines, v.w, v.h, 150))),
                                   f"{v.label}\n{v.w:.1f} × {v.h:.1f} mm")
            item.setData(Qt.ItemDataRole.UserRole, v.name)
            item.setToolTip(f"{v.label} — from {v.source}" if v.source else v.label)
            self._view_list.addItem(item)
        model = pv.model(comp.id)
        from app.cad.view_geometry import NAMES
        need = " and ".join(NAMES[n] for n in pv.required(comp.component_type))
        if found:
            note = (f"3D model: {model.triangle_count:,} triangles, from {model.source}. " if model else "")
            self._views_note.setText(note + "The views are fixed pictures at real size; on a harness sheet "
                                     "the top view is shown on the part's block.")
        else:
            self._views_note.setText(f"No views yet. Import the manufacturer's STEP model ({need} needed), "
                                     "or copy the views of a part with the same housing.")
        self._tabs.setTabText(index, f"Views  ({len(found)})" if found else "Views")
        self._update_view_buttons()

    def current_view(self) -> str:
        item = self._view_list.currentItem()
        return str(item.data(Qt.ItemDataRole.UserRole)) if item is not None else ""

    def _update_view_buttons(self) -> None:
        chosen = bool(self.current_view())
        self._edit_view_btn.setEnabled(chosen)
        self._rename_view_btn.setEnabled(chosen)
        self._delete_view_btn.setEnabled(chosen)

    def _views_action(self, action: str) -> None:
        if self._component_id is not None:
            self.views_requested.emit(self._component_id, action)

    # ── Public API ────────────────────────────────────────────────────────────

    def show_component(self, component_id: int) -> None:
        comp = get_component(component_id)
        if not comp:
            self._show_empty()
            return

        self._component_id = component_id
        self._icon_label.setText(comp.icon)
        self._type_label.setText(comp.label)
        self._name_label.setText(comp.name)

        self._populate_info(comp)
        self._populate_layout(comp)
        self._populate_symbol(comp)
        self._populate_pins(component_id)
        self._populate_views(comp)
        self._populate_assembly(comp)
        self._populate_mating(comp)
        self._populate_parts(comp)

        self._stack.setCurrentIndex(1)

    def refresh(self) -> None:
        if self._component_id is not None:
            self.show_component(self._component_id)

    # ── Assembly (HV connectors: Parts Assembly Table, design log §131) ──────

    _ASM_HEADERS = ["Step", "Role", "Part number", "Description", "Qty", "Per", "Note", "From"]

    def _build_assembly_tab(self) -> QWidget:
        w = QWidget()
        self._asm_tab = w
        v = QVBoxLayout(w)
        top = QHBoxLayout()
        top.addWidget(QLabel("Based on:"))
        self._base_combo = QComboBox()
        self._base_combo.setToolTip("Show the rows of another HV connector of the series as well; "
                                    "a change there reaches this one.")
        self._base_combo.activated.connect(self._on_base_chosen)
        top.addWidget(self._base_combo, 1)
        copy = QPushButton("Copy Rows From…")
        copy.setToolTip("Copy another HV connector's rows into this one, once.")
        copy.clicked.connect(self._copy_rows)
        top.addWidget(copy)
        v.addLayout(top)
        self._asm_table = QTableWidget(0, len(self._ASM_HEADERS))
        self._asm_table.setHorizontalHeaderLabels(self._ASM_HEADERS)
        self._asm_table.verticalHeader().setVisible(False)
        self._asm_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._asm_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._asm_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._asm_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._asm_table.doubleClicked.connect(lambda _i: self._edit_row())
        self._asm_table.itemSelectionChanged.connect(self._update_asm_buttons)
        v.addWidget(self._asm_table, 1)
        buttons = QHBoxLayout()
        self._asm_add = QPushButton("Add Row…")
        self._asm_edit = QPushButton("Edit…")
        self._asm_replace = QPushButton("Replace…")
        self._asm_replace.setToolTip("Use another part in place of this row from the base.")
        self._asm_hide = QPushButton("Hide")
        self._asm_remove = QPushButton("Remove")
        for b, slot in ((self._asm_add, self._add_row), (self._asm_edit, self._edit_row),
                        (self._asm_replace, self._replace_row), (self._asm_hide, self._toggle_hidden),
                        (self._asm_remove, self._remove_row)):
            b.clicked.connect(slot)
            buttons.addWidget(b)
        buttons.addStretch()
        v.addLayout(buttons)
        hint = QLabel("Rows from the base are grey: Replace… one, or Hide it. Each row is a line of the "
                      "harness BOM; per used cavity counts the connector's wired cavities, not its HVIL pins.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: grey;")
        v.addWidget(hint)
        return w

    def _populate_assembly(self, comp: Component) -> None:
        from app.database import hv_assembly as hva
        is_hv = hva.is_hv_connector(comp.component_type, comp.sub_type)
        index = self._tabs.indexOf(self._asm_tab)
        self._tabs.setTabVisible(index, is_hv)
        if not is_hv:
            return
        base = hva.base_of(comp.id)
        self._base_combo.clear()
        self._base_combo.addItem("— none —", None)
        from app.database.connection import db
        for r in db.fetchall("SELECT id, name FROM components WHERE component_type = 'connector' "
                             "AND sub_type = ? AND id <> ? ORDER BY name", (hva.SUB_HV_CONNECTOR, comp.id)):
            self._base_combo.addItem(r["name"], r["id"])
        self._base_combo.setCurrentIndex(max(self._base_combo.findData(base), 0) if base else 0)
        rows = hva.table(comp.id, hidden_too=True)
        table = self._asm_table
        table.setRowCount(len(rows))
        grey = QColor("#888888")
        for i, t in enumerate(rows):
            r = t.row
            source = ("own" + (f" — replaces {t.replaces}" if t.replaces else "") if t.own
                      else f"from {t.source}" + ("  (hidden)" if t.hidden else ""))
            values = [str(r.step), r.role_title, r.part_number, r.description, f"{r.quantity:g}",
                      "per used cavity" if r.per == hva.PER_CAVITY else "per connector", r.note, source]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if not t.own:
                    item.setForeground(grey)
                    if t.hidden:
                        font = item.font()
                        font.setStrikeOut(True)
                        item.setFont(font)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, t)
                table.setItem(i, col, item)
        table.resizeColumnsToContents()
        table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        n = len([t for t in rows if not t.hidden])
        self._tabs.setTabText(index, f"Assembly  ({n} row{'s' if n != 1 else ''})")
        self._update_asm_buttons()

    def _selected_asm(self):
        rows = self._asm_table.selectionModel().selectedRows() if self._asm_table.selectionModel() else []
        item = self._asm_table.item(rows[0].row(), 0) if rows else None
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _update_asm_buttons(self) -> None:
        t = self._selected_asm()
        self._asm_edit.setEnabled(t is not None and t.own)
        self._asm_remove.setEnabled(t is not None and t.own)
        self._asm_replace.setEnabled(t is not None and not t.own and not t.hidden)
        self._asm_hide.setEnabled(t is not None and not t.own)
        self._asm_hide.setText("Show" if t is not None and t.hidden else "Hide")

    def _asm_done(self) -> None:
        self.refresh()

    def _asm_try(self, action) -> bool:
        try:
            action()
        except ValueError as exc:
            QMessageBox.warning(self, "Parts Assembly Table", str(exc))
            return False
        self._asm_done()
        return True

    def _add_row(self) -> None:
        from app.database import hv_assembly as hva
        from app.windows.dialogs.hv_assembly_row_dialog import AssemblyRowDialog
        if self._component_id is None:
            return
        cid = self._component_id
        steps = [t.row.step for t in hva.table(cid)]
        dlg = AssemblyRowDialog(hva.AssemblyRow(step=(max(steps) + 1) if steps else 1), "Add Assembly Row", self)
        if dlg.exec() == AssemblyRowDialog.DialogCode.Accepted:
            self._asm_try(lambda: hva.add_row(cid, dlg.row()))

    def _edit_row(self) -> None:
        from app.database import hv_assembly as hva
        from app.windows.dialogs.hv_assembly_row_dialog import AssemblyRowDialog
        t = self._selected_asm()
        if t is None:
            return
        if not t.own:
            QMessageBox.information(self, "Parts Assembly Table",
                                    f"This row is from {t.source}: edit it there, or Replace… it here.")
            return
        dlg = AssemblyRowDialog(t.row, "Edit Assembly Row", self)
        if dlg.exec() == AssemblyRowDialog.DialogCode.Accepted:
            self._asm_try(lambda: hva.update_row(dlg.row()))

    def _replace_row(self) -> None:
        from app.database import hv_assembly as hva
        from app.windows.dialogs.hv_assembly_row_dialog import AssemblyRowDialog
        t = self._selected_asm()
        if t is None or t.own or self._component_id is None:
            return
        cid = self._component_id
        dlg = AssemblyRowDialog(t.row, f"Replace {t.row.role_title} from {t.source}", self)
        if dlg.exec() == AssemblyRowDialog.DialogCode.Accepted:
            self._asm_try(lambda: hva.replace_row(cid, t.row.id, dlg.row()))

    def _toggle_hidden(self) -> None:
        from app.database import hv_assembly as hva
        t = self._selected_asm()
        if t is None or t.own or self._component_id is None:
            return
        cid = self._component_id
        self._asm_try(lambda: hva.hide_row(cid, t.row.id, not t.hidden))

    def _remove_row(self) -> None:
        from app.database import hv_assembly as hva
        t = self._selected_asm()
        if t is None or not t.own:
            return
        if QMessageBox.question(self, "Remove Row", f"Remove {t.row.role_title} {t.row.part_number}?") \
                == QMessageBox.StandardButton.Yes:
            self._asm_try(lambda: hva.delete_row(t.row.id))

    def _on_base_chosen(self, _index: int) -> None:
        from app.database import hv_assembly as hva
        if self._component_id is not None:
            cid, base = self._component_id, self._base_combo.currentData()
            if not self._asm_try(lambda: hva.set_base(cid, base)):
                self._asm_done()            # the drop-down back to what is stored

    def _copy_rows(self) -> None:
        from app.database import hv_assembly as hva
        if self._component_id is None:
            return
        cid = self._component_id
        names = [self._base_combo.itemText(i) for i in range(1, self._base_combo.count())]
        ids = [self._base_combo.itemData(i) for i in range(1, self._base_combo.count())]
        if not names:
            QMessageBox.information(self, "Copy Rows From", "There is no other HV connector in the library.")
            return
        name, ok = QInputDialog.getItem(self, "Copy Rows From", "Copy the rows of:", names, 0, False)
        if ok and name:
            source = ids[names.index(name)]
            count = [0]

            def copy() -> None:
                count[0] = hva.copy_rows_from(cid, source)
            if self._asm_try(copy):
                QMessageBox.information(self, "Copy Rows From",
                                        f"{count[0]} row{'s' if count[0] != 1 else ''} copied from {name}.")

    # ── Parts (devices, cable assemblies, device assemblies, design log §141) ─

    def _build_parts_tab(self) -> QWidget:
        w = QWidget()
        self._parts_tab = w
        v = QVBoxLayout(w)
        self._parts_text = QLabel()
        self._parts_text.setWordWrap(True)
        self._parts_text.setTextFormat(Qt.TextFormat.RichText)
        self._parts_text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        v.addWidget(self._parts_text, 1)
        row = QHBoxLayout()
        edit = QPushButton("Edit Parts…")
        edit.clicked.connect(self._edit_parts)
        row.addWidget(edit)
        row.addStretch()
        v.addLayout(row)
        return w

    def _populate_parts(self, comp: Component) -> None:
        from app.models import device_parts as dp
        index = self._tabs.indexOf(self._parts_tab)
        kinds = ("device", "cable_assembly", dp.CTYPE_DEVICE_ASSEMBLY)
        self._tabs.setTabVisible(index, comp.component_type in kinds)
        if comp.component_type not in kinds:
            return

        def name(cid) -> str:
            c = get_component(cid) if cid else None
            return c.name if c is not None else "—"
        lines: list[str] = []
        if comp.component_type == "device":
            parts = dp.device_parts(comp.attributes)
            lines.append(f"<b>Configuration:</b> {dp.configuration_text(parts)}")
            for b in parts.builtin:
                lines.append(f"Built-in connector <b>{b.slot}</b>: {name(b.connector_id)}")
            for c in parts.cables:
                end = f"end connector <b>{c.end_slot}</b>: {name(c.end_connector_id)}" if not c.open_end \
                    else "flying leads"
                lines.append(f"Attached cable <b>{c.slot}</b>: {name(c.cable_id)}, {c.length_mm:g} mm, {end} "
                             f"({len(c.leads)} conductor{'s' if len(c.leads) != 1 else ''} wired)")
        elif comp.component_type == "cable_assembly":
            ca = dp.cable_assembly(comp.attributes)
            lines += [f"<b>Cable:</b> {name(ca.cable_id)}, {ca.length_mm:g} mm",
                      f"<b>End A:</b> {name(ca.end_a_id) if ca.end_a_id else 'flying leads'}",
                      f"<b>End B:</b> {name(ca.end_b_id) if ca.end_b_id else 'flying leads'}",
                      f"{len(ca.leads)} conductor{'s' if len(ca.leads) != 1 else ''} wired"]
        else:
            da = dp.device_assembly(comp.attributes)
            lines.append(f"<b>Device:</b> {name(da.device_id)}")
            for f in da.fitted:
                lines.append(f"Fitted to cable <b>{f.cable_slot}</b>: {name(f.connector_id)} as <b>{f.slot}</b> "
                             f"({len(f.cavities)} cavit{'ies' if len(f.cavities) != 1 else 'y'})")
        self._parts_text.setText("<br>".join(lines) or "Nothing yet — Edit Parts….")

    def _edit_parts(self) -> None:
        from app.windows.dialogs.parts_dialog import PartsDialog
        comp = get_component(self._component_id) if self._component_id is not None else None
        if comp is not None and PartsDialog(comp, self).exec() == PartsDialog.DialogCode.Accepted:
            self.refresh()

    # ── Mating (connectors: which may mate, design log §137) ─────────────────

    def _build_mating_tab(self) -> QWidget:
        w = QWidget()
        self._mating_tab = w
        v = QVBoxLayout(w)
        v.addWidget(QLabel("Mates with:"))
        self._mates_list = QListWidget()
        self._mates_list.itemSelectionChanged.connect(
            lambda: self._mates_remove.setEnabled(bool(self._mates_list.selectedItems())))
        v.addWidget(self._mates_list, 1)
        buttons = QHBoxLayout()
        self._mates_add = QPushButton("Add…")
        self._mates_add.setToolTip("List a connector this one mates with; it lists this one too.")
        self._mates_add.clicked.connect(self._add_mate)
        self._mates_remove = QPushButton("Remove")
        self._mates_remove.clicked.connect(self._remove_mate)
        buttons.addWidget(self._mates_add)
        buttons.addWidget(self._mates_remove)
        buttons.addStretch()
        v.addLayout(buttons)
        hint = QLabel("On a logical sheet this connector snaps only onto the connectors listed here, and they "
                      "are mated while drawn snapped together. Only connectors with the same pin numbers can "
                      "be listed. With an empty list it snaps onto nothing.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: grey;")
        v.addWidget(hint)
        return w

    def _populate_mating(self, comp: Component) -> None:
        from app.database import matings as mq
        index = self._tabs.indexOf(self._mating_tab)
        is_connector = comp.component_type == CTYPE_CONNECTOR
        self._tabs.setTabVisible(index, is_connector)
        if not is_connector:
            return
        self._mates_list.clear()
        mates = mq.mates_of(comp.id)
        for cid in mates:
            other = get_component(cid)
            if other is not None:
                item = QListWidgetItem(other.display_name)
                item.setData(Qt.ItemDataRole.UserRole, cid)
                self._mates_list.addItem(item)
        self._mates_remove.setEnabled(False)
        self._tabs.setTabText(index, f"Mating  ({len(mates)})" if mates else "Mating")

    def _add_mate(self) -> None:
        from app.database import matings as mq
        if self._component_id is None:
            return
        cid = self._component_id
        choices = mq.candidates(cid)
        if not choices:
            QMessageBox.information(self, "Mates With", "No other connector in the library has the same "
                                                        "pin numbers as this one.")
            return
        names = [name for _id, name in choices]
        name, ok = QInputDialog.getItem(self, "Mates With", "This connector mates with:", names, 0, False)
        if ok and name:
            try:
                mq.add_mate(cid, choices[names.index(name)][0])
            except ValueError as exc:
                QMessageBox.warning(self, "Mates With", str(exc))
            self.refresh()

    def _remove_mate(self) -> None:
        from app.database import matings as mq
        item = self._mates_list.currentItem()
        if self._component_id is None or item is None:
            return
        mq.remove_mate(self._component_id, item.data(Qt.ItemDataRole.UserRole))
        self.refresh()

    # ── Symbol layout ─────────────────────────────────────────────────────────

    def _populate_layout(self, comp: Component) -> None:
        """The drop-down: the type's default, or another layout of the type (§129)."""
        from app.database import symbol_layouts as sl
        placed = comp.component_type in (CTYPE_CONNECTOR, CTYPE_DEVICE, CTYPE_SPLICE, CTYPE_TEST_CONTACT)  # §176
        self._layout_row.setVisible(placed)
        if not placed:
            return
        layouts = sl.get_layouts(sl.symbol_type_of(comp.component_type))
        default = next((lay for lay in layouts if lay.is_default), None)
        chosen = sl.component_layout_id(comp.id)
        self._layout_combo.clear()
        self._layout_combo.addItem(f"Default ({default.name if default else sl.STANDARD})", None)
        for lay in layouts:
            self._layout_combo.addItem(lay.name, lay.id)
        self._layout_combo.setCurrentIndex(max(self._layout_combo.findData(chosen), 0) if chosen else 0)

    def _populate_symbol(self, comp: Component) -> None:
        """Devices only (§163): Box, as today — or one of the library's drawn symbols."""
        from app.database import drawn_symbols as ds
        able = comp.component_type == CTYPE_DEVICE
        self._symbol_row.setVisible(able)
        if not able:
            return
        chosen = ds.symbol_of(comp.id)
        self._symbol_combo.clear()
        self._symbol_combo.addItem("Box, as today", None)
        for sym in ds.all_symbols():
            self._symbol_combo.addItem(sym.name, sym.id)
        self._symbol_combo.setCurrentIndex(max(self._symbol_combo.findData(chosen.id), 0) if chosen else 0)
        self._symbol_pins_btn.setEnabled(chosen is not None)
        self._symbol_edit_btn.setEnabled(chosen is not None)
        misfit = chosen is not None and bool(ds.problems(comp.id, chosen.data))
        self._symbol_note.setText("does not fit — the box is drawn" if misfit else "")

    def chosen_symbol_id(self) -> int | None:
        return self._symbol_combo.currentData()

    def _symbol_action(self, action: str) -> None:
        if self._component_id is not None:
            self.symbol_requested.emit(self._component_id, action)

    def _on_layout_chosen(self, _index: int) -> None:
        if self._component_id is None:
            return
        from app.database import symbol_layouts as sl
        sl.set_component_layout(self._component_id, self._layout_combo.currentData())
        self.layout_changed.emit(self._component_id)

    # ── Private slots ─────────────────────────────────────────────────────────

    def _show_empty(self) -> None:
        self._component_id = None
        self._stack.setCurrentIndex(0)

    def _on_edit(self) -> None:
        if self._component_id is not None:
            self.edit_requested.emit(self._component_id)

    def _on_edit_pins(self) -> None:
        if self._component_id is not None:
            self.pin_table_requested.emit(self._component_id)

