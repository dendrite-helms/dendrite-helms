# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Net List Panel.
Every net in the project, with its wires underneath: from/to pins, wire
type, the terminal at each end, design current and any violations.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMenu, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from app.database.harness_queries import all_wire_routes
from app.database.wire_type_queries import get_net_wire_list
from app.models.project import project

_HEADERS = ["Net / Wire", "Sheet", "From", "To", "Wire Type", "Harness", "Length",
            "From Terminal", "To Terminal", "Current", "Issues"]
(_C_NAME, _C_SHEET, _C_FROM, _C_TO, _C_TYPE, _C_HARNESS, _C_LENGTH,
 _C_FROM_T, _C_TO_T, _C_CURRENT, _C_ISSUES) = range(len(_HEADERS))

_ROLE_NET = Qt.ItemDataRole.UserRole          # net name, on net rows
_ROLE_WIRE = Qt.ItemDataRole.UserRole + 1     # (segment_id, sheet_id), on wire rows
_ROLE_SHOW = Qt.ItemDataRole.UserRole + 2     # (harness id or None, [("wire", connection id), …])
_ISSUE_COLOR = QColor("#B85C00")
_VERIFY_COLOR = QColor("#D08000")   # a default jumper length: "Default — verify"


def merge_named_nets(nets: list[dict]) -> list[dict]:
    """
    One entry per electrical net. Nets on different sheets with the same
    deliberate name (from net labels, sheet ports or typed by the user) are
    one net (spec §8.1: same net name on any sheet = connected). Automatic
    names (Net1, …) are sheet-local and never merged.
    """
    merged: dict[object, dict] = {}
    for net in nets:
        key: object = (net["net_name"] if net.get("name_source") != "auto"
                       else ("auto", net["net_id"]))
        entry = merged.get(key)
        if entry is None:
            merged[key] = entry = {**net, "wires": [], "sheet_ids": []}
        entry["wires"] = entry["wires"] + net["wires"]
        if net["sheet_id"] not in entry["sheet_ids"]:
            entry["sheet_ids"].append(net["sheet_id"])
    return sorted(merged.values(), key=lambda n: n["net_name"])


class NetListPanel(QWidget):
    """
    Net list shown in the Project Navigator. Double-clicking a net or a wire
    shows it on its logical sheet, whichever sheet is open (show_requested,
    as in the BOM tab); right-click offers the harness sheet and Wire
    Properties (wire_activated).
    """

    net_selected = Signal(str)            # net_name
    wire_activated = Signal(int, int)     # segment_id, sheet_id: Wire Properties
    show_requested = Signal(object, list, str)   # harness id or None, refs, "logical" / "harness"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter nets…")
        self._search.textChanged.connect(self._filter)
        layout.addWidget(self._search)

        self._tree = QTreeWidget()
        self._tree.setColumnCount(len(_HEADERS))
        self._tree.setHeaderLabels(_HEADERS)
        self._tree.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self._tree.header().setStretchLastSection(True)
        self._tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._tree.setAlternatingRowColors(True)
        self._tree.itemSelectionChanged.connect(self._on_selection)
        self._tree.itemDoubleClicked.connect(self._on_double_click)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._context_menu)
        layout.addWidget(self._tree)

        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("↺ Refresh")
        refresh_btn.clicked.connect(self.reload)
        btn_row.addWidget(refresh_btn)
        btn_row.addStretch()
        self._count_label = QLabel("")
        self._count_label.setStyleSheet("color: grey;")
        btn_row.addWidget(self._count_label)
        layout.addLayout(btn_row)

    def reload(self) -> None:
        self._tree.clear()
        if not project.is_open:
            self._count_label.setText("")
            return

        sheets = {s["id"]: s["name"] for s in project.get_sheets()}
        nets = merge_named_nets(get_net_wire_list())
        from app.database.wires import ensure_wire_numbers, wire_label
        numbers = ensure_wire_numbers()
        routes = all_wire_routes()
        n_wires = n_issues = 0
        for net in nets:
            on = [sheets.get(sid, "?") for sid in net["sheet_ids"] if sid]
            sheet_name = (on[0] if len(on) == 1 else f"{len(on)} sheets: {', '.join(on)}"
                          if on else "Project-wide")
            net_item = QTreeWidgetItem([net["net_name"], sheet_name])
            net_item.setData(_C_NAME, _ROLE_NET, net["net_name"])
            net_item.setData(_C_NAME, _ROLE_SHOW, (None, [("wire", w["connection"].id) for w in net["wires"]]))
            net_item.setToolTip(_C_NAME, "Double-click to show the net's wires on their sheet")
            font = net_item.font(_C_NAME)
            font.setBold(True)
            net_item.setFont(_C_NAME, font)
            wires = net["wires"]
            net_item.setText(_C_FROM, f"{len(wires)} wire{'s' if len(wires) != 1 else ''}")
            net_issues = 0
            for i, w in enumerate(wires, 1):
                conn = w["connection"]
                current = f"{conn.expected_current_a:g} A" if conn.expected_current_a else ""
                issues = "; ".join(w["violations"])
                child = QTreeWidgetItem([
                    wire_label(numbers.get(conn.id)) or f"Wire {i}", sheets.get(conn.sheet_id, ""),
                    w["from_label"], w["to_label"],
                    w["wire_type"],
                    w["harness"],
                    routes[conn.id].text if conn.id in routes else "",
                    self._terminal_text(w["from_terminal"], conn.from_terminal_source),
                    self._terminal_text(w["to_terminal"], conn.to_terminal_source),
                    current, issues,
                ])
                route = routes.get(conn.id)
                if route is not None:
                    child.setToolTip(_C_LENGTH, route.message or "Sum of the segments it runs through")
                    if route.needs_verify:
                        child.setForeground(_C_LENGTH, QBrush(_VERIFY_COLOR))
                    elif route.length_mm is None:
                        child.setForeground(_C_LENGTH, QBrush(_ISSUE_COLOR))
                if w["segment_id"]:
                    child.setData(_C_NAME, _ROLE_WIRE, (w["segment_id"], conn.sheet_id))
                    child.setData(_C_NAME, _ROLE_SHOW, (w.get("harness_id"), [("wire", conn.id)]))
                    child.setToolTip(_C_NAME, "Double-click to show the wire on its sheet; "
                                              "right-click for Wire Properties")
                if issues:
                    child.setForeground(_C_ISSUES, QBrush(_ISSUE_COLOR))
                    child.setToolTip(_C_ISSUES, "\n".join(w["violations"]))
                    net_issues += 1
                net_item.addChild(child)
            if net_issues:
                net_item.setText(_C_ISSUES, f"{net_issues} wire(s) with issues")
                net_item.setForeground(_C_ISSUES, QBrush(_ISSUE_COLOR))
            n_wires += len(wires)
            n_issues += net_issues
            self._tree.addTopLevelItem(net_item)
            net_item.setExpanded(True)

        summary = f"{len(nets)} net{'s' if len(nets) != 1 else ''}, {n_wires} wire{'s' if n_wires != 1 else ''}"
        if n_issues:
            summary += f", {n_issues} with issues"
        self._count_label.setText(summary)
        self._filter(self._search.text())

    @staticmethod
    def _terminal_text(name: str, source: str) -> str:
        if source == "manual":
            return f"{name} (manual)"
        return name

    def _on_selection(self) -> None:
        items = self._tree.selectedItems()
        if not items:
            return
        item = items[0]
        top = item.parent() or item
        self.net_selected.emit(top.data(_C_NAME, _ROLE_NET))

    def _on_double_click(self, item: QTreeWidgetItem, _column: int) -> None:
        show = item.data(_C_NAME, _ROLE_SHOW)
        if show and show[1]:
            self.show_requested.emit(show[0], list(show[1]), "logical")

    def _exec_menu(self, menu: QMenu, at) -> object:
        """Show a context menu and return the chosen action (one place, so tests can choose)."""
        return menu.exec(at)

    def _context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        show = item.data(_C_NAME, _ROLE_SHOW) if item is not None else None
        if not show or not show[1]:
            return
        wire = item.data(_C_NAME, _ROLE_WIRE)   # type: ignore[union-attr]
        menu = QMenu(self)
        on_logical = menu.addAction("Show on Logical Sheet")
        on_harness = menu.addAction("Show on Harness Sheet")
        on_harness.setEnabled(show[0] is not None)
        props = None
        if wire:
            menu.addSeparator()
            props = menu.addAction("Wire Properties…")
        chosen = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
        if chosen is on_logical:
            self.show_requested.emit(show[0], list(show[1]), "logical")
        elif chosen is on_harness:
            self.show_requested.emit(show[0], list(show[1]), "harness")
        elif props is not None and chosen is props:
            self.wire_activated.emit(*wire)

    def _filter(self, text: str) -> None:
        text = text.lower()
        for i in range(self._tree.topLevelItemCount()):
            item = self._tree.topLevelItem(i)
            if item is not None:
                item.setHidden(bool(text) and text not in item.text(_C_NAME).lower())
