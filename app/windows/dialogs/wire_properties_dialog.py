# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Wire Properties dialog.
Set a drawn wire's net name, wire type, design load current and the terminal
used at each end (automatic from the pin's Terminal Group, or a manual
override). Violations are previewed live; Strict enforcement blocks saving.
A jumper's length is typed here too (other wires get theirs from segments).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QVBoxLayout, QWidget,
)

from app.database import wire_type_queries as wtq
from app.database.component_queries import get_all_components
from app.database.instance_queries import get_all_harnesses
from app.database.connection import db
from app.models.net import WireConnectionData
from app.utils.constants import APP_NAME

_AUTO = None   # combo data for "automatic" terminal choice


def describe_end(instance_id: int | None, pin_id: int | None) -> str:
    """'X1 : 2' for a wire end on a pin, '—' for a loose end."""
    if instance_id is None or pin_id is None:
        return "—  (not connected to a pin)"
    row = db.fetchone(
        """
        SELECT ci.designation, p.pin_number, p.pin_name
        FROM component_instances ci, pins p
        WHERE ci.id = ? AND p.id = ?
        """,
        (instance_id, pin_id),
    )
    if row is None:
        return "—"
    text = f"{row['designation'] or '?'} : {row['pin_number']}"
    return f"{text}  ({row['pin_name']})" if row["pin_name"] else text


class WirePropertiesDialog(QDialog):
    """Edit one wire. Creates its wire_connection on save if it has none."""

    def __init__(self, segment_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._segment_id = segment_id
        row = db.fetchone(
            """
            SELECT ws.sheet_id, ws.connection_id, COALESCE(n.name, '') AS net_name
            FROM wire_segments ws
            LEFT JOIN wire_connections wc ON wc.id = ws.connection_id
            LEFT JOIN nets n ON n.id = wc.net_id
            WHERE ws.id = ?
            """,
            (segment_id,),
        )
        self._net_name = row["net_name"] if row else ""
        existing = wtq.get_wire_connection(row["connection_id"]) if row and row["connection_id"] else None
        self._conn = existing or WireConnectionData(sheet_id=row["sheet_id"] if row else 0)
        self._terminal_names = {c.id: c.name for c in get_all_components("terminal")}
        self.result_connection: WireConnectionData | None = None
        self.renamed: tuple[str, str] | None = None   # (old, new) net name, if changed
        self.wire_renamed = False                     # the wire's ID was changed

        self.setWindowTitle(f"{APP_NAME} — Wire Properties")
        self.setMinimumWidth(460)
        self.setModal(True)
        self._build_ui()
        self._load()
        self._update_preview()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        ends = QGroupBox("Connection")
        ef = QFormLayout(ends)
        self._net = QLineEdit(self._net_name)
        self._net.setPlaceholderText("automatic")
        self._net.setToolTip(
            "Rename this wire's net, on every sheet it is on (a named net is one net on\n"
            "all sheets); its labels and the sheet ports carrying it follow. A name another\n"
            "net already has asks first whether to connect this wire to it."
        )
        # The wire's ID: W001 …, or a name of its own (design log §110).
        from app.database.wires import automatic_label, ensure_wire_numbers
        number = ensure_wire_numbers().get(self._conn.id) if self._conn.id else None
        self._wire_id = QLineEdit(self._wire_id_text().split("  ")[0] if number else "")
        self._wire_id.setPlaceholderText(automatic_label(number) or "gets an ID once saved")
        self._wire_id.setEnabled(bool(number))
        self._wire_id.setToolTip("The wire's ID. Type another (e.g. W020A, ENG-12) — unique in the "
                                 "project; leave it empty for the automatic one.")
        self._wire_id_start = self._wire_id.text()
        id_row = QHBoxLayout()
        id_row.addWidget(self._wire_id)
        extra = self._wire_id_text().partition("  ")[2]
        if extra:
            id_row.addWidget(QLabel(extra))
        ef.addRow("Wire:", id_row)
        ef.addRow("Net:", self._net)
        ef.addRow("From:", QLabel(describe_end(self._conn.from_instance_id, self._conn.from_pin_id)))
        ef.addRow("To:", QLabel(describe_end(self._conn.to_instance_id, self._conn.to_pin_id)))
        layout.addWidget(ends)

        props = QGroupBox("Wire")
        pf = QFormLayout(props)
        self._wire_type = QComboBox()
        self._wire_type.addItem("(not set)", None)
        from app.database import cable_queries as cabq
        from app.models.cable import SUB_CABLE_CONDUCTOR
        for comp in get_all_components("wire"):
            # Cable cores only as the type of a conductor (they come from its cable).
            if comp.sub_type == SUB_CABLE_CONDUCTOR and comp.id != self._conn.wire_type_id:
                continue
            xs = comp.attributes.get("cross_section_mm2")
            label = f"{comp.name}  —  {xs} mm²" if xs is not None else comp.name
            self._wire_type.addItem(label, comp.id)
        pf.addRow("Wire type:", self._wire_type)
        in_cable = cabq.cable_of(self._conn.id)
        if in_cable is not None:
            cable, no = in_cable
            pf.addRow("Cable:", QLabel(f"{cable.label}  —  conductor {cabq.conductor_label(cable, no)}  "
                                       f"({cable.type_name})"))
            self._wire_type.setEnabled(False)
            self._wire_type.setToolTip("A conductor's wire type is its cable's core. To change it, take the "
                                       "wire out of the cable (right-click the wire → Remove from Cable).")

        self._current = QDoubleSpinBox()
        self._current.setRange(0.0, 2000.0)
        self._current.setDecimals(2)
        self._current.setSuffix(" A")
        self._current.setSpecialValueText("not set")
        self._current.setToolTip("Design load current, checked against the wire's derated capacity.")
        pf.addRow("Expected current:", self._current)

        self._from_term = self._terminal_combo()
        self._to_term = self._terminal_combo()
        pf.addRow("From terminal:", self._from_term)
        pf.addRow("To terminal:", self._to_term)

        self._harness = QComboBox()
        auto_id, found = wtq.auto_harness(self._conn)
        harness_names = {h.id: h.name for h in get_all_harnesses()}
        if auto_id is not None:
            auto_text = f"Automatic  →  {harness_names.get(auto_id, '?')}"
        elif len(found) > 1:
            auto_text = ("Automatic  →  none (ends in "
                         + " and ".join(harness_names.get(h, "?") for h in found) + ")")
        else:
            auto_text = "Automatic  →  none (no connector end is in a harness)"
        self._harness.addItem(auto_text, "auto")
        for hid, name in harness_names.items():
            self._harness.addItem(name, hid)
        self._harness.addItem("Not in a harness", None)
        self._harness.setToolTip(
            "Automatic: the harness of the connectors at the wire's ends."
        )
        conflict = wtq.harness_conflict_message(self._conn)
        if conflict:
            # One wire belongs to one harness: nothing to choose until the
            # drawing is corrected.
            self._harness.clear()
            self._harness.addItem("Not in a harness — ends in different harnesses", "locked")
            self._harness.setEnabled(False)
            self._harness.setToolTip(f"This wire {conflict}. Connect it within one harness.")
        pf.addRow("Harness:", self._harness)
        pf.addRow("Length:", self._length_row())
        self._loom = QComboBox()
        self._fill_looms()
        pf.addRow("Loom:", self._loom)
        layout.addWidget(props)

        self._violations = QLabel()
        self._violations.setWordWrap(True)
        layout.addWidget(self._violations)

        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._buttons.accepted.connect(self._save)
        self._buttons.rejected.connect(self.reject)
        layout.addWidget(self._buttons)

        for combo in (self._wire_type, self._from_term, self._to_term):
            combo.currentIndexChanged.connect(self._update_preview)
        self._current.valueChanged.connect(self._update_preview)

    def _wire_id_text(self) -> str:
        """W001… (shared by the parts of a wire joined through sheet ports)."""
        from app.database.wires import ensure_wire_numbers, physical_wire_of, wire_label
        if not self._conn.id:
            return "—  (gets an ID once saved)"
        group = physical_wire_of(self._conn.id)
        label = wire_label(ensure_wire_numbers().get(self._conn.id))
        return label + ("  (continues through a sheet port)" if len(group) > 1 else "")

    def _fill_looms(self) -> None:
        """Looms of the wire's harness; a wire in no harness has none."""
        from app.database.wires import (
            group_harness, loom_memberships, looms_for_harness, physical_wire_of,
        )
        self._loom.addItem("Not in a loom (standalone)", None)
        group = physical_wire_of(self._conn.id) if self._conn.id else []
        hid = group_harness(group) if group else None
        if hid is None:
            self._loom.setEnabled(False)
            self._loom.setToolTip("Looms belong to a harness; this wire is in none.")
            return
        for loom_id, name in looms_for_harness(hid):
            self._loom.addItem(name, loom_id)
        members = loom_memberships()
        current = next((members[c.id] for c in group if c.id in members), None)
        for i in range(self._loom.count()):
            if self._loom.itemData(i) == current:
                self._loom.setCurrentIndex(i)

    def _route(self):
        from app.database import harness_queries as hq
        hid = wtq.effective_harness(self._conn) if self._conn.id else None
        return hid, (hq.compute_routes(hid).get(self._conn.id) if hid is not None else None)

    def _length_row(self) -> QWidget:
        """
        A label with the length from the segments, or for a jumper a field to
        type its length (empty: the project default, flagged "verify").
        """
        from app.database import harness_queries as hq
        from app.database.wires import physical_wire_of
        self._jumper_edit: QLineEdit | None = None
        _hid, route = self._route()
        if route is None or not route.is_jumper:
            return QLabel(self._length_text())
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        self._jumper_default = hq.default_jumper_length()
        typed = next((c.length_mm for c in physical_wire_of(self._conn.id) if c.length_mm is not None), None)
        self._jumper_typed = typed
        self._jumper_edit = QLineEdit(f"{typed:g}" if typed is not None else "")
        self._jumper_edit.setPlaceholderText(f"{self._jumper_default:g}")
        self._jumper_edit.setMaximumWidth(90)
        self._jumper_edit.setToolTip(
            "Jumper: both ends on one connector, so it runs through no segment.\n"
            "Type its length, or leave empty for the project default "
            "(File → Project Settings…).")
        self._jumper_note = QLabel()
        row.addWidget(self._jumper_edit)
        row.addWidget(QLabel("mm"))
        row.addWidget(self._jumper_note, 1)
        self._jumper_edit.textChanged.connect(self._update_jumper_note)
        self._update_jumper_note()
        return box

    def _jumper_value(self) -> tuple[bool, float | None]:
        """(valid, length): empty is valid and means the default."""
        text = (self._jumper_edit.text() if self._jumper_edit else "").strip().replace(",", ".")
        if not text:
            return True, None
        try:
            value = float(text)
        except ValueError:
            return False, None
        return value > 0, value

    def _update_jumper_note(self) -> None:
        ok, value = self._jumper_value()
        if not ok:
            self._jumper_note.setText("<span style='color:#BB0000'>not a length</span>")
        elif value is None:
            self._jumper_note.setText(f"<span style='color:#D08000'>jumper — Default "
                                      f"({self._jumper_default:g} mm), verify</span>")
        else:
            self._jumper_note.setText("<span style='color:grey'>jumper — length typed</span>")

    def _length_text(self) -> str:
        """The length from the harness sheet's segments, or why there is none."""
        from app.database import harness_queries as hq
        hid, route = self._route()
        if hid is None:
            return "—  (not in a harness)"
        if route is None:
            return "—"
        if route.length_mm is None:
            return f"—  ({route.message})"
        segs = {s.id: s.label for s in hq.get_segments(hq.harness_sheet_id(hid) or 0)}
        return f"{route.length_mm:g} mm  ({' + '.join(segs.get(i, '?') for i in route.segment_ids)})"

    def _terminal_combo(self) -> QComboBox:
        combo = QComboBox()
        combo.addItem("Automatic", _AUTO)
        for tid, name in sorted(self._terminal_names.items(), key=lambda kv: kv[1]):
            combo.addItem(f"{name}  (manual)", tid)
        return combo

    def _load(self) -> None:
        c = self._conn
        self._wire_type.setCurrentIndex(max(self._wire_type.findData(c.wire_type_id), 0))
        self._current.setValue(c.expected_current_a or 0.0)
        for combo, tid, src in ((self._from_term, c.from_terminal_id, c.from_terminal_source),
                                (self._to_term, c.to_terminal_id, c.to_terminal_source)):
            idx = combo.findData(tid) if src == "manual" else 0
            combo.setCurrentIndex(max(idx, 0))
        if self._harness.currentData() == "locked":
            pass
        elif c.harness_source == "manual":
            # findData(None) does not match a None item reliably; search by hand
            for i in range(1, self._harness.count()):
                if self._harness.itemData(i) == c.harness_id:
                    self._harness.setCurrentIndex(i)
                    break
        else:
            self._harness.setCurrentIndex(0)

    # ── Values ────────────────────────────────────────────────────────────────

    def _values(self) -> tuple:
        current = self._current.value() or None   # 0 = "not set"
        return (self._wire_type.currentData(), current,
                self._from_term.currentData(), self._to_term.currentData())

    def _update_preview(self) -> None:
        preview, violations, blocked = wtq.preview_wire_properties(self._conn, *self._values())
        for combo, tid in ((self._from_term, preview.from_terminal_id),
                           (self._to_term, preview.to_terminal_id)):
            picked = self._terminal_names.get(tid, "no match") if tid else "no match"
            combo.setItemText(0, f"Automatic  →  {picked}")
        if not violations:
            self._violations.setText("<span style='color:#227722'>No violations.</span>")
        else:
            colour = "#BB0000" if blocked else "#AA6600"
            head = ("Strict enforcement — fix these before saving:" if blocked
                    else "Warnings:")
            items = "".join(f"<li>{v}</li>" for v in violations)
            self._violations.setText(f"<span style='color:{colour}'>{head}<ul>{items}</ul></span>")
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(not blocked)

    def _save(self) -> None:
        if self._wire_id.isEnabled() and self._wire_id.text().strip() != self._wire_id_start.strip():
            from app.database.wires import set_wire_name
            try:
                set_wire_name(self._conn.id, self._wire_id.text())
            except ValueError as exc:
                QMessageBox.warning(self, "Wire ID", str(exc))
                return
            self.wire_renamed = True
        new_name = self._net.text().strip()
        jumper_ok, jumper_len = self._jumper_value()
        if not jumper_ok:
            QMessageBox.warning(self, "Jumper length", "Type the jumper's length in mm "
                                "(greater than 0), or leave it empty for the default.")
            return
        conn = wtq.ensure_segment_connection(self._segment_id)
        if new_name and new_name != self._net_name:
            row = db.fetchone("SELECT name FROM nets WHERE id=?", (conn.net_id,))
            old_name = row["name"] if row else ""
            from app.windows.net_naming import rename_net_asking
            if not rename_net_asking(self, conn.net_id, new_name, "Net name"):
                return
            self.renamed = (old_name, new_name)
        self.result_connection = wtq.apply_wire_properties(conn.id, *self._values())
        if self._harness.currentData() != "locked":
            self.result_connection = wtq.set_wire_harness(conn.id, self._harness.currentData())
        if self._loom.isEnabled():
            from app.database.wires import physical_wire_of, set_wire_loom
            parts = [c.id for c in physical_wire_of(conn.id)] or [conn.id]
            try:
                set_wire_loom(parts, self._loom.currentData())
            except ValueError as exc:          # harness changed in this same edit
                QMessageBox.warning(self, "Loom", str(exc))
        if self._jumper_edit is not None and jumper_len != self._jumper_typed:
            from app.database import harness_queries as hq
            try:
                hq.set_jumper_length(conn.id, jumper_len)
            except hq.HarnessError as exc:     # no longer a jumper after this edit
                QMessageBox.warning(self, "Jumper length", str(exc))
        self.accept()
