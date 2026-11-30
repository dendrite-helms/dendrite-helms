# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the guided New Device flow (Phase 11e part 2b, design log
§163 point 11).

One window that walks through making a device, in order: General → Pins →
Built-in connectors → Attached cables → Views → Symbol, with Back / Next and
the steps listed on the left. Each step says what the device has so far and
opens the dialog that edits it (the same ones as on the device's page); a
missing connector or cable type is made right there (New Connector… / New
Cable Type…). Views and Symbol can be skipped and done later. The whole
flow is one undo step.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
    QWidget,
)

from app.database import component_queries as cq
from app.utils.constants import APP_NAME

STEPS = ("General", "Pins", "Built-in connectors", "Attached cables", "Views", "Symbol")
_INTRO = {
    "General": "The device itself: its name (by its function, e.g. PUMP-CTRL), part number, manufacturer and "
               "internal part number.",
    "Pins": "The device's own pins — where wires attach, and where its attached cables start "
            "(e.g. + and − for a power cable). The pins of a built-in connector are not listed here: "
            "they are the connector's.",
    "Built-in connectors": "Connectors in the device's housing (an ECU's headers). Each is a connector of the "
                           "library with a slot (X1, X2 …). Skip this step if it has none.",
    "Attached cables": "Cables fixed to the device: the cable type, its fixed length, and its end — a connector "
                       "or flying leads — with the device pin each conductor starts at. Skip if it has none.",
    "Views": "Optional: its views and 3D model from the manufacturer's STEP file. On a harness sheet the device "
             "then shows its top view.",
    "Symbol": "Optional: how it is drawn on logical sheets — the box as today, or a drawn symbol with its pins "
              "and built-in connectors placed.",
}


class NewDeviceDialog(QDialog):
    """`editor` is the Database Editor window: its own actions do the work, so the rules are the same."""

    def __init__(self, editor, parent: QWidget | None = None) -> None:
        super().__init__(parent or editor)
        self._editor = editor
        self.component_id: int | None = None
        self.setWindowTitle(f"{APP_NAME} — New Device")
        self.resize(760, 480)
        lay = QVBoxLayout(self)
        body = QHBoxLayout()
        self.steps = QListWidget()
        self.steps.setFixedWidth(190)
        for i, name in enumerate(STEPS, 1):
            self.steps.addItem(f"{i}  {name}")
        self.steps.currentRowChanged.connect(self._go)
        body.addWidget(self.steps)
        self.pages = QStackedWidget()
        self._summaries: list[QLabel] = []
        self._buttons: dict[str, QPushButton] = {}
        for name in STEPS:
            self.pages.addWidget(self._page(name))
        body.addWidget(self.pages, 1)
        lay.addLayout(body, 1)
        nav = QHBoxLayout()
        self._hint = QLabel("")
        self._hint.setStyleSheet("color: grey;")
        nav.addWidget(self._hint, 1)
        self.back = QPushButton("Back")
        self.next = QPushButton("Next")
        self.finish = QPushButton("Finish")
        for b, slot in ((self.back, lambda: self.steps.setCurrentRow(self.steps.currentRow() - 1)),
                        (self.next, lambda: self.steps.setCurrentRow(self.steps.currentRow() + 1)),
                        (self.finish, self.accept)):
            b.setAutoDefault(False)
            b.clicked.connect(slot)
            nav.addWidget(b)
        lay.addLayout(nav)
        self.steps.setCurrentRow(0)
        self._refresh()

    # ── Pages ───────────────────────────────────────────────────────────────

    def _page(self, name: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        title = QLabel(f"<h3>{name}</h3>")
        lay.addWidget(title)
        intro = QLabel(_INTRO[name])
        intro.setWordWrap(True)
        lay.addWidget(intro)
        summary = QLabel("")
        summary.setWordWrap(True)
        summary.setTextFormat(Qt.TextFormat.RichText)
        summary.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        summary.setStyleSheet("padding: 8px; border: 1px solid palette(mid);")
        self._summaries.append(summary)
        lay.addWidget(summary, 1)
        row = QHBoxLayout()

        def button(key: str, text: str, slot) -> None:
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(slot)
            self._buttons[key] = b
            row.addWidget(b)

        if name == "General":
            button("general", "Name, Part Number…", self._general)
        elif name == "Pins":
            button("pins", "Pin Table…", self._pins)
        elif name == "Built-in connectors":
            button("builtin", "Parts…", self._parts)
            button("new_connector", "New Connector…", lambda: self._new_part("connector"))
        elif name == "Attached cables":
            button("cables", "Parts…", self._parts)
            button("new_cable", "New Cable Type…", lambda: self._new_part("cable"))
            button("new_connector2", "New Connector…", lambda: self._new_part("connector"))
        elif name == "Views":
            button("views", "Import from STEP…", self._views)
        else:
            row.addWidget(QLabel("Symbol:"))
            self.symbol_combo = QComboBox()
            self.symbol_combo.setMinimumWidth(240)
            self.symbol_combo.activated.connect(lambda _i: self._choose_symbol())
            row.addWidget(self.symbol_combo)
            button("draw", "Draw…", self._draw)
        row.addStretch()
        lay.addLayout(row)
        return w

    def _go(self, row: int) -> None:
        if row > 0 and self.component_id is None:         # nothing can follow before the device exists
            self.steps.setCurrentRow(0)
            return
        self.pages.setCurrentIndex(max(row, 0))
        self._refresh()

    def _comp(self):
        return cq.get_component(self.component_id) if self.component_id else None

    # ── What the device has so far ──────────────────────────────────────────

    def _refresh(self) -> None:
        from app.cad.view_geometry import NAMES
        from app.database import drawn_symbols as ds
        from app.database import part_views as pv
        from app.models import device_parts as dp
        comp = self._comp()
        row = self.steps.currentRow()
        self.back.setEnabled(row > 0)
        self.next.setEnabled(comp is not None and row < len(STEPS) - 1)
        self.finish.setEnabled(comp is not None)
        self._buttons["general"].setText("Name, Part Number…" if comp is None else "Edit…")
        self._hint.setText("Start with the device's name." if comp is None else
                           f"{comp.name} is in the library already — every step can also be done later "
                           "on its page.")
        texts = ["<i>Not made yet.</i>"] * len(STEPS)
        if comp is not None:
            names = {c.id: c.name for c in cq.get_all_components()}
            parts = dp.device_parts(comp.attributes)
            pins = cq.get_pins(comp.id)
            texts[0] = (f"<b>{comp.name}</b><br>Part number: {comp.part_number or '—'}<br>Manufacturer: "
                        f"{comp.manufacturer or '—'}<br>Internal part number: {comp.internal_part_number or '—'}")
            texts[1] = (f"{len(pins)} pin{'s' if len(pins) != 1 else ''}: "
                        + ", ".join(p.pin_number for p in pins)) if pins else "<i>No pins yet.</i>"
            texts[2] = "<br>".join(f"<b>{b.slot}</b>  {names.get(b.connector_id or 0, '?')}"
                                   for b in parts.builtin) or "<i>No built-in connectors.</i>"
            texts[3] = "<br>".join(
                f"<b>{c.slot}</b>  {names.get(c.cable_id or 0, '?')}, {c.length_mm:g} mm, "
                + (f"to {c.end_slot} {names.get(c.end_connector_id, '?')}" if c.end_connector_id else "flying leads")
                + "; conductors from pins " + (", ".join(ld.start_pin or "—" for ld in c.leads) or "—")
                for c in parts.cables) or "<i>No attached cables.</i>"
            views = pv.views(comp.id)
            texts[4] = (", ".join(NAMES.get(v.name, v.name) for v in views)
                        + ("<br>3D model stored." if pv.has_model(comp.id) else "")) if views \
                else "<i>No views — skipped for now.</i>"
            sym = ds.symbol_of(comp.id)
            found = ds.problems(comp.id, sym.data) if sym is not None else []
            texts[5] = "The generated box, as today." if sym is None else \
                f'Drawn with "<b>{sym.name}</b>".' + ("<br><span style='color:#B91C1C'>" + " ".join(found)
                                                     + " The box is drawn until it fits.</span>" if found else "")
            self.symbol_combo.blockSignals(True)
            self.symbol_combo.clear()
            self.symbol_combo.addItem("Box, as today", None)
            for s in ds.all_symbols():
                self.symbol_combo.addItem(s.name, s.id)
            self.symbol_combo.setCurrentIndex(max(self.symbol_combo.findData(sym.id), 0) if sym else 0)
            self.symbol_combo.blockSignals(False)
        for label, text in zip(self._summaries, texts):
            label.setText(text)
        for key, b in self._buttons.items():
            if key != "general":
                b.setEnabled(comp is not None)
        self.symbol_combo.setEnabled(comp is not None)

    # ── The steps' actions ──────────────────────────────────────────────────

    def _component_dialog(self, ctype: str, component=None):
        from app.windows.dialogs.component_dialog import ComponentDialog
        dlg = ComponentDialog(self, component=component)
        if component is None:
            for i in range(dlg._type_combo.count()):
                if dlg._type_combo.itemData(i) == (ctype, None):
                    dlg._type_combo.setCurrentIndex(i)
                    break
        return dlg if dlg.exec() == ComponentDialog.DialogCode.Accepted else None

    def _general(self) -> None:
        dlg = self._component_dialog("device", self._comp())
        if dlg is None:
            return
        if dlg.component.component_type != "device":
            QMessageBox.information(self, APP_NAME, f"{dlg.component.name} was made as a "
                                    f"{dlg.component.label.lower()}, not a device — it is in the library; "
                                    "this flow is for devices.")
            self._editor.reload_all()
            return
        self.component_id = dlg.component.id
        self._editor.reload_all()
        self._refresh()

    def _pins(self) -> None:
        from app.windows.dialogs.pin_table_dialog import PinTableDialog
        comp = self._comp()
        if comp is not None:
            PinTableDialog(comp.id, comp.name, self).exec()
            self._refresh()

    def _parts(self) -> None:
        from app.windows.dialogs.parts_dialog import PartsDialog
        comp = self._comp()
        if comp is not None:
            PartsDialog(comp, self).exec()
            self._refresh()

    def _new_part(self, ctype: str) -> None:
        dlg = self._component_dialog(ctype)
        if dlg is None:
            return
        made = dlg.component
        if ctype == "connector" and made.component_type == "connector":
            from app.windows.dialogs.pin_table_dialog import PinTableDialog
            PinTableDialog(made.id, made.name, self).exec()          # a connector needs its cavities
        self._editor.reload_all()
        self._refresh()
        QMessageBox.information(self, APP_NAME, f"{made.name} is in the library — choose it under Parts….")

    def _views(self) -> None:
        comp = self._comp()
        if comp is not None:
            self._editor._import_views(comp)
            self._refresh()

    def _choose_symbol(self) -> None:
        comp = self._comp()
        if comp is not None:
            self._editor._choose_symbol(comp, self.symbol_combo.currentData())
            self._refresh()

    def _draw(self) -> None:
        comp = self._comp()
        if comp is not None:
            self._editor._draw_part_symbol(comp)
            self._refresh()
