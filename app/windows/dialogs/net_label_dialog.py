# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Sheet Port dialog. (A net label asks for nothing: it only
shows its net, design log §126.)
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from app.utils.constants import APP_NAME


class SheetPortDialog(QDialog):
    """
    Place / edit a sheet port. The port name is chosen from the ports on the
    other sheets (connecting to them) or typed (a new port); a line below says
    what it connects to (design log §115). The port carries a net but never
    names one by its port name (§118): a net name left empty is taken from
    the wire it sits on (or the matching ports' net); editing, it is the
    matching ports' net, else the port keeps its own.
    """

    def __init__(self, parent: QWidget | None = None, sheet_id: int | None = None,
                 port_id: int | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Place Sheet Port")
        self.setMinimumWidth(420)
        self.setModal(True)
        self._sheet_id = sheet_id
        self._port_id = port_id
        self._current_net = ""          # editing: the net the port carries now
        # Ports on the other sheets: name → [(net, sheet name)]
        self._others: dict[str, list[tuple[str, str]]] = {}
        try:
            from app.database.connection import db
            from app.database.net_queries import get_sheet_ports_for_sheet
            if db.is_open:
                for r in db.fetchall("SELECT id, name FROM sheets ORDER BY order_index, id"):
                    if r["id"] == sheet_id:
                        continue
                    for p in get_sheet_ports_for_sheet(r["id"]):
                        if p.id != port_id:
                            self._others.setdefault(p.port_name, []).append(
                                (p.net_name.strip(), r["name"]))
        except Exception:        # no project: a plain dialog
            self._others = {}

        self._port_combo = QComboBox()
        self._port_combo.setEditable(True)
        self._port_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        for name in sorted(self._others, key=str.lower):
            where = self._others[name]
            self._port_combo.addItem(name)
            nets = sorted({n for n, _s in where})
            self._port_combo.setItemData(self._port_combo.count() - 1,
                                         f"net {', '.join(nets)} — on {', '.join(s for _n, s in where)}",
                                         Qt.ItemDataRole.ToolTipRole)
        self._port_combo.setCurrentIndex(-1)
        line = self._port_combo.lineEdit()
        assert line is not None
        self._port_name: QLineEdit = line
        self._port_name.setPlaceholderText("choose a port on another sheet, or type a new name")
        self._net_name  = QLineEdit()
        self._direction = QComboBox()
        self._direction.addItems(["bidir", "in", "out"])
        # What the far side shows (§121): the matching ports' zones, or the port name.
        from app.models.net import PORT_SHOWS_NAME, PORT_SHOWS_ZONE
        self._shows = QComboBox()
        self._shows.addItem("Zones of the matching ports (e.g. 3.F8)", PORT_SHOWS_ZONE)
        self._shows.addItem("Port name", PORT_SHOWS_NAME)
        self._joins = QLabel("")
        self._joins.setWordWrap(True)
        self._port_name.textChanged.connect(lambda _t: self._update())
        self._net_name.textChanged.connect(lambda _t: self._update())

        hint = QLabel(
            "<i>Matching port names on different sheets are electrically connected.</i>"
        )
        hint.setTextFormat(Qt.TextFormat.RichText)
        hint.setStyleSheet("color: grey;")
        hint.setWordWrap(True)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("Port name *:", self._port_combo)
        form.addRow("", self._joins)
        form.addRow("Net name:",    self._net_name)
        form.addRow("Direction:",   self._direction)
        form.addRow("Shows:",       self._shows)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(buttons)
        self._update()

    def set_values(self, port_name: str, net_name: str, direction: str, shows: str = "") -> None:
        """Pre-fill for editing an existing port."""
        if shows:
            self._shows.setCurrentIndex(max(0, self._shows.findData(shows)))
        self.setWindowTitle(f"{APP_NAME} — Edit Sheet Port")
        self._port_name.setText(port_name)
        self._current_net = net_name.strip()     # shown as the placeholder: empty keeps it
        self._net_name.setText("")
        self._direction.setCurrentText(direction)
        self._update()

    # ── What the name connects to ─────────────────────────────────────────────

    def partners(self) -> list[tuple[str, str]]:
        """[(net, sheet)] of the ports on other sheets with this name."""
        return self._others.get(self.port_name, [])

    def partner_net(self) -> str:
        """The matching ports' net, if they agree on one."""
        nets = {n for n, _s in self.partners()} - {""}
        return nets.pop() if len(nets) == 1 else ""

    def _update(self) -> None:
        partners = self.partners()
        if not self.port_name:
            self._joins.setText("")
        elif partners:
            sheets = ", ".join(sorted({s for _n, s in partners}))
            net = self.partner_net()
            self._joins.setText(f"Connects to {sheets}" + (f" — net {net}" if net else "") + ".")
        else:
            self._joins.setText("A new port (no port of this name on another sheet yet).")
        self._joins.setStyleSheet("color: #2E7D32;" if partners else "color: grey;")
        net = self.partner_net()
        if net and self._current_net and net != self._current_net:
            self._net_name.setPlaceholderText(f"{net} (the connection's net; now {self._current_net})")
        elif self._current_net:
            self._net_name.setPlaceholderText(f"keeps {self._current_net}")
        elif net:
            self._net_name.setPlaceholderText(f"the wire's net, else {net} (the connection's)")
        else:
            self._net_name.setPlaceholderText("the net of the wire it is put on")

    # ── Values ────────────────────────────────────────────────────────────────

    @property
    def port_name(self) -> str:
        return self._port_name.text().strip()

    @property
    def net_typed(self) -> bool:
        """A net name was typed (else the port takes its wire's / the connection's)."""
        return bool(self._net_name.text().strip())

    @property
    def net_name(self) -> str:
        """The net typed; empty: taken from the wire (never the port name, §118)."""
        return self._net_name.text().strip()

    @property
    def direction(self) -> str:
        return self._direction.currentText()

    @property
    def shows(self) -> str:
        """'zone' or 'name': what the far side of the port shows."""
        return str(self._shows.currentData())

    def _accept(self) -> None:
        if not self.port_name:
            self._port_name.setFocus()
            return
        self.accept()
