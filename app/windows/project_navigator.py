# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Project Navigator / Report Viewer Window.
Live tabs: Nets, Warnings (Phase 3), BOM, Wire List and Segments (Phase 7b,
report_panels). Versions and Modules are stubs for Phases 10 / 11.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel, QMainWindow, QTabWidget, QWidget,
)

from app.utils.settings import app_settings
from app.utils.constants import APP_NAME


class ProjectNavigatorWindow(QMainWindow):
    """Third window: net list, DRC warnings, BOMs, export controls."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Project Navigator")
        self.setMinimumSize(680, 520)

        self._build_ui()
        self._restore_state()
        self._net_list.reload()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self._tabs = QTabWidget()

        # ── Tab 1: Net list (LIVE) ────────────────────────────────────────────
        from app.windows.panels.net_list_panel import NetListPanel
        self._net_list = NetListPanel()
        self._net_list.wire_activated.connect(self._on_wire_activated)
        self._net_list.show_requested.connect(self._on_show_requested)
        self._tabs.addTab(self._net_list, "Nets")

        # ── Tab 2: Warnings / DRC (LIVE) ─────────────────────────────────────
        self._warnings_panel = self._build_warnings_tab()
        self._tabs.addTab(self._warnings_panel, "Warnings")

        # ── Tabs 3–5: BOM, Wire List, Segments (Phase 7b) ─────────────────────
        from app.windows.panels.report_panels import BomPanel, SegmentPanel, WireListPanel
        self._bom = BomPanel()
        self._bom.show_requested.connect(self._on_show_requested)
        self._bom.export_requested.connect(self._on_export_requested)
        self._tabs.addTab(self._bom, "BOM")
        self._wire_list = WireListPanel()
        self._wire_list.wire_activated.connect(self._on_wire_activated)
        self._wire_list.wire_shown.connect(self._on_wire_shown)
        self._wire_list.export_requested.connect(self._on_export_requested)
        self._tabs.addTab(self._wire_list, "Wire List")
        self._segments = SegmentPanel()
        self._segments.show_requested.connect(self._on_show_requested)
        self._segments.export_requested.connect(self._on_export_requested)
        self._tabs.addTab(self._segments, "Segments")

        # ── Tab 5: Versions (Phase 10 stub) ───────────────────────────────────
        self._tabs.addTab(self._stub(
            "Sheet Version History",
            "Per-sheet version log with author, timestamp, change note, "
            "and rollback controls.",
            10,
        ), "Versions")

        # ── Tab 6: Modules (Phase 11 stub) ────────────────────────────────────
        self._tabs.addTab(self._stub(
            "Module Versions",
            "Imported modules with current version, import date, "
            "and update availability.",
            11,
        ), "Modules")

        self.setCentralWidget(self._tabs)
        self._tabs.currentChanged.connect(self._on_tab_changed)

    def _stub(self, title: str, description: str, phase: int) -> QWidget:
        label = QLabel(
            f"<h3>{title}</h3>"
            f"<p>{description}</p>"
            f"<p><i>Available from Phase {phase}.</i></p>"
        )
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setTextFormat(Qt.TextFormat.RichText)
        return label

    def _build_warnings_tab(self) -> QWidget:
        from PySide6.QtWidgets import (
            QVBoxLayout, QHBoxLayout, QPushButton,
            QTreeWidget, QHeaderView,
        )

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(4, 4, 4, 4)

        btn_row = QHBoxLayout()
        run_btn = QPushButton("▶  Run DRC")
        run_btn.clicked.connect(self._run_drc)
        btn_row.addWidget(run_btn)
        btn_row.addStretch()
        self._drc_summary = QLabel("")
        self._drc_summary.setStyleSheet("color: grey;")
        btn_row.addWidget(self._drc_summary)
        layout.addLayout(btn_row)

        self._drc_tree = QTreeWidget()
        self._drc_tree.setColumnCount(3)
        self._drc_tree.setHeaderLabels(["Severity", "Rule", "Message"])
        self._drc_tree.header().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self._drc_tree.setAlternatingRowColors(True)
        layout.addWidget(self._drc_tree)

        return w

    # ── Tab activation ────────────────────────────────────────────────────────

    def reload_nets(self) -> None:
        """Called by the main window whenever wires or nets change: the open tab follows."""
        self._net_list.reload()
        self._reload_report(self._tabs.currentWidget())

    def reload_all(self) -> None:
        """After undo / redo: everything shown is read again."""
        self.reload_nets()

    def _reload_report(self, widget) -> None:
        if widget in (self._bom, self._wire_list, self._segments):
            widget.reload()

    def _on_wire_activated(self, segment_id: int, sheet_id: int) -> None:
        open_props = getattr(self.parent(), "open_wire_properties", None)
        if open_props is not None:
            open_props(segment_id, sheet_id)

    def _on_show_requested(self, harness_id, refs: list, where: str) -> None:
        show = getattr(self.parent(), "show_report_items", None)
        if show is not None:
            show(harness_id, refs, where)

    def _on_export_requested(self, harness_id, infrastructure: bool) -> None:
        open_export = getattr(self.parent(), "open_export_dialog", None)
        if open_export is not None:
            open_export(harness_id, infrastructure, self)

    def _on_wire_shown(self, row, where: str) -> None:
        show = getattr(self.parent(), "show_report_items", None)
        if show is not None:
            show(row.harness_id, [("wire", row.connection_id)], where)

    def _on_tab_changed(self, index: int) -> None:
        widget = self._tabs.widget(index)
        if widget is self._net_list:
            self._net_list.reload()
        else:
            self._reload_report(widget)

    # ── DRC ───────────────────────────────────────────────────────────────────

    def _run_drc(self) -> None:
        from PySide6.QtWidgets import QTreeWidgetItem
        from app.models.project import project
        from app.database.net_queries import run_basic_drc

        self._drc_tree.clear()

        if not project.is_open:
            self._drc_summary.setText("No project open.")
            return

        all_violations = []
        for sheet in project.get_sheets():
            all_violations.extend(run_basic_drc(sheet["id"]))

        if not all_violations:
            self._drc_summary.setText("✓ No violations")
            self._drc_summary.setStyleSheet("color: green;")
            return

        errors   = [v for v in all_violations if v.severity == "error"]
        warnings = [v for v in all_violations if v.severity == "warning"]

        self._drc_summary.setText(
            f"{len(errors)} error(s),  {len(warnings)} warning(s)"
        )
        self._drc_summary.setStyleSheet("color: red;" if errors else "color: orange;")

        for v in all_violations:
            item = QTreeWidgetItem([
                v.severity.upper(),
                v.rule,
                v.message,
            ])
            sev_color = "#CC0000" if v.severity == "error" else "#CC6600"
            item.setForeground(0, __import__("PySide6.QtGui", fromlist=["QColor"]).QColor(sev_color))
            self._drc_tree.addTopLevelItem(item)

        self._drc_tree.resizeColumnToContents(0)
        self._drc_tree.resizeColumnToContents(1)

    # ── Persistence ───────────────────────────────────────────────────────────

    def _restore_state(self) -> None:
        settings = app_settings("ProjectNavigator")
        geo = settings.value("geometry")
        if geo:
            self.restoreGeometry(geo)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        settings = app_settings("ProjectNavigator")
        settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)
