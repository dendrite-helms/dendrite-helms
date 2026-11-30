# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — report previews in the Project Navigator (Phase 7b):
BOM (a harness / a section / infrastructure), Wire List, Segments.
The data comes from app/database/report_queries; exports follow in 7c.

Double-click a row to show what it counts on a sheet (as in the Device
Tree): a harness report on its harness sheet, devices and wires outside a
harness on their logical sheet. Right-click chooses the sheet.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QHeaderView, QLabel, QMenu, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from app.database import report_queries as rq
from app.database.connection import db

_WARN = QColor("#B85C00")
_ROLE_REFS = Qt.ItemDataRole.UserRole + 1     # what a row counts: [("instance", id), …]
_ROLE_ROW = Qt.ItemDataRole.UserRole + 2      # wire list: index into .rows (survives sorting)

# Where to show: the report's own choice (a harness report: its harness
# sheet), or the sheet chosen on right-click.
SHOW_AUTO, SHOW_HARNESS, SHOW_LOGICAL = "auto", "harness", "logical"


def _fmt(q: float | None) -> str:
    return "" if q is None else f"{q:g}"


def _picker_row(parent_layout: QVBoxLayout, label: str) -> tuple[QComboBox, QLabel, QHBoxLayout]:
    row = QHBoxLayout()
    row.addWidget(QLabel(label))
    combo = QComboBox()
    combo.setMinimumWidth(260)
    row.addWidget(combo)
    row.addStretch()
    summary = QLabel("")
    summary.setStyleSheet("color: grey;")
    row.addWidget(summary)
    parent_layout.addLayout(row)
    return combo, summary, row


class BomPanel(QWidget):
    """Bill of materials: lines per part, the counted pieces nested under each."""

    show_requested = Signal(object, list, str)   # harness id or None, refs, SHOW_*
    export_requested = Signal(object, bool)      # harness id or None, infrastructure

    # Value and Rating (§175) are shown only when a line of the BOM has one.
    COLUMNS = ["Part number", "Name", "Value", "Rating", "Internal P/N", "Description", "Qty", "Unit", "Note"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self._combo, self._summary, row = _picker_row(layout, "BOM:")
        expand = QPushButton("Expand All")
        expand.clicked.connect(lambda: self._tree.expandAll())
        collapse = QPushButton("Collapse Pieces")
        collapse.clicked.connect(self._collapse_pieces)
        row.insertWidget(2, expand)
        row.insertWidget(3, collapse)
        export = QPushButton("Export…")
        export.setToolTip("Export BOM and Manufacturing workbooks (Excel, CSV, PDF) for the chosen harnesses")
        export.clicked.connect(self._request_export)
        row.insertWidget(4, export)
        self._tree = QTreeWidget()
        self._tree.setColumnCount(len(self.COLUMNS))
        self._tree.setHeaderLabels(self.COLUMNS)
        self._tree.setAlternatingRowColors(True)
        self._tree.header().setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self._tree.setToolTip("Double-click a line or a piece to show it on its sheet; "
                              "right-click to choose the sheet.")
        self._tree.itemDoubleClicked.connect(self._on_double_click)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._context_menu)
        layout.addWidget(self._tree)
        self._combo.currentIndexChanged.connect(lambda _i: self.show_bom())
        # A line opened: its pieces ("TP1.1 → A20-C2:1") are in the Name column — wide enough for them.
        self._tree.itemExpanded.connect(lambda _item: self._tree.resizeColumnToContents(1))
        self._harness_id: int | None = None

    def reload(self) -> None:
        """Refill the choices (keeping the current one) and show it."""
        current = self._combo.currentData()
        self._combo.blockSignals(True)
        self._combo.clear()
        for r in db.fetchall("SELECT id, name FROM harnesses ORDER BY order_index, name"):
            self._combo.addItem(f"Harness — {r['name']}", ("harness", r["id"]))
        for r in db.fetchall("SELECT id, name FROM vehicle_sections ORDER BY order_index, name"):
            self._combo.addItem(f"Section — {r['name']}", ("section", r["id"]))
        self._combo.addItem("Infrastructure — all devices", ("infrastructure", 0))
        if db.fetchone("SELECT 1 FROM component_instances ci JOIN components c ON c.id = ci.component_id "
                       "WHERE c.component_type = 'test_contact' AND ci.harness_id IS NULL"):
            self._combo.addItem("Test material — test contacts in no harness", ("test", 0))   # §169
        idx = self._combo.findData(current) if current is not None else 0
        self._combo.setCurrentIndex(max(idx, 0))
        self._combo.blockSignals(False)
        self.show_bom()

    def current_bom(self) -> rq.Bom | None:
        choice = self._combo.currentData()
        if choice is None:
            return None
        kind, ident = choice
        if kind == "harness":
            return rq.harness_bom(ident)
        if kind == "section":
            return rq.section_bom(ident)
        if kind == "test":
            return rq.test_material_bom()
        return rq.infrastructure_bom()

    def show_bom(self) -> None:
        self._tree.clear()
        bom = self.current_bom()
        self._harness_id = bom.harness_id if bom is not None else None
        if bom is None:
            self._summary.setText("")
            return
        warn_lines = 0
        for col in (2, 3):
            self._tree.setColumnHidden(col, not bom.has_values)
        for category in bom.categories():
            head = QTreeWidgetItem([category])
            font = QFont(head.font(0))
            font.setBold(True)
            head.setFont(0, font)
            self._tree.addTopLevelItem(head)
            for line in bom.in_category(category):
                item = QTreeWidgetItem([line.part_number, line.name, line.value, line.rating,
                                        line.internal_part_number, line.description,
                                        _fmt(line.quantity), line.unit, line.note])
                item.setTextAlignment(6, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                item.setData(0, _ROLE_REFS, [p.ref for p in line.pieces if p.ref])
                if line.warn:
                    warn_lines += 1
                    for col in range(len(self.COLUMNS)):
                        item.setForeground(col, QBrush(_WARN))
                for piece in line.pieces:
                    child = QTreeWidgetItem(["", piece.text, "", "", "", "", _fmt(piece.quantity),
                                             line.unit if piece.quantity is not None else "", ""])
                    child.setTextAlignment(6, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    child.setData(0, _ROLE_REFS, [piece.ref] if piece.ref else [])
                    if piece.warn:
                        for col in range(len(self.COLUMNS)):
                            child.setForeground(col, QBrush(_WARN))
                    item.addChild(child)
                head.addChild(item)
            head.setExpanded(True)
        for col in range(7):
            self._tree.resizeColumnToContents(col)
        n = len(bom.lines)
        self._summary.setText(f"{n} line{'s' if n != 1 else ''}"
                              + (f", {warn_lines} with notes" if warn_lines else ""))

    def _request_export(self) -> None:
        choice = self._combo.currentData() or ("", 0)
        self.export_requested.emit(choice[1] if choice[0] == "harness" else None,
                                   choice[0] in ("section", "infrastructure"))

    def _on_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        refs = item.data(0, _ROLE_REFS)
        if refs:                      # a category row has none
            self.show_requested.emit(self._harness_id, list(refs), SHOW_AUTO)

    def _exec_menu(self, menu: QMenu, at) -> object:
        """Show a context menu and return the chosen action (one place, so tests can choose)."""
        return menu.exec(at)

    def _context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        refs = list(item.data(0, _ROLE_REFS) or []) if item is not None else []
        if not refs:
            return
        menu = QMenu(self)
        on_harness = menu.addAction("Show on Harness Sheet")
        on_harness.setEnabled(self._harness_id is not None)
        on_logical = menu.addAction("Show on Logical Sheet")
        on_logical.setEnabled(any(r[0] in ("instance", "wire") for r in refs))
        chosen = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
        if chosen is on_harness:
            self.show_requested.emit(self._harness_id, refs, SHOW_HARNESS)
        elif chosen is on_logical:
            self.show_requested.emit(self._harness_id, refs, SHOW_LOGICAL)

    def _collapse_pieces(self) -> None:
        for i in range(self._tree.topLevelItemCount()):
            head = self._tree.topLevelItem(i)
            if head is None:
                continue
            head.setExpanded(True)
            for j in range(head.childCount()):
                head.child(j).setExpanded(False)


class WireListPanel(QWidget):
    """Every physical wire: ends, type, length and its source, capacity, voltage drop."""

    wire_activated = Signal(int, int)   # segment id, sheet id: Wire Properties (right-click)
    wire_shown = Signal(object, str)    # the WireRow, SHOW_*: show it on a sheet (double-click)
    export_requested = Signal(object, bool)

    COLUMNS = ["Wire", "Net", "Harness", "From", "To", "Kind", "Wire type", "mm²", "Colour",
               "Length (mm)", "Length source", "Capacity (A)", "Current (A)", "Voltage drop (V)",
               "Cable", "Conductor"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self._combo, self._summary, row = _picker_row(layout, "Wires:")
        export = QPushButton("Export…")
        export.setToolTip("Export a harness's BOM and Manufacturing workbooks (the Wire List is in both)")
        export.clicked.connect(self._request_export)
        row.insertWidget(2, export)
        self._tree = QTreeWidget()
        self._tree.setColumnCount(len(self.COLUMNS))
        self._tree.setHeaderLabels(self.COLUMNS)
        self._tree.setRootIsDecorated(False)
        self._tree.setAlternatingRowColors(True)
        self._tree.setSortingEnabled(True)
        self._tree.setToolTip("Double-click a wire to show it on its sheet; right-click for "
                              "the other sheet and Wire Properties.")
        self._tree.itemDoubleClicked.connect(self._on_double_click)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._context_menu)
        layout.addWidget(self._tree)
        self._combo.currentIndexChanged.connect(lambda _i: self.show_list())
        self.rows: list[rq.WireRow] = []

    def reload(self) -> None:
        current = self._combo.currentData()
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItem("All wires", ("all", 0))
        for r in db.fetchall("SELECT id, name FROM harnesses ORDER BY order_index, name"):
            self._combo.addItem(f"Harness — {r['name']}", ("harness", r["id"]))
        self._combo.addItem("Not in a harness", ("none", 0))
        idx = self._combo.findData(current) if current is not None else 0
        self._combo.setCurrentIndex(max(idx, 0))
        self._combo.blockSignals(False)
        self.show_list()

    def show_list(self) -> None:
        self._tree.setSortingEnabled(False)
        self._tree.clear()
        choice = self._combo.currentData() or ("all", 0)
        kind, ident = choice
        self.rows = (rq.wire_list(ident) if kind == "harness" else
                     rq.wire_list(only_without_harness=True) if kind == "none" else rq.wire_list())
        warn = 0
        for index, r in enumerate(self.rows):
            item = QTreeWidgetItem([
                r.wire_id, r.net, r.harness, r.from_end, r.to_end, "Jumper" if r.jumper else "",
                r.wire_type, _fmt(r.cross_section), r.colour, _fmt(r.length_mm), r.length_source,
                _fmt(r.capacity_a), _fmt(r.current_a), _fmt(r.voltage_drop_v), r.cable, r.conductor])
            item.setData(0, Qt.ItemDataRole.UserRole, (r.segment_id, r.sheet_id))
            item.setData(0, _ROLE_ROW, index)
            if r.warn:
                warn += 1
                for col in (6, 9, 10, 11, 12):
                    item.setForeground(col, QBrush(_WARN))
            if not r.wire_type:
                item.setText(6, "(no wire type)")
            self._tree.addTopLevelItem(item)
        self._tree.setSortingEnabled(True)
        self._tree.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        for col in range(len(self.COLUMNS)):
            self._tree.resizeColumnToContents(col)
        n = len(self.rows)
        self._summary.setText(f"{n} wire{'s' if n != 1 else ''}" + (f", {warn} with notes" if warn else ""))

    def _request_export(self) -> None:
        kind, ident = self._combo.currentData() or ("all", 0)
        self.export_requested.emit(ident if kind == "harness" else None, False)

    def _row(self, item: QTreeWidgetItem | None) -> rq.WireRow | None:
        index = item.data(0, _ROLE_ROW) if item is not None else None
        return self.rows[index] if index is not None and 0 <= index < len(self.rows) else None

    def _on_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        row = self._row(item)
        if row is not None and row.segment_id:
            self.wire_shown.emit(row, SHOW_AUTO)

    def _exec_menu(self, menu: QMenu, at) -> object:
        """Show a context menu and return the chosen action (one place, so tests can choose)."""
        return menu.exec(at)

    def _context_menu(self, pos) -> None:
        row = self._row(self._tree.itemAt(pos))
        if row is None or not row.segment_id:
            return
        menu = QMenu(self)
        on_harness = menu.addAction("Show on Harness Sheet")
        on_harness.setEnabled(row.harness_id is not None)
        on_logical = menu.addAction("Show on Logical Sheet")
        menu.addSeparator()
        props = menu.addAction("Wire Properties…")
        chosen = self._exec_menu(menu, self._tree.viewport().mapToGlobal(pos))
        if chosen is on_harness:
            self.wire_shown.emit(row, SHOW_HARNESS)
        elif chosen is on_logical:
            self.wire_shown.emit(row, SHOW_LOGICAL)
        elif chosen is props:
            self.wire_activated.emit(row.segment_id, row.sheet_id)


class SegmentPanel(QWidget):
    """Per harness: each segment with its from / to node, length and the wires through it."""

    show_requested = Signal(object, list, str)   # harness id, [("segment", id)], SHOW_*
    export_requested = Signal(object, bool)

    COLUMNS = ["Segment", "From", "To", "Length (mm)", "Wires", "Wire IDs"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self._combo, self._summary, row = _picker_row(layout, "Harness:")
        export = QPushButton("Export…")
        export.setToolTip("Export the harness's workbooks (Segments are in the Manufacturing workbook)")
        export.clicked.connect(lambda: self.export_requested.emit(self._combo.currentData(), False))
        row.insertWidget(2, export)
        self._tree = QTreeWidget()
        self._tree.setColumnCount(len(self.COLUMNS))
        self._tree.setHeaderLabels(self.COLUMNS)
        self._tree.setRootIsDecorated(False)
        self._tree.setAlternatingRowColors(True)
        self._tree.header().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self._tree.setToolTip("Double-click a segment to show it on the harness sheet.")
        self._tree.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self._tree)
        self._combo.currentIndexChanged.connect(lambda _i: self.show_report())
        self.rows: list[rq.SegmentRow] = []

    def reload(self) -> None:
        current = self._combo.currentData()
        self._combo.blockSignals(True)
        self._combo.clear()
        for r in db.fetchall("SELECT h.id, h.name FROM harnesses h WHERE EXISTS "
                             "(SELECT 1 FROM sheets s WHERE s.harness_id = h.id) ORDER BY h.order_index, h.name"):
            self._combo.addItem(r["name"], r["id"])
        idx = self._combo.findData(current) if current is not None else 0
        self._combo.setCurrentIndex(max(idx, 0))
        self._combo.blockSignals(False)
        self.show_report()

    def show_report(self) -> None:
        self._tree.clear()
        hid = self._combo.currentData()
        self.rows = rq.segment_report(hid) if hid is not None else []
        for r in self.rows:
            item = QTreeWidgetItem([r.label, r.from_node, r.to_node,
                                    _fmt(r.length_mm) if r.length_mm is not None else "not set",
                                    str(len(r.wires)), ", ".join(r.wires)])
            item.setData(0, _ROLE_REFS, [("segment", r.segment_id)])
            if r.length_mm is None:
                item.setForeground(3, QBrush(_WARN))
            self._tree.addTopLevelItem(item)
        for col in range(5):
            self._tree.resizeColumnToContents(col)
        self._summary.setText(f"{len(self.rows)} segments" if hid is not None
                              else "No harness has a harness sheet yet.")

    def _on_double_click(self, item: QTreeWidgetItem, _col: int) -> None:
        hid = self._combo.currentData()
        refs = item.data(0, _ROLE_REFS)
        if hid is not None and refs:
            self.show_requested.emit(hid, list(refs), SHOW_HARNESS)
