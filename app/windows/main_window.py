# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Main Project Window.
Central window: sheet canvas, sheet list, device tree, properties panel.

Phase 4 additions:
  - Live DeviceTreePanel dock (left) — sections, harnesses, instances
  - Live PropertiesPanel dock (right) — selected instance detail
  - Component Browser "Place on Sheet" button → PLACE tool mode → InstanceDialog
  - Cross-navigation: Ctrl+click canvas → device tree highlight
  - Reverse navigation: double-click tree → jump to sheet + center
  - PlacementItem loaded from DB on sheet open
  - Draw > Place Component (I key)
"""

from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QDockWidget, QFileDialog, QLabel, QMainWindow,
    QMenu, QMessageBox, QStatusBar,
)

from app.utils.settings import app_settings
from app.canvas.sheet_canvas import SheetCanvas
from app.canvas.sheet_scene import SheetScene, SceneMode
from app.database.undo import named, undo
from app.models.project import project
from app.utils.constants import (
    APP_FULL_TITLE, APP_NAME, PROJECT_FILTER,
)
from app.windows.dialogs.new_project_dialog import NewProjectDialog
from app.windows.dialogs.new_sheet_dialog import NewSheetDialog
from app.windows.panels.sheet_list_panel import SheetListPanel
from app.windows.sheet_area import (
    LAYOUT_SINGLE, LAYOUT_TITLES, SPLIT_TARGETS, SheetArea, SheetPane, SheetView,
)

# Help → Open Example Project ▸ (§186): (menu text, file in resources/examples)
EXAMPLES = [("Trailer Lighting (tutorial)", "Trailer Lighting.dhelms"), ("Full demo (everything)", "Full Demo.dhelms")]


def problem_report_url(source_url: str, version: str, system: str, platform_module) -> str:
    """A new GitHub problem report (the bug form) with Dendrite's version and the system filled in."""
    from urllib.parse import urlencode
    if system == "darwin":
        os_name, os_version = "macOS", f"macOS {platform_module.mac_ver()[0]}"
    elif system.startswith("win"):
        os_name, os_version = "Windows", f"Windows {platform_module.release()}"
    else:
        os_name, os_version = "Linux", f"Linux {platform_module.release()}"
    query = urlencode({"template": "bug_report.yml", "os": os_name, "os_version": os_version,
                       "commit": f"Dendrite HELMS {version}"})
    return f"{source_url}/issues/new?{query}"


class MainWindow(QMainWindow):
    """The primary application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_FULL_TITLE)
        self.setMinimumSize(1280, 800)

        # Open sheets as tabs in one to four areas (design log §101). The
        # active view is the one menus, tools and the panels work on;
        # _scene, _canvas, _harness_editor and _current_sheet_id are its.
        self._area: SheetArea | None = None
        self._views: dict[int, SheetView] = {}      # sheet id → its one view
        self._active_view: SheetView | None = None
        self._last_pane: SheetPane | None = None    # where new tabs open when none is active
        self._background = False                    # rebuilding a view that is not active
        self._lead_note = ""                        # the last wire sync's device-assembly note (§145)
        self._mating_note = ""                      # "X11 not mated with X10 …" after a refused mating (§137)
        # Set while the place tool is re-placing an existing (e.g. orphaned)
        # instance rather than creating a new one.
        self._placing_instance_id: int | None = None
        # A selection on its way to another sheet (§157, windows/sheet_carry.py), and the
        # sheet a dragged selection is held over before that sheet opens.
        self._carry = None
        self._drag_hover: tuple | None = None       # (the dragging view, the sheet id under the cursor)
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.timeout.connect(self._on_drag_hover_timeout)

        # Panels (created in _build_ui; referenced for signals)
        self._device_tree_panel = None
        self._props_panel       = None

        self._build_ui()
        self._build_menus()
        self._build_tool_strip()
        self._build_status_bar()
        # Keep the title's unsaved-changes mark current (cheap: one counter).
        self._modified_timer = QTimer(self)
        self._modified_timer.timeout.connect(self._refresh_modified)
        self._modified_timer.timeout.connect(self._sync_views)   # other visible sheets follow
        self._modified_timer.timeout.connect(self._update_ai_status)   # "connected" ends after a while
        self._modified_timer.timeout.connect(self._follow_revisions)   # "B ●" appears and goes with the edits
        self._modified_timer.start(500)
        # Undo history (§147): one user action is one step. A step is closed when
        # the event that wrote to the project is over (and by the timer above,
        # for writes that do not pass through db.execute).
        from app.database.connection import db as _db
        self._step_timer = QTimer(self)
        self._step_timer.setSingleShot(True)
        self._step_timer.timeout.connect(undo.mark)
        self._modified_timer.timeout.connect(undo.mark)
        _db.on_write = self._note_write
        undo.defer = self._note_write
        undo.on_change = self._update_history_actions
        self._restore_window_state()
        self._set_project_open(False)

    # ── The active view's parts (each open sheet has its own) ───────────────

    @property
    def _scene(self) -> SheetScene | None:
        return self._active_view.scene if self._active_view is not None else None

    @_scene.setter
    def _scene(self, value: SheetScene | None) -> None:
        if self._active_view is not None:
            self._active_view.scene = value

    @property
    def _canvas(self) -> SheetCanvas | None:
        return self._active_view.canvas if self._active_view is not None else None

    @_canvas.setter
    def _canvas(self, value: SheetCanvas | None) -> None:
        if self._active_view is not None:
            self._active_view.canvas = value

    @property
    def _harness_editor(self):
        return self._active_view.harness_editor if self._active_view is not None else None

    @_harness_editor.setter
    def _harness_editor(self, value) -> None:
        if self._active_view is not None:
            self._active_view.harness_editor = value

    @property
    def _current_sheet_id(self) -> int | None:
        return self._active_view.sheet_id if self._active_view is not None else None

    @contextmanager
    def _acting_on(self, view: SheetView):
        """Run code meant for the open sheet on this view (building one that is not active)."""
        previous, self._active_view = self._active_view, view
        try:
            yield
        finally:
            self._active_view = previous

    # ─────────────────────────────────────────────────────────────────────────
    # UI CONSTRUCTION
    # ─────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self._show_welcome()

        # ── LEFT: Sheet list ──────────────────────────────────────────────────
        self._sheet_panel = SheetListPanel()
        self._sheet_panel.sheet_selected.connect(self._on_sheet_chosen)
        self._sheet_panel.sheet_add_requested.connect(self._new_sheet)
        self._sheet_panel.sheet_renamed.connect(self._rename_sheet)
        self._sheet_panel.sheet_numbers_changed.connect(self._on_sheet_numbers_changed)
        self._sheet_panel.sheet_deleted.connect(self._delete_sheet)
        self._sheet_panel.landscape_requested.connect(self._make_landscape)

        sheet_dock = QDockWidget("Sheets", self)
        sheet_dock.setObjectName("SheetsDock")
        sheet_dock.setWidget(self._sheet_panel)
        sheet_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, sheet_dock)
        self._sheet_dock = sheet_dock

        # ── LEFT: Device tree (Phase 4 — live) ───────────────────────────────
        from app.windows.panels.device_tree_panel import DeviceTreePanel
        self._device_tree_panel = DeviceTreePanel()
        self._device_tree_panel.navigate_to_instance.connect(self._navigate_to_instance)
        self._device_tree_panel.instance_selected.connect(self._on_tree_instance_selected)
        self._device_tree_panel.instances_selected.connect(self._on_tree_instances_selected)
        self._device_tree_panel.move_requested.connect(lambda ids, hid: self.move_items(ids, None, hid))
        self._device_tree_panel.harness_rename_requested.connect(self._rename_harness)
        self._device_tree_panel.item_rename_requested.connect(self._rename_item)
        self._device_tree_panel.harness_delete_requested.connect(self._delete_harness)
        self._device_tree_panel.move_everything_requested.connect(self._move_everything)
        self._device_tree_panel.place_instance_requested.connect(self._start_place_instance)
        self._device_tree_panel.wire_activated.connect(self.open_wire_properties)
        self._device_tree_panel.wire_double_clicked.connect(self._on_tree_wire_double_clicked)
        self._device_tree_panel.navigate_to_placement.connect(self._navigate_to_placement)
        self._device_tree_panel.instances_deleted.connect(self._on_instances_deleted)
        self._device_tree_panel.accessory_activated.connect(self._show_accessory)
        self._device_tree_panel.accessory_edit_requested.connect(self._edit_accessory)
        self._device_tree_panel.accessories_deleted.connect(self._on_accessories_deleted)
        self._device_tree_panel.wires_changed.connect(self._on_tree_wires_changed)

        device_dock = QDockWidget("Device Tree", self)
        device_dock.setObjectName("DeviceTreeDock")
        device_dock.setWidget(self._device_tree_panel)
        device_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, device_dock)
        self.tabifyDockWidget(sheet_dock, device_dock)
        sheet_dock.raise_()
        self._device_dock = device_dock

        # ── RIGHT: Properties (Phase 4 — live) ───────────────────────────────
        from app.windows.panels.properties_panel import PropertiesPanel
        self._props_panel = PropertiesPanel()
        self._props_panel.instance_updated.connect(self._on_instance_updated)
        self._props_panel.assign_requested.connect(self._on_props_assign)
        self._props_panel.current_sheet = lambda: self._current_sheet_id
        self._props_panel.nets_changed.connect(self._on_props_nets_changed)
        self._props_panel.wires_changed.connect(self._on_props_wires_changed)
        self._props_panel.wire_properties_requested.connect(self._edit_wire_properties)

        props_dock = QDockWidget("Properties", self)
        props_dock.setObjectName("PropertiesDock")
        props_dock.setWidget(self._props_panel)
        props_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, props_dock)
        self._props_dock = props_dock

        # ── RIGHT, below Properties: History (§147) ──────────────────────────
        from app.windows.panels.history_panel import HistoryPanel
        self._history_panel = HistoryPanel()
        self._history_panel.move_requested.connect(
            lambda back, forward: self.undo_steps(back) if back else self.redo_steps(forward))
        history_dock = QDockWidget("History", self)
        history_dock.setObjectName("HistoryDock")
        history_dock.setWidget(self._history_panel)
        history_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, history_dock)
        self.splitDockWidget(props_dock, history_dock, Qt.Orientation.Vertical)
        self._history_dock = history_dock

        # ── RIGHT, beside History: Claude Code Changes (§152) ────────────────
        from app.windows.panels.ai_changes_panel import AiChangesPanel
        self._ai_changes_panel = AiChangesPanel()
        self._ai_changes_panel.undo_requested.connect(self.undo_steps)
        self._ai_changes_panel.show_requested.connect(self._show_ai_change)
        changes_dock = QDockWidget("Claude Code Changes", self)
        changes_dock.setObjectName("AiChangesDock")
        changes_dock.setWidget(self._ai_changes_panel)
        changes_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, changes_dock)
        self.tabifyDockWidget(history_dock, changes_dock)
        history_dock.raise_()
        changes_dock.hide()                  # shown when Claude Code makes its first change set
        self._ai_changes_dock = changes_dock

        # ── RIGHT, under Properties: the 3D Model of the selected item's part (§163) ──
        from app.windows.panels.model_panel import ModelPanel
        self._model_panel = ModelPanel()
        self._props_panel.shown_instance.connect(self._model_panel.show_instance)
        model_dock = QDockWidget("3D Model", self)
        model_dock.setObjectName("ModelDock")
        model_dock.setWidget(self._model_panel)
        model_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, model_dock)
        self.splitDockWidget(props_dock, model_dock, Qt.Orientation.Vertical)
        self._model_dock = model_dock
        props_dock.raise_()

    def refresh_model_panel(self) -> None:
        """A part's views or model changed in the library: the 3D Model panel shows it again."""
        if getattr(self, "_model_panel", None) is not None:
            self._model_panel.refresh()

    def show_model_of_component(self, component_id: int) -> None:
        """The Component Browser's choice (Library window): its 3D model in the panel (§163)."""
        if getattr(self, "_model_panel", None) is not None:
            self._model_panel.show_component(component_id)

    def _build_menus(self) -> None:
        mb = self.menuBar()

        # ── File ──────────────────────────────────────────────────────────────
        file_menu = mb.addMenu("&File")

        new_act = QAction("&New Project…", self)
        new_act.setShortcut(QKeySequence.StandardKey.New)
        new_act.triggered.connect(self._new_project)
        file_menu.addAction(new_act)

        open_act = QAction("&Open Project…", self)
        open_act.setShortcut(QKeySequence.StandardKey.Open)
        open_act.triggered.connect(self._open_project)
        file_menu.addAction(open_act)

        new_window_act = QAction("Open Project in New &Window…", self)
        new_window_act.setShortcut("Ctrl+Shift+O")
        new_window_act.setToolTip("Open another project beside this one, in a window of its own")
        new_window_act.triggered.connect(self._open_project_in_new_window)
        file_menu.addAction(new_window_act)

        self._recent_menu = file_menu.addMenu("Open &Recent")
        self._recent_menu.aboutToShow.connect(self._fill_recent_menu)
        start_act = QAction("Start Window…", self)
        start_act.setToolTip("Recent projects, new project — the window shown at startup")
        start_act.triggered.connect(lambda: self.show_start_dialog(force=True))
        file_menu.addAction(start_act)

        file_menu.addSeparator()

        self._save_act = QAction("&Save", self)
        self._save_act.setShortcut(QKeySequence.StandardKey.Save)
        self._save_act.triggered.connect(self._save_project)
        file_menu.addAction(self._save_act)

        self._close_sheet_act = QAction("Close Sheet", self)
        self._close_sheet_act.setShortcut("Ctrl+W")
        self._close_sheet_act.setToolTip("Close the active sheet's tab (nothing is deleted)")
        self._close_sheet_act.triggered.connect(self._close_active_sheet)
        file_menu.addAction(self._close_sheet_act)

        file_menu.addSeparator()

        self._export_act = QAction("Export Reports…", self)
        self._export_act.setShortcut("Ctrl+E")
        self._export_act.setToolTip("BOM and Manufacturing workbooks per harness, the Infrastructure "
                                    "workbook — Excel, CSV or PDF")
        self._export_act.triggered.connect(lambda: self.open_export_dialog())
        file_menu.addAction(self._export_act)

        self._pdf_act = QAction("Export PDF…", self)
        self._pdf_act.setShortcut("Ctrl+Shift+E")
        self._pdf_act.setToolTip("This sheet or the chosen sheets as a PDF — at sheet size, fitted or in 1:1 tiles")
        self._pdf_act.triggered.connect(lambda: self.open_sheet_output(printing=False))
        file_menu.addAction(self._pdf_act)

        self._publication_menu = file_menu.addMenu("Export Publication")
        self._publication_menu.setToolTip("A saved publication's PDF again, from the sheets as they stand")
        self._publication_menu.aboutToShow.connect(self._fill_publication_menu)

        self._file_sets_act = QAction("Export Harness File Sets…", self)
        self._file_sets_act.setToolTip("For each harness a folder with its harness sheet's PDF and its BOM, "
                                       "Wire List and Manufacturing reports")
        self._file_sets_act.triggered.connect(lambda: self.open_file_sets())
        file_menu.addAction(self._file_sets_act)

        self._print_act = QAction("Print…", self)
        self._print_act.setShortcut(QKeySequence.StandardKey.Print)
        self._print_act.triggered.connect(lambda: self.open_sheet_output(printing=True))
        file_menu.addAction(self._print_act)

        file_menu.addSeparator()

        self._settings_act = QAction("Project Settings…", self)
        # Keep it in the File menu: on macOS Qt would otherwise move an action
        # named "…Settings…" into the application menu as Preferences.
        self._settings_act.setMenuRole(QAction.MenuRole.NoRole)
        self._settings_act.triggered.connect(self._project_settings)
        file_menu.addAction(self._settings_act)
        # Settings files and templates (§179); NoRole keeps "…Settings…" in the File menu on macOS.
        self._settings_export_act = QAction("Export Settings…", self)
        self._settings_import_act = QAction("Import Settings…", self)
        self._template_save_act = QAction("Save as Template…", self)
        template_new_act = QAction("New Project from Template…", self)
        for act, slot in ((self._settings_export_act, self._export_settings),
                          (self._settings_import_act, self._import_settings),
                          (self._template_save_act, self._save_as_template),
                          (template_new_act, self._new_from_template)):
            act.setMenuRole(QAction.MenuRole.NoRole)
            act.triggered.connect(slot)
            file_menu.addAction(act)

        file_menu.addSeparator()

        self._close_act = QAction("&Close Project", self)
        self._close_act.triggered.connect(self._close_project)
        file_menu.addAction(self._close_act)

        file_menu.addSeparator()
        quit_act = QAction("&Quit", self)
        quit_act.setShortcut(QKeySequence.StandardKey.Quit)
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        # ── Edit ──────────────────────────────────────────────────────────────
        edit_menu = mb.addMenu("&Edit")

        self._undo_act = QAction("Undo", self)
        self._undo_act.setShortcut(QKeySequence.StandardKey.Undo)
        self._undo_act.triggered.connect(lambda: self.undo_steps(1))
        edit_menu.addAction(self._undo_act)
        self._redo_act = QAction("Redo", self)
        self._redo_act.setShortcut(QKeySequence.StandardKey.Redo)
        self._redo_act.triggered.connect(lambda: self.redo_steps(1))
        edit_menu.addAction(self._redo_act)
        self._history_menu = edit_menu.addMenu("History")
        self._history_menu.aboutToShow.connect(self._fill_history_menu)
        edit_menu.addAction(self._history_dock.toggleViewAction())
        self._history_dock.toggleViewAction().setText("Show History Panel")
        edit_menu.addAction(self._ai_changes_dock.toggleViewAction())
        self._ai_changes_dock.toggleViewAction().setText("Show Claude Code Changes Panel")
        edit_menu.addSeparator()
        self._update_history_actions()

        # Shortcut text only — the scene handles the Del/Backspace keys itself,
        # so a real QAction shortcut would steal them from text editors.
        del_act = QAction("Delete Selected\tDel", self)
        del_act.triggered.connect(self._delete_selected)
        edit_menu.addAction(del_act)

        wire_props_act = QAction("Wire Properties…", self)
        wire_props_act.triggered.connect(self._edit_selected_wire)
        edit_menu.addAction(wire_props_act)

        prefs_act = QAction("Preferences…", self)
        prefs_act.setMenuRole(QAction.MenuRole.PreferencesRole)
        prefs_act.setToolTip('Your name, written into "Drawn by" on the sheets you create')
        prefs_act.triggered.connect(self._preferences)
        edit_menu.addAction(prefs_act)

        self._move_to_sheet_menu = edit_menu.addMenu("Move Selection to Sheet")
        self._move_to_sheet_menu.setToolTip("Move the selected items to another logical sheet (or drag them "
                                            "onto its tab); wires to items that stay continue through sheet ports")
        self._move_to_sheet_menu.aboutToShow.connect(self._fill_move_to_sheet_menu)

        # ── View ──────────────────────────────────────────────────────────────
        view_menu = mb.addMenu("&View")

        view_menu.addAction(self._model_dock.toggleViewAction())          # §163
        self._model_dock.toggleViewAction().setText("Show 3D Model Panel")
        self._strip_act = QAction("Show Tool Strip", self)                # §178
        self._strip_act.setCheckable(True)
        self._strip_act.toggled.connect(self._show_tool_strip)
        view_menu.addAction(self._strip_act)
        customize_act = QAction("Customize Tool Strip…", self)
        customize_act.triggered.connect(lambda: self._tool_strip.customize())
        view_menu.addAction(customize_act)
        view_menu.addSeparator()

        fit_act = QAction("Fit Page to Window\tF", self)
        fit_act.triggered.connect(self._fit_page)
        view_menu.addAction(fit_act)

        toggle_grid_act = QAction("Toggle Grid\tG", self)
        toggle_grid_act.triggered.connect(self._toggle_grid)
        view_menu.addAction(toggle_grid_act)

        from app.canvas import crosshair
        self._crosshair_act = QAction("Crosshair\tC", self)
        self._crosshair_act.setCheckable(True)
        self._crosshair_act.setChecked(crosshair.enabled())
        self._crosshair_act.setToolTip(
            "Thin lines across the sheet that follow the mouse pointer, on the snap grid, to see whether "
            "items line up. Never printed or exported. Remembered on this computer.")
        self._crosshair_act.toggled.connect(self._toggle_crosshair)
        view_menu.addAction(self._crosshair_act)
        look_menu = view_menu.addMenu("Crosshair Look")
        self._build_crosshair_look(look_menu.addMenu("Colour"), look_menu.addMenu("Thickness"))

        self._wire_end_snap_act = QAction("Snap to Wire Ends", self)
        self._wire_end_snap_act.setCheckable(True)
        self._wire_end_snap_act.setToolTip(
            "While drawing a wire, snap to the loose end of an existing wire "
            "(orange square) to continue it.")
        self._wire_end_snap_act.setChecked(
            bool(app_settings("MainWindow").value("snap_wire_ends", True, type=bool)))
        self._wire_end_snap_act.toggled.connect(self._toggle_wire_end_snap)
        view_menu.addAction(self._wire_end_snap_act)

        self._wire_middle_snap_act = QAction("Snap to Wire Middles (T-junctions)", self)
        self._wire_middle_snap_act.setCheckable(True)
        self._wire_middle_snap_act.setToolTip(
            "While drawing a wire, snap onto the middle of an existing wire (orange "
            "circle): ending there makes a T-junction joining the two. Switch off to "
            "route a wire alongside another without joining them.")
        self._wire_middle_snap_act.setChecked(
            bool(app_settings("MainWindow").value("snap_wire_middles", True, type=bool)))
        self._wire_middle_snap_act.toggled.connect(self._toggle_wire_middle_snap)
        view_menu.addAction(self._wire_middle_snap_act)

        self._scale_check_act = QAction("Scale Check (1:1 harness sheets)", self)
        self._scale_check_act.setCheckable(True)
        self._scale_check_act.setToolTip(
            "Colour segments green when drawn to scale, red when their drawn "
            "length differs from the typed length.")
        self._scale_check_act.toggled.connect(self._toggle_scale_check)
        view_menu.addAction(self._scale_check_act)

        appearance = view_menu.addMenu("Appearance")
        from app.utils import theme
        self._appearance_acts: dict[str, QAction] = {}
        group = QActionGroup(self)
        for key, name in theme.STYLES.items():
            act = QAction(name, self)
            act.setCheckable(True)
            act.setChecked(theme.style() == key)
            act.setToolTip({theme.REFINED: "Calm slate ink, blue selection, text net labels, "
                                           "slim sheet ports, line icons.",
                            theme.CLASSIC: "The original look (blue boxes, green labels, "
                                           "purple ports, orange selection)."}[key])
            act.triggered.connect(lambda _=False, k=key: self.set_appearance(k))
            group.addAction(act)
            appearance.addAction(act)
            self._appearance_acts[key] = act
        view_menu.addSeparator()

        layout_menu = view_menu.addMenu("Sheet Layout")
        layout_group = QActionGroup(self)
        self._layout_acts: dict[str, QAction] = {}
        for key, title in LAYOUT_TITLES.items():
            act = QAction(title, self)
            act.setCheckable(True)
            act.triggered.connect(lambda _=False, k=key: self.set_sheet_layout(k))
            layout_group.addAction(act)
            layout_menu.addAction(act)
            self._layout_acts[key] = act
        self._layout_acts[self._saved_layout()].setChecked(True)

        found_menu = view_menu.addMenu("Show Found Items in")
        found_group = QActionGroup(self)
        all_areas = bool(app_settings("MainWindow").value("found_in_all_areas", True, type=bool))
        self._found_all_act = QAction("All Visible Areas", self)
        self._found_all_act.setToolTip("Jumping to an item (Device Tree, Navigator, Cmd+click) also "
                                       "selects and centres it on the other visible sheets")
        self._found_target_act = QAction("Target Sheet Only", self)
        self._found_target_act.setToolTip("Jumping to an item shows it on its target sheet only")
        for act, on in ((self._found_all_act, all_areas), (self._found_target_act, not all_areas)):
            act.setCheckable(True)
            act.setChecked(on)
            found_group.addAction(act)
            found_menu.addAction(act)
        self._found_all_act.toggled.connect(
            lambda on: app_settings("MainWindow").setValue("found_in_all_areas", on))
        view_menu.addSeparator()

        clear_hl = QAction("Clear Highlight", self)
        clear_hl.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        clear_hl.setToolTip(
            "Deselect everything on the sheet and end the Device Tree highlight. "
            "Panning and zooming keep a highlight; Escape (or this) ends it. "
            "While a drawing tool is active, Escape ends the tool instead.")
        clear_hl.triggered.connect(self._clear_highlight)
        view_menu.addAction(clear_hl)
        self._clear_highlight_act = clear_hl

        from app.canvas import wire_colours
        self._wire_colours_act = QAction("Wire Colours", self)
        self._wire_colours_act.setCheckable(True)
        self._wire_colours_act.setChecked(wire_colours.enabled())
        self._wire_colours_act.setToolTip(
            "Draw each wire in its wire type's colour (BN, RD, WH …) on logical sheets, with a thin dark edge. "
            "Printing and PDF follow. Remembered on this computer.")
        self._wire_colours_act.toggled.connect(self._toggle_wire_colours)
        view_menu.addAction(self._wire_colours_act)

        self._jumper_loops_act = QAction("Jumper Loops (harness sheets)", self)
        self._jumper_loops_act.setCheckable(True)
        self._jumper_loops_act.setToolTip(
            "Show each jumper as a loop on its connector. Stored per sheet; jumper "
            "lengths still show in wiring tables, Wire Properties and the Net List.")
        self._jumper_loops_act.toggled.connect(self._toggle_jumper_loops)
        view_menu.addAction(self._jumper_loops_act)

        self._table_leaders_act = QAction("Wiring Table Leader Lines (harness sheets)", self)
        self._table_leaders_act.setCheckable(True)
        self._table_leaders_act.setToolTip(
            "Dashed lines from wiring tables to their connectors. Stored per sheet: "
            "switch off to keep tables gathered at one side of the sheet.")
        self._table_leaders_act.toggled.connect(self._toggle_table_leaders)
        view_menu.addAction(self._table_leaders_act)

        self._markups_act = QAction("Markups", self)
        self._markups_act.setCheckable(True)
        self._markups_act.setToolTip(
            "Shapes and text drawn on this sheet (Draw → Markup). Stored per sheet; "
            "hidden markups are not printed or exported.")
        self._markups_act.toggled.connect(self._toggle_markups)
        view_menu.addAction(self._markups_act)

        # ── Draw ──────────────────────────────────────────────────────────────
        draw_menu = mb.addMenu("&Draw")
        self._logical_draw_acts: list[QAction] = []
        self._harness_draw_acts: list[QAction] = []

        wire_act = QAction("Wire\tW", self)
        wire_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.WIRE))
        draw_menu.addAction(wire_act)

        label_act = QAction("Net Label\tL", self)
        label_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.LABEL))
        draw_menu.addAction(label_act)

        port_act = QAction("Sheet Port\tP", self)
        port_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.PORT))
        draw_menu.addAction(port_act)

        wire_type_act = QAction("Wire Type…\tT", self)
        wire_type_act.triggered.connect(self._start_wire_type_tool)
        draw_menu.addAction(wire_type_act)

        draw_menu.addSeparator()

        place_act = QAction("Place Component\tI", self)
        place_act.triggered.connect(self._start_place_from_menu)
        draw_menu.addAction(place_act)

        knife_act = QAction("Split Wires Along a Line\tK", self)
        knife_act.setStatusTip("Drag a line across wires: each is split where the line crosses it (§134)")
        knife_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.KNIFE))
        draw_menu.addAction(knife_act)
        self._logical_draw_acts += [wire_act, label_act, port_act, wire_type_act, place_act, knife_act]

        draw_menu.addSeparator()

        seg_act = QAction("Harness Segment\tS", self)
        seg_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.SEGMENT))
        draw_menu.addAction(seg_act)

        bp_act = QAction("Breakout Point\tB", self)
        bp_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.BREAKOUT))
        draw_menu.addAction(bp_act)

        conn_act = QAction("Place Connector / Device Reference\tI", self)
        conn_act.triggered.connect(lambda: self._harness_editor and self._harness_editor.start_place_connector())
        draw_menu.addAction(conn_act)
        splice_act = QAction("Place Splice on Segment\tX", self)
        splice_act.triggered.connect(lambda: self._harness_editor and self._harness_editor.start_place_splice())
        draw_menu.addAction(splice_act)
        acc_act = QAction("Place Accessory (Conduit, Tape, Clamp…)\tA", self)
        acc_act.triggered.connect(lambda: self._harness_editor and self._harness_editor.start_place_accessory())
        draw_menu.addAction(acc_act)
        self._harness_draw_acts += [seg_act, bp_act, conn_act, splice_act, acc_act]

        draw_menu.addSeparator()

        # Markups (§182): shapes and text on both sheet types; no one-letter keys.
        markup_menu = draw_menu.addMenu("Markup")
        self._markup_acts: dict[str, QAction] = {}
        for kind, text in (("line", "Line"), ("arrow", "Arrow"), ("rect", "Rectangle"), ("ellipse", "Circle"),
                           ("text", "Text")):
            act = QAction(text, self)
            act.setStatusTip("Draw a markup: drag it out (Shift: 45° steps, a true square or circle)" if kind != "text"
                             else "Click where the text goes and type it")
            act.triggered.connect(lambda _c=False, k=kind: self._start_markup(k))
            markup_menu.addAction(act)
            self._markup_acts[kind] = act
        markup_menu.addSeparator()
        self._markup_colour_menu = markup_menu.addMenu("Colour")
        self._build_markup_colours()

        draw_menu.addSeparator()

        sel_act = QAction("Select\tEsc", self)
        sel_act.triggered.connect(lambda: self._set_scene_mode(SceneMode.SELECT))
        draw_menu.addAction(sel_act)
        self._select_act = sel_act
        # The tool each mode is (§178): its tool strip button stays pressed while it is on.
        self._mode_acts = {SceneMode.SELECT: sel_act, SceneMode.WIRE: wire_act, SceneMode.LABEL: label_act,
                           SceneMode.PORT: port_act, SceneMode.PLACE: place_act, SceneMode.WIRE_TYPE: wire_type_act,
                           SceneMode.KNIFE: knife_act, SceneMode.SEGMENT: seg_act, SceneMode.BREAKOUT: bp_act,
                           SceneMode.NODE_PLACE: conn_act, SceneMode.SPLICE: splice_act,
                           SceneMode.ACCESSORY: acc_act}

        # ── Sheet ─────────────────────────────────────────────────────────────
        sheet_menu = mb.addMenu("&Sheet")

        new_sheet_act = QAction("New Sheet…", self)
        new_sheet_act.setShortcut("Ctrl+Shift+N")
        new_sheet_act.triggered.connect(self._new_sheet)
        sheet_menu.addAction(new_sheet_act)

        self._grid_settings_act = QAction("Grid Settings…", self)
        self._grid_settings_act.triggered.connect(self._grid_settings)
        sheet_menu.addAction(self._grid_settings_act)
        self._text_size_act = QAction("Text Size…", self)
        self._text_size_act.setToolTip("Size of labels, ports and harness names on this sheet "
                                       "(project default and this sheet's own size)")
        self._text_size_act.triggered.connect(self._text_size)
        sheet_menu.addAction(self._text_size_act)

        self._title_block_act = QAction("Title Block…", self)
        self._title_block_act.setToolTip("This sheet's title, drawn / checked / approved by, and the project's "
                                         "fields; whether the title block and the frame are shown "
                                         "(or double-click the title block)")
        self._title_block_act.triggered.connect(self._edit_title_block)
        sheet_menu.addAction(self._title_block_act)
        self._release_act = QAction("Release Revision…", self)
        self._release_act.setShortcut("Ctrl+Shift+R")
        self._release_act.setToolTip("Give this sheet (and other changed sheets) its next revision, with what "
                                     "changed — saving never releases")
        self._release_act.triggered.connect(self._release_revision)
        sheet_menu.addAction(self._release_act)
        self._history_act = QAction("Revision History…", self)
        self._history_act.triggered.connect(self._revision_history)
        sheet_menu.addAction(self._history_act)
        self._start_next_act = QAction("Start Next Revision", self)
        self._start_next_act.setToolTip("Unlock this released sheet for changes (when released sheets are locked)")
        self._start_next_act.triggered.connect(self._start_next_revision)
        sheet_menu.addAction(self._start_next_act)
        revision_settings_act = QAction("Revision Settings…", self)
        revision_settings_act.setToolTip("Revision numbering, what counts as a change, locking released sheets")
        revision_settings_act.triggered.connect(self._revision_settings)
        sheet_menu.addAction(revision_settings_act)
        sheet_menu.addSeparator()
        self._landscape_act = QAction("Make Landscape", self)
        self._landscape_act.setToolTip("Turn this portrait sheet — only while nothing is drawn on it")
        self._landscape_act.triggered.connect(lambda: self._make_landscape(self._current_sheet_id))
        sheet_menu.addAction(self._landscape_act)

        self._by_hand_act = QAction("Orient Items by Hand", self)       # §177
        self._by_hand_act.setCheckable(True)
        self._by_hand_act.setToolTip("Harness sheet: turn top views and test contacts with R, Y and X "
                                     "instead of letting them face their segments.")
        self._by_hand_act.toggled.connect(self._set_orient_by_hand)
        sheet_menu.addAction(self._by_hand_act)
        self._assign_harness_act = QAction("Assign Harness…", self)
        self._assign_harness_act.triggered.connect(self._assign_harness)
        sheet_menu.addAction(self._assign_harness_act)

        run_drc_act = QAction("Run Design Rule Check", self)
        run_drc_act.setShortcut("Ctrl+Shift+D")
        run_drc_act.triggered.connect(self._run_drc)
        sheet_menu.addAction(run_drc_act)

        # ── Project (versions, §162 point 8b) ─────────────────────────────────
        project_menu = mb.addMenu("&Project")
        self._version_act = QAction("Release Project Version…", self)
        self._version_act.setToolTip("Give the project its next version: every draft and changed sheet is "
                                     "released, the baseline is recorded, the package and file sets are written")
        self._version_act.triggered.connect(self._release_project_version)
        project_menu.addAction(self._version_act)
        frames_act = QAction("Company Frames…", self)
        frames_act.setToolTip("Your company's own title block and borders, drawn in the editor (design log §164)")
        frames_act.triggered.connect(self._company_frames)
        self._company_frames_act = frames_act
        self._project_history_act = QAction("Project History…", self)
        self._project_history_act.setToolTip("The project's versions and each one's baseline of sheet revisions")
        self._project_history_act.triggered.connect(self._project_history)
        project_menu.addAction(self._project_history_act)
        project_menu.addSeparator()
        project_menu.addAction(self._company_frames_act)

        # ── Tools ─────────────────────────────────────────────────────────────
        tools_menu = mb.addMenu("&Tools")
        claude_act = QAction("Connect Claude Code…", self)
        claude_act.setToolTip("Let Claude Code read the open project and point at items (§149)")
        claude_act.triggered.connect(self._connect_claude_code)
        tools_menu.addAction(claude_act)

        # ── Data: the library and the project's lists, one click away (§174) ──
        data_menu = mb.addMenu("D&ata")
        db_act = QAction("Database Editor", self)
        db_act.setShortcut("Ctrl+D")
        db_act.setToolTip("The component library: components, terminal groups, symbol layouts")
        db_act.triggered.connect(self._open_database_editor)
        data_menu.addAction(db_act)
        nav_act = QAction("Project Navigator", self)
        nav_act.setShortcut("Ctrl+Shift+P")
        nav_act.setToolTip("The project's lists: nets, warnings, BOM, wire list, segments")
        nav_act.triggered.connect(self._open_project_navigator)
        data_menu.addAction(nav_act)

        # ── Help: About (§183; on the Mac it sits in the app menu) and the source ──
        help_menu = mb.addMenu("&Help")
        # The guide (§186): its pages open in the guide window. Help Here (F1, or Cmd+? on a Mac) opens the
        # page for where you are, from any of Dendrite's windows (part 3) — not from a box that blocks them.
        for text, page in (("Getting Started", "getting-started.md"), ("User Guide", "user-guide.md")):
            act = QAction(text, self)
            act.triggered.connect(lambda _c=False, pg=page: self.open_guide(pg))
            help_menu.addAction(act)
        self._help_here_act = QAction("Help Here", self)
        keys = [QKeySequence("F1")] + [k for k in QKeySequence.keyBindings(QKeySequence.StandardKey.HelpContents)
                                       if k != QKeySequence("F1")]
        self._help_here_act.setShortcuts(keys)
        self._help_here_act.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        self._help_here_act.setToolTip("The guide at the page for where you are: this window, its tab, the "
                                       "sheet and the tool that is on")
        self._help_here_act.triggered.connect(self.help_here)
        help_menu.addAction(self._help_here_act)
        for text, page in (("Keyboard Shortcuts", "shortcuts.md"), ("Glossary", "glossary.md")):
            act = QAction(text, self)
            act.triggered.connect(lambda _c=False, pg=page: self.open_guide(pg))
            help_menu.addAction(act)
        help_menu.addSeparator()
        self._example_menu = help_menu.addMenu("Open Example Project")
        for text, name in EXAMPLES:
            act = self._example_menu.addAction(text)
            act.triggered.connect(lambda _c=False, n=name: self.open_example(n))
        help_menu.addSeparator()
        report_act = QAction("Report a Problem…", self)
        report_act.setToolTip("A new problem report on GitHub, with your Dendrite version and system filled in")
        report_act.triggered.connect(self._report_problem)
        help_menu.addAction(report_act)
        source_act = QAction("Source Code on GitHub", self)
        source_act.setToolTip("Dendrite HELMS is free software (GNU AGPLv3): its source code")
        source_act.triggered.connect(self._open_source_page)
        help_menu.addAction(source_act)
        about_act = QAction("About Dendrite HELMS", self)
        about_act.setMenuRole(QAction.MenuRole.AboutRole)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)
        self._about_act = about_act

    def open_guide(self, page: str = "README.md") -> None:
        """Help → the guide window at that page (§186)."""
        from app.windows.help_window import GuideWindow
        GuideWindow.show_page(page, self)

    def help_here(self) -> None:
        """Help → Help Here (F1, Cmd+?): the guide at the page and heading for where the user is (§186 part 3)."""
        from PySide6.QtWidgets import QApplication

        from app.windows import help_window as hw
        page, heading = hw.CONTEXT[hw.place_of(QApplication.activeWindow() or self, self)]
        hw.GuideWindow.show_page(page, self, heading)

    def open_example(self, file_name: str) -> None:
        """Help → Open Example Project ▸: a copy of the example, saved where the user chooses, then opened."""
        import shutil

        from app.windows.help_window import guide_dir
        source = guide_dir().parent.parent / "resources" / "examples" / file_name
        if not source.is_file():
            QMessageBox.warning(self, "Open Example Project", f"The example {file_name} is not in this copy of "
                                "Dendrite.")
            return
        docs = Path.home() / "Documents"
        start = (docs if docs.is_dir() else Path.home()) / f"{source.stem} (example){source.suffix}"
        target, _ = QFileDialog.getSaveFileName(self, "Save a Copy of the Example", str(start), PROJECT_FILTER)
        if not target:
            return
        target_path = Path(target)
        if target_path.suffix != source.suffix:
            target_path = target_path.with_suffix(source.suffix)
        if not self._close_project_interactive():
            return
        shutil.copyfile(source, target_path)
        self._open_project_file(target_path)
        self.statusBar().showMessage(f"A copy of the example, saved as {target_path.name} — the example "
                                     "itself stays as it is.", 10000)

    def _report_problem(self) -> None:
        """Help → Report a Problem…: GitHub's problem report, with the version and system filled in."""
        import platform

        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        from app.utils.constants import APP_VERSION
        from app.windows.dialogs.about_dialog import SOURCE_URL
        QDesktopServices.openUrl(QUrl(problem_report_url(SOURCE_URL, APP_VERSION, sys.platform, platform)))

    def _show_about(self) -> None:
        from app.windows.dialogs.about_dialog import AboutDialog
        AboutDialog(self).exec()

    def _open_source_page(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        from app.windows.dialogs.about_dialog import SOURCE_URL
        QDesktopServices.openUrl(QUrl(SOURCE_URL))

    def _build_status_bar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self._status_sheet  = QLabel("No project open")
        self._status_mode   = QLabel("")
        self._status_cursor = QLabel("")
        self._status_zoom   = QLabel("")

        # Text and background are both set: leaving either to the system theme
        # makes it unreadable in dark mode (light text on the light badge).
        self._status_mode.setStyleSheet(
            "padding: 1px 8px; color: #FFFFFF; background: #1F5FAF; "
            "border: 1px solid #174A8A; border-radius: 3px; font-weight: bold;"
        )

        self._status_ai = QLabel("")             # AI access (§149): shown while the server runs
        self._status_ai.setStyleSheet("padding: 1px 6px; color: #2E7D32;")
        self._status_ai.setVisible(False)

        sb.addWidget(self._status_sheet, 1)
        sb.addPermanentWidget(self._status_ai)
        sb.addPermanentWidget(self._status_mode)
        sb.addPermanentWidget(self._status_cursor)
        sb.addPermanentWidget(self._status_zoom)

    # ─────────────────────────────────────────────────────────────────────────
    # WINDOW STATE
    # ─────────────────────────────────────────────────────────────────────────

    def _restore_window_state(self) -> None:
        settings = app_settings("MainWindow")
        geo   = settings.value("geometry")
        state = settings.value("windowState")
        if geo:   self.restoreGeometry(geo)
        if state: self.restoreState(state)

    def _show_welcome(self) -> None:
        """
        The screen shown with no sheet open. Built anew each time: Qt deletes
        a central widget once another replaces it (e.g. a sheet's canvas), so
        a kept reference would point at a destroyed widget.
        """
        label = QLabel(
            f"<h2>Welcome to {APP_NAME}</h2>"
            "<p>Create a new project or open an existing one to begin.</p>"
            "<p><b>File → New Project</b> &nbsp;|&nbsp; <b>File → Open Project</b></p>"
        )
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setTextFormat(Qt.TextFormat.RichText)
        self.setCentralWidget(label)

    def _save_window_state(self) -> None:
        settings = app_settings("MainWindow")
        settings.setValue("geometry",    self.saveGeometry())
        settings.setValue("windowState", self.saveState())

    def _ensure_sane_dock_sizes(self) -> None:
        """
        _open_sheet() always builds a brand-new SheetCanvas and swaps it in
        via setCentralWidget() — every such swap lets QMainWindow re-derive
        its dock/central splitter proportions from scratch, and the docks
        (sheet list, device tree, properties) can end up claiming most of
        the window, squeezing the new canvas into a sliver. This is not a
        one-time startup quirk: it recurs on every sheet switch and every
        newly added sheet, since each one goes through _open_sheet() again.
        So re-assert sane proportions unconditionally every time a sheet is
        opened, rather than only once per session.
        """
        def _apply() -> None:
            total_w = max(self.width(), self.minimumWidth())
            side_w = min(280, int(total_w * 0.18))
            self.resizeDocks(
                [self._sheet_dock, self._props_dock],
                [side_w, side_w],
                Qt.Orientation.Horizontal,
            )

        QTimer.singleShot(0, _apply)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._save_window_state()
        if project.is_open and not self._close_project_interactive():
            event.ignore()      # Cancel: keep the app and the project open
            return
        if getattr(self, "_ai_server", None) is not None:
            self._ai_server.stop()
        super().closeEvent(event)

    # ─────────────────────────────────────────────────────────────────────────
    # PROJECT OPERATIONS
    # ─────────────────────────────────────────────────────────────────────────

    def _new_project(self) -> None:
        if not self._close_project_interactive():
            return
        dlg = NewProjectDialog(self)
        if dlg.exec() != NewProjectDialog.DialogCode.Accepted:
            return
        path = dlg.project_path
        name = dlg.project_name
        if path is None:
            return
        try:
            project.new_project(path, name)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Could not create project:\n{exc}")
            return
        self._on_project_opened()

    def _open_project(self) -> None:
        if not self._close_project_interactive():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open Project", "", PROJECT_FILTER)
        if not path:
            return
        self._open_project_file(Path(path))

    # ── Settings files and templates (§179) ─────────────────────────────────

    def _settings_groups_dialog(self, title: str, intro: str, groups: dict[str, list[str]] | None = None
                                ) -> set[str] | None:
        """Ticks for the groups (with what each would change, when importing); None = cancelled."""
        from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout

        from app.utils.settings_file import GROUPS
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(intro))
        boxes = {}
        for key, words in GROUPS.items():
            if groups is not None and key not in groups:
                continue
            box = QCheckBox(words)
            box.setChecked(key != "personal")
            lay.addWidget(box)
            boxes[key] = box
            if groups is not None:
                detail = QLabel("\n".join("    " + line for line in groups[key][:12])
                                + ("\n    …" if len(groups[key]) > 12 else ""))
                detail.setStyleSheet("color: grey;")
                lay.addWidget(detail)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return {k for k, b in boxes.items() if b.isChecked()}

    def _export_settings(self) -> None:
        """File → Export Settings…: the chosen groups into one .dhsettings file."""
        from app.utils import settings_file as sf
        from app.utils.installed import save_folder
        groups = self._settings_groups_dialog("Export Settings", "What goes into the settings file:")
        if not groups:
            return
        start = str((project.path.parent if project.path else save_folder()) / f"{project.name} settings{sf.SUFFIX}")
        path, _ = QFileDialog.getSaveFileName(self, "Export Settings", start, f"Dendrite settings (*{sf.SUFFIX})")
        if path:
            written = sf.export(Path(path), groups)
            self.statusBar().showMessage(f"Settings written to {written.name}.", 8000)

    def _import_settings(self) -> None:
        """File → Import Settings…: shows what the file would change; the ticked groups applied, one undo step."""
        from app.utils import settings_file as sf
        path, _ = QFileDialog.getOpenFileName(self, "Import Settings", "", f"Dendrite settings (*{sf.SUFFIX})")
        if not path:
            return
        try:
            content = sf.read(Path(path))
        except sf.SettingsFileError as exc:
            QMessageBox.warning(self, "Import Settings", str(exc))
            return
        found = sf.changes(content)
        if not found:
            QMessageBox.information(self, "Import Settings", "The file holds no settings.")
            return
        groups = self._settings_groups_dialog("Import Settings", f"{Path(path).name} would change:", found)
        if not groups:
            return
        with undo.step("Import Settings"):
            sf.apply(content, groups)
        self._redraw_from_project()
        self.statusBar().showMessage("Settings imported" + (" — some preferences take effect after a restart."
                                                            if "personal" in groups else "."), 8000)

    def _save_as_template(self) -> None:
        """File → Save as Template…: the saved project's library, standards and company frames, nothing drawn."""
        from app.utils import settings_file as sf
        from app.utils.installed import save_folder
        if project.path is None:
            return
        if project.is_dirty:
            QMessageBox.information(self, "Save as Template", "Save the project first: the template is made "
                                    "from the saved file.")
            return
        start = str((project.path.parent if project.path else save_folder()) / f"{project.name} template.dhelms")
        path, _ = QFileDialog.getSaveFileName(self, "Save as Template", start, PROJECT_FILTER)
        if not path:
            return
        made = sf.make_template(project.path, Path(path), Path(path).stem)
        self.statusBar().showMessage(f"Template {made.name} saved: library, standards and company frames, "
                                     "no sheets or items.", 8000)

    def _new_from_template(self) -> None:
        """File → New Project from Template…: a copy of the template under a new name, then opened."""
        from app.utils import settings_file as sf
        if not self._close_project_interactive():
            return
        template, _ = QFileDialog.getOpenFileName(self, "Choose a Template", "", PROJECT_FILTER)
        if not template:
            return
        path, _ = QFileDialog.getSaveFileName(self, "New Project from Template", "", PROJECT_FILTER)
        if not path:
            return
        made = sf.new_from_template(Path(template), Path(path), Path(path).stem)
        self._open_project_file(made)
        if project.is_open and not project.get_sheets():
            sid = project.create_sheet("Sheet 1", "logical", "A3", 420, 297)
            self._on_project_opened()
            self._open_sheet(sid)

    def _open_project_in_new_window(self) -> None:
        """
        File → Open Project in New Window… (§151): the project opens in a new
        Dendrite of its own — one project per running program (its working copy,
        Save and Undo), so this window and its project stay as they are.
        """
        path, _ = QFileDialog.getOpenFileName(self, "Open Project in New Window", "", PROJECT_FILTER)
        if path:
            self.open_in_new_window(Path(path))

    def open_in_new_window(self, path: Path) -> bool:
        from PySide6.QtCore import QProcess
        if project.is_open and project.path is not None and Path(path).resolve() == project.path.resolve():
            QMessageBox.information(self, "Open Project in New Window",
                                    f"{Path(path).name} is open in this window already.")
            return False
        from app.utils.installed import program_command
        cmd = program_command("--new-window", str(path))
        ok, _pid = QProcess.startDetached(cmd[0], cmd[1:])
        if not ok:
            QMessageBox.critical(self, "Open Project in New Window", f"Could not start a new window for\n{path}")
            return False
        self.statusBar().showMessage(f"Opening {Path(path).stem} in a new window…", 6000)
        return True

    def open_from_finder(self, path: Path) -> None:
        """
        A .dhelms file double-clicked in Finder (or dropped on the app's icon)
        while Dendrite runs: it opens here when no project is open (the start
        window closes), in a new window when another project is open, and this
        window comes to the front when it is that project.
        """
        from PySide6.QtWidgets import QApplication

        from app.windows.dialogs.start_dialog import StartDialog
        path = Path(path)
        if project.is_open and project.path is not None:
            if path.resolve() == project.path.resolve():
                self.raise_()
                self.activateWindow()
            else:
                self.open_in_new_window(path)
            return
        modal = QApplication.activeModalWidget()
        if isinstance(modal, StartDialog):
            modal.reject()                 # its exec() returns first; then the file opens
            QTimer.singleShot(0, lambda: self.open_at_start(path))
            return
        if modal is not None:              # some other box is open: leave it, use a new window
            self.open_in_new_window(path)
            return
        self.open_at_start(path)

    def open_at_start(self, path: Path, new_window: bool = False) -> None:
        """app/main.py with a project file: open it instead of showing the start window."""
        if new_window:                     # not exactly on top of the window that opened it
            self.move(self.x() + 40, self.y() + 40)
        if not Path(path).exists():
            QMessageBox.warning(self, "Open Project", f"{path}\ndoes not exist.")
            self.show_start_dialog()
            return
        self._open_project_file(Path(path))

    def open_recent(self, path: Path) -> None:
        """File → Open Recent / the start window: open that project file."""
        if not Path(path).exists():
            from app.utils.recent_projects import remove_recent
            QMessageBox.warning(self, "Open Recent", f"{path}\nno longer exists. "
                                "It is removed from the recent projects.")
            remove_recent(Path(path))
            return
        if not self._close_project_interactive():
            return
        self._open_project_file(Path(path))

    def _open_project_file(self, path: Path) -> None:
        try:
            project.open_project(path)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Could not open project:\n{exc}")
            return
        self._on_project_opened()

    def _fill_recent_menu(self) -> None:
        from app.utils.recent_projects import recent_projects
        menu = self._recent_menu
        menu.clear()
        paths = recent_projects()
        for path in paths:
            act = menu.addAction(f"{path.stem}    —  {path.parent}")
            act.setEnabled(path.exists())
            act.triggered.connect(lambda _=False, p=path: self.open_recent(p))
        if not paths:
            none = menu.addAction("No recent projects")
            none.setEnabled(False)
        menu.addSeparator()
        clear = menu.addAction("Clear List")
        clear.setEnabled(bool(paths))
        clear.triggered.connect(self._clear_recent)

    def _clear_recent(self) -> None:
        from app.utils.recent_projects import recent_projects, remove_recent
        for path in recent_projects():
            remove_recent(path)

    def show_start_dialog(self, force: bool = False) -> None:
        """The start window (app start, unless switched off; File → Start Window… always)."""
        from app.utils.recent_projects import show_at_startup
        from app.windows.dialogs import start_dialog as sd
        if not force and not show_at_startup():
            return
        dlg = sd.StartDialog(self)
        if dlg.exec() != sd.StartDialog.DialogCode.Accepted:
            return
        if dlg.choice == sd.OPEN and dlg.path is not None:
            self.open_recent(dlg.path)
        elif dlg.choice == sd.OPEN_OTHER:
            self._open_project()
        elif dlg.choice == sd.NEW:
            self._new_project()

    def _save_project(self) -> None:
        if not project.is_open:
            return
        try:
            project.save_project()
            self._status_sheet.setText(f"{project.name}  —  saved")
            self._refresh_modified()
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Could not save:\n{exc}")
            return
        self._report_delivery()

    def _report_delivery(self) -> None:
        """After a save: what the releases since the last one wrote into Exports/Released (§162 point 8)."""
        from app.exports.release_outbox import released_folder
        written, errors = project.delivered, project.delivery_errors
        project.delivered, project.delivery_errors = [], []
        if written:
            names = ", ".join(p.name for p in written[:2]) + (f" +{len(written) - 2}" if len(written) > 2 else "")
            self.statusBar().showMessage(f"Saved. Written to Exports/Released: {names}", 12000)
        if errors:
            QMessageBox.warning(self, "Release Outputs",
                                f"The project is saved, but these release files could not be written to\n"
                                f"{released_folder()}:\n\n" + "\n".join(errors[:6]) +
                                "\n\nThey are kept and written with the next save.")

    def _close_project(self) -> None:
        self._close_project_interactive()

    def _close_project_interactive(self) -> bool:
        """
        Close the open project, asking first if it has unsaved changes:
        Save writes them to the project file, Don't Save discards them (the
        file stays as last saved), Cancel keeps the project open. Returns
        False when cancelled (or nothing could be closed safely).
        """
        if not project.is_open:
            return True
        save = False
        if project.is_dirty:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle("Close Project")
            box.setText(f"Save the changes to \"{project.name}\"?")
            from app.exports.release_outbox import outbox
            waiting = sum(p.files for p in outbox.pending())
            box.setInformativeText("If you don't save, your changes since the last save are lost." + (
                f" The releases since then are lost with them, and their {waiting} "
                f"file{'s' if waiting != 1 else ''} for Exports/Released {'is' if waiting == 1 else 'are'} "
                "not written." if waiting else ""))
            box.setStandardButtons(QMessageBox.StandardButton.Save |
                                   QMessageBox.StandardButton.Discard |
                                   QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(QMessageBox.StandardButton.Save)
            box.setEscapeButton(QMessageBox.StandardButton.Cancel)
            reply = box.exec()
            if reply == QMessageBox.StandardButton.Cancel:
                return False
            save = reply == QMessageBox.StandardButton.Save
        if save:
            try:
                project.save_project()
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not save:\n{exc}")
                return False    # keep the project open: nothing is lost
            self._report_delivery()
        self._close_project_silent(save=False)   # saved above, or discarding
        return True

    def _close_project_silent(self, save: bool = True) -> None:
        if self._carry is not None:
            self._carry.cancel()
        self._end_drag_hover()
        project.close_project(save=save)
        self._set_project_open(False)
        self._sheet_panel.clear()
        if self._device_tree_panel:
            self._device_tree_panel._tree.clear()
        if self._props_panel:
            self._props_panel.clear()
        self._views.clear()
        self._active_view = None
        self._last_pane = None
        self._area = None              # deleted with its tabs when the welcome screen replaces it
        self._show_welcome()
        self.setWindowTitle(APP_FULL_TITLE)
        self.setWindowModified(False)

    def _refresh_modified(self) -> None:
        """Unsaved changes: '*' and "Edited" in the title (macOS: also the dot in the close button)."""
        dirty = project.is_dirty
        self.setWindowModified(dirty)
        if project.is_open:            # macOS hides the '*': say it in words too (hand test, §147)
            self.setWindowTitle(f"{project.name}[*]{' — Edited' if dirty else ''} — {APP_FULL_TITLE}")

    def _on_project_opened(self) -> None:
        self._set_project_open(True)
        if project.path is not None:
            from app.utils.recent_projects import add_recent
            add_recent(project.path)
        self.setWindowTitle(f"{project.name}[*] — {APP_FULL_TITLE}")
        sheets = project.get_sheets()
        self._sheet_panel.load_sheets(sheets)
        self._status_sheet.setText(project.name)
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        # No sheet is open at first: the user chooses one in the Sheet tree (§101).
        self._build_sheet_area()
        self._present_none()
        # Upgraded to schema version 25: connectors drawn snapped together stay mated (§137).
        from app.canvas.matings import scan_project_matings
        with undo.background():
            scan_project_matings()
        project.mark_saved()
        self._refresh_modified()

    # ── Undo / redo (database/undo.py, design log §147) ─────────────────────

    def _note_write(self) -> None:
        """The project is being written to: close the step when this action is over."""
        if not self._step_timer.isActive():
            self._step_timer.start(0)

    def _update_history_actions(self) -> None:
        if not hasattr(self, "_history_menu"):
            return
        name, again = undo.undo_name, undo.redo_name
        self._undo_act.setText(f"Undo {name}" if name else "Undo")
        self._undo_act.setEnabled(name is not None)
        self._redo_act.setText(f"Redo {again}" if again else "Redo")
        self._redo_act.setEnabled(again is not None)
        self._history_menu.setEnabled(name is not None or again is not None)
        self._history_panel.reload()
        self._ai_changes_panel.reload()          # kept / undone follow the history

    def _fill_history_menu(self) -> None:
        """Edit → History: the steps by name; choosing one goes back (or forward) to it."""
        menu = self._history_menu
        menu.clear()
        undo.mark()
        redo = undo.redo_texts()
        for i, name in reversed(list(enumerate(redo))):          # the furthest redo on top
            act = menu.addAction(f"Redo: {name}")
            act.triggered.connect(lambda _=False, n=i + 1: self.redo_steps(n))
        if redo:
            menu.addSeparator()
        now = menu.addAction("— now —")
        now.setEnabled(False)
        for i, name in enumerate(undo.undo_texts()):
            act = menu.addAction(f"Undo: {name}")
            act.triggered.connect(lambda _=False, n=i + 1: self.undo_steps(n))

    def undo_steps(self, count: int = 1) -> None:
        """Edit → Undo (Ctrl+Z), or back several steps from the History list."""
        self._history_move(undo.undo, count, "Undone")

    def redo_steps(self, count: int = 1) -> None:
        """Edit → Redo (Ctrl+Shift+Z)."""
        self._history_move(undo.redo, count, "Redone")

    def _history_move(self, move, count: int, word: str) -> None:
        if not project.is_open:
            return
        if self._scene is not None and self._scene.mode != SceneMode.SELECT:
            self._set_scene_mode(SceneMode.SELECT)       # a wire half drawn is given up
        names = []
        for _ in range(count):
            name = move()
            if name is None:
                break
            names.append(name)
        if not names:
            return
        self._redraw_from_project()
        self.statusBar().showMessage(
            f"{word}: {names[0]}" if len(names) == 1 else f"{word} {len(names)} steps, back to: {names[-1]}", 6000)

    def _redraw_from_project(self) -> None:
        """After undo / redo the project has changed under everything shown: redraw it all."""
        sheets = project.get_sheets()
        by_id = {sh["id"]: sh for sh in sheets}
        self.setWindowTitle(f"{project.name}[*] — {APP_FULL_TITLE}")
        self._sheet_panel.load_sheets(sheets)
        for view in list(self._views.values()):
            if view.sheet_id not in by_id:               # its sheet is gone again
                self._close_view(view)
            elif view.pane is not None and view.name != by_id[view.sheet_id]["name"]:
                view.pane.rename(view, by_id[view.sheet_id]["name"])
        visible = self._area.visible_views() if self._area is not None else []
        for view in self._views.values():
            if view in visible and view is not self._active_view:
                self._build_view(view, by_id[view.sheet_id], background=True)
            else:
                view.built_at = -1                       # hidden tabs redraw when shown
        if self._active_view is not None:
            self._open_sheet(self._active_view.sheet_id)
        if self._props_panel:
            self._props_panel.clear()
        self.refresh_model_panel()
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        for name in ("_navigator", "_db_editor"):
            win = getattr(self, name, None)
            if win is not None and win.isVisible():
                win.reload_all()
        self._refresh_modified()

    def _set_project_open(self, open: bool) -> None:
        self._save_act.setEnabled(open)
        self._settings_act.setEnabled(open)
        self._close_act.setEnabled(open)
        self._close_sheet_act.setEnabled(open)
        self._export_act.setEnabled(open)
        self._pdf_act.setEnabled(open)
        self._file_sets_act.setEnabled(open)
        self._version_act.setEnabled(open)
        self._project_history_act.setEnabled(open)
        self._print_act.setEnabled(open)
        for act in (self._settings_export_act, self._settings_import_act, self._template_save_act):
            act.setEnabled(open)
        self._publication_menu.setEnabled(open)
        self._sheet_panel.set_project_open(open)
        self._update_sheet_actions(None)
        self._ai_changes_panel.clear()          # a project's change sets go with its undo history

    def _update_sheet_actions(self, sheet: dict | None) -> None:
        """Logical tools on logical sheets, harness tools on harness sheets."""
        harness = bool(sheet) and sheet["sheet_type"] == "harness"
        for act in self._logical_draw_acts:
            act.setEnabled(bool(sheet) and not harness)
        for act in self._harness_draw_acts:
            act.setEnabled(harness)
        for act in self._markup_acts.values():
            act.setEnabled(bool(sheet))
        self._markup_colour_menu.setEnabled(bool(sheet))
        info = sheet or {}
        self._markups_act.blockSignals(True)
        self._markups_act.setEnabled(bool(sheet))
        self._markups_act.setChecked(bool(sheet) and bool(info.get("show_markups", 1)))
        self._markups_act.blockSignals(False)
        true_scale = harness and bool(info.get("true_scale"))
        self._scale_check_act.blockSignals(True)
        self._scale_check_act.setEnabled(true_scale)
        self._scale_check_act.setChecked(true_scale and bool(info.get("scale_check")))
        self._scale_check_act.blockSignals(False)
        for act, key in ((self._jumper_loops_act, "show_jumper_loops"),
                         (self._table_leaders_act, "show_table_leaders")):
            act.blockSignals(True)
            act.setEnabled(harness)
            act.setChecked(harness and bool(info.get(key, 1)))
            act.blockSignals(False)
        self._by_hand_act.blockSignals(True)
        self._by_hand_act.setEnabled(harness)
        from app.database.harness_queries import orient_by_hand
        self._by_hand_act.setChecked(harness and orient_by_hand(info.get("id", 0)))
        self._by_hand_act.blockSignals(False)
        # A sheet with no harness yet, or (§133) one with nothing drawn on it yet.
        from app.database.harness_queries import sheet_is_empty
        self._assign_harness_act.setEnabled(harness and (info.get("harness_id") is None
                                                         or sheet_is_empty(info.get("id", 0))))
        self._grid_settings_act.setEnabled(bool(sheet))
        self._text_size_act.setEnabled(bool(sheet))
        self._title_block_act.setEnabled(bool(sheet))
        self._release_act.setEnabled(project.is_open)
        self._history_act.setEnabled(bool(sheet))
        from app.database import revisions
        self._start_next_act.setEnabled(bool(sheet) and revisions.status(info["id"]).locked)
        self._landscape_act.setEnabled(bool(sheet) and info.get("page_height_mm", 0) > info.get("page_width_mm", 0))

    # ─────────────────────────────────────────────────────────────────────────
    # SHEET OPERATIONS
    # ─────────────────────────────────────────────────────────────────────────

    @named("New Sheet")
    def _new_sheet(self) -> None:
        if not project.is_open:
            return
        dlg = NewSheetDialog(self)
        existing = project.get_sheets()
        dlg._name_edit.setText(f"Sheet {len(existing) + 1}")
        if dlg.exec() != NewSheetDialog.DialogCode.Accepted:
            return
        ps = dlg.page_size
        sheet_id = project.create_sheet(
            name=dlg.sheet_name, sheet_type=dlg.sheet_type,
            page_size_name=ps.name, page_width_mm=ps.width_mm,
            page_height_mm=ps.height_mm,
            harness_id=dlg.harness_id, true_scale=dlg.true_scale,
            folder_id=self._sheet_panel.current_folder_id(), number=dlg.sheet_number,
        )
        if dlg.harness_id is not None and self._device_tree_panel:
            self._device_tree_panel.reload()   # the dialog may have created the harness
        sheet = project.get_sheet(sheet_id)
        if sheet:
            self._sheet_panel.add_sheet(sheet)
            self._open_sheet(sheet_id)

    # ── Open sheets: tabs in areas (design log §101) ─────────────────────────

    @staticmethod
    def _saved_layout() -> str:
        name = str(app_settings("MainWindow").value("sheet_layout", LAYOUT_SINGLE))
        return name if name in LAYOUT_TITLES else LAYOUT_SINGLE

    def _build_sheet_area(self) -> None:
        area = SheetArea()
        for pane in area.panes:
            pane.view_shown.connect(self._on_view_shown)
            pane.close_requested.connect(self._close_view)
            pane.move_requested.connect(self._on_move_requested)
            pane.dropped.connect(lambda sheet_id, target: self._move_view_to(sheet_id, target))
            pane.pressed.connect(self._on_pane_pressed)
        area.set_layout(self._saved_layout())
        self._area = area
        self.setCentralWidget(area)
        self._ensure_sane_dock_sizes()

    def _active_pane(self) -> SheetPane:
        assert self._area is not None
        visible = self._area.visible_panes()
        for pane in (self._active_view.pane if self._active_view else None, self._last_pane):
            if pane is not None and pane in visible:
                return pane
        return visible[0]

    def _on_sheet_chosen(self, sheet_id: int) -> None:
        """A click in the Sheet tree: show the sheet (its tab, or a new one)."""
        if self._active_view is not None and self._active_view.sheet_id == sheet_id:
            self._activate(self._active_view)
            return
        self._open_sheet(sheet_id)

    def _open_sheet(self, sheet_id: int) -> None:
        """
        Show a sheet: its tab if it is open (rebuilt from the project if that
        changed since, and always when it is the active sheet — callers use
        this to reload it), else a new tab in the active area.
        """
        from app.database.connection import db
        sheet = project.get_sheet(sheet_id)
        if not sheet or self._area is None:
            return
        view = self._views.get(sheet_id)
        if view is None:
            self._sync_views()
            view = SheetView(sheet_id, sheet["sheet_type"], sheet["name"])
            self._views[sheet_id] = view
            self._build_view(view, sheet)
            assert view.canvas is not None
            self._active_pane().add_view(view)
            view.canvas.fit_page()
        elif view is self._active_view:
            self._build_view(view, sheet)
        else:
            self._sync_views()
            if view.built_at < db.conn.total_changes:
                self._build_view(view, sheet)
        self._activate(view, sheet)

    def _build_view(self, view: SheetView, sheet: dict, background: bool = False) -> None:
        """(Re)build a view's scene from the project; its canvas, zoom and place are kept."""
        from app.database.connection import db
        was_clean = not project.is_dirty
        scene = self._new_scene(sheet)
        center = None
        if view.canvas is None:
            view.canvas = self._new_canvas(view, scene)
        else:
            center = view.canvas.mapToScene(view.canvas.viewport().rect().center())
            view.canvas.set_sheet_scene(scene)
        view.scene = scene
        view.harness_editor = None
        self._background = background
        try:
            with undo.background(), self._acting_on(view):     # upkeep, not a step (§147)
                if sheet["sheet_type"] == "harness":
                    self._open_harness_sheet(sheet, scene)
                else:
                    self._load_sheet_items(view.sheet_id, scene)
                    self._seat_builtins_on_sheet()
                    # Pull attached wire ends onto their pins' current positions: pins can
                    # have moved since the sheet was saved (Pin Table edits, symbol changes).
                    self._follow_pins()
                scene.markups.load()                       # §182: both sheet types
        finally:
            self._background = False
        view.built_at = db.conn.total_changes
        if center is not None and view.canvas is not None:
            view.canvas.centerOn(center)
        # Re-deriving wire attachments and nets while showing a sheet is not an
        # edit of the user's: a project unmodified before stays unmodified.
        if was_clean:
            project.mark_saved()

    def _new_scene(self, sheet: dict) -> SheetScene:
        sheet_id = sheet["id"]
        scene = SheetScene(
            page_width_mm  = sheet["page_width_mm"],
            page_height_mm = sheet["page_height_mm"],
            # the sheet's own grid, else the project defaults (Sheet → Grid Settings…)
            display_grid_mm = project.sheet_grid(sheet_id)[0],
            snap_grid_mm    = project.sheet_grid(sheet_id)[1],
            sheet_id        = sheet_id,
        )
        scene.text_scale = project.sheet_text_scale(sheet_id)[0]   # before any item is added
        from app.database.sheet_numbers import sheet_label
        scene.sheet_label = sheet_label(sheet_id)                  # the frame, bottom right
        scene.snap_wire_ends = self._wire_end_snap_act.isChecked()
        scene.snap_wire_middles = self._wire_middle_snap_act.isChecked()
        scene.wire_snap_grid_mm = project.sheet_wire_grid(sheet_id)[0]

        scene.wire_drawn.connect(self._on_wire_drawn)
        scene.selectionChanged.connect(lambda sc=scene: self._scene is sc and self._on_scene_selection())
        scene.label_placed.connect(self._on_label_placed)
        scene.port_placed.connect(self._on_port_placed)
        scene.component_placed.connect(self._on_component_placed)
        scene.mode_changed.connect(lambda mode, sc=scene: self._scene is sc and self._on_mode_changed(mode))
        scene.placement_transformed.connect(self._on_placement_transformed)
        scene.unmate_requested.connect(self._unmate)
        scene.pin_layout_reset_requested.connect(self._reset_pin_layout)
        scene.symbol_scale_requested.connect(self._set_symbol_scale)
        scene.assembly_save_requested.connect(self._save_as_device_assembly)
        scene.wire_end_moved.connect(self._on_wire_end_moved)
        scene.mating_check = self._new_mating_ok
        scene.placements_delete_requested.connect(self._delete_placements)
        scene.annotations_delete_requested.connect(self._delete_annotations)
        scene.wire_legs_delete_requested.connect(self._delete_wire_legs)
        scene.net_cut_requested.connect(self._cut_net)
        scene.wire_split_requested.connect(self._split_wire_here)
        scene.knife_cut.connect(self._split_wires_along)
        scene.net_separate_requested.connect(self._separate_from_net)
        scene.junctions_delete_requested.connect(self._delete_junctions)
        scene.splice_at_junction_requested.connect(self._replace_junction_with_splice)
        scene.port_goto_requested.connect(self._goto_port)
        scene.port_edit_requested.connect(self._edit_port)
        scene.port_disconnect_requested.connect(lambda pid: self._edit_port(pid, disconnect=True))
        scene.wire_properties_requested.connect(self._edit_wire_properties)
        scene.cable_assign_requested.connect(self._assign_to_cable)
        scene.cable_remove_requested.connect(self._remove_from_cable)
        scene.wire_type_clicked.connect(self._on_wire_type_clicked)
        scene.tool_requested.connect(self._on_tool_requested)
        scene.status_message.connect(lambda msg: self.statusBar().showMessage(msg, 8000))
        scene.selection_moved.connect(self._on_selection_moved)
        scene.move_to_sheet_requested.connect(self.move_selection_to_sheet)
        scene.title_block_requested.connect(self._edit_title_block)
        scene.start_next_revision_requested.connect(self._start_next_revision)
        self._show_title_block(scene)
        return scene

    # ── Title block (Phase 11a, §159) ─────────────────────────────────────────

    def _show_title_block(self, scene: SheetScene) -> None:
        """The scene shows its sheet's title block (if switched on) and frame as the project has them now."""
        from PySide6.QtGui import QImage

        from app.database import title_block as tb
        from app.database.connection import db
        from app.exports.logo import decode
        block_on, frame_on = tb.shown(scene.sheet_id)
        logo = None
        if block_on:
            png = decode(str(db.get_project_setting("company_logo_png", "") or ""))
            if png:
                logo = QImage.fromData(png)
        from app.database import revisions
        rows = revisions.table_rows(scene.sheet_id) if block_on else []
        cells, used = tb.sheet_cells(scene.sheet_id, rows) if block_on else ([], tb.STANDARD)
        company = None
        from app.database import company_frames as cf
        frame = cf.chosen()
        if frame is not None:                      # the company's title block and border (§164)
            border = cf.border_for(frame, scene.page_width_mm, scene.page_height_mm)
            company = {"block": frame.block if block_on else None,
                       "border": border.drawing if border is not None else None,
                       "values": cf.field_values(scene.sheet_id)}
            if logo is None:
                png = decode(str(db.get_project_setting("company_logo_png", "") or ""))
                logo = QImage.fromData(png) if png else None
        scene.set_title_block(cells if block_on else None, logo, frame_on, used, company)
        # The standard layout's revision table stands on the block; the strip has its own rows (§161).
        scene.set_revisions(rows if used == tb.STANDARD else [], revisions.lock_refusal(scene.sheet_id))

    def _company_frames(self) -> None:
        """Project → Company Frames… (§164): the sheets follow every change."""
        if not project.is_open:
            return
        from app.windows.dialogs.company_frames_dialog import CompanyFramesDialog
        dlg = CompanyFramesDialog(self)
        dlg.frames_changed.connect(self._company_frames_changed)
        dlg.exec()
        self._company_frames_changed()

    def _company_frames_changed(self) -> None:
        self._refresh_title_blocks()
        for view in self._views.values():          # a border's zones may differ: the ports' references follow
            if view.scene is not None:
                self._refresh_port_references(view.scene)
                view.scene.update()

    def _refresh_title_blocks(self) -> None:
        """Every open sheet's title block follows the project (names, numbers, the sheet count, fields)."""
        for view in self._views.values():
            if view.scene is not None:
                self._show_title_block(view.scene)
        self._show_revision_marks()

    # ── Revisions (Phase 11b, §160) ───────────────────────────────────────────

    def _show_revision_marks(self) -> None:
        """The Sheet tree marks released sheets that have changed; the Sheet menu follows the active one."""
        from app.database import revisions
        from app.database.connection import db
        if not project.is_open or not db.is_open:
            return
        marks: dict[int, tuple[str, str]] = {}
        locked: set[int] = set()
        for sh in project.get_sheets():
            now = revisions.status(sh["id"])
            if now.locked:
                locked.add(sh["id"])
            tip = now.text
            if now.changed:
                tip += ":\n" + "\n".join(f"  • {c}" for c in now.changes[:8]) + ("\n  …" if len(now.changes) > 8 else "")
            marks[sh["id"]] = (f" {revisions.CHANGED_MARK}" if now.changed else "", tip)
        self._sheet_panel.set_revision_marks(marks)
        self._sheet_panel.set_locked(locked)
        for view in self._views.values():
            if view.pane is not None:
                view.pane.set_locked(view, view.sheet_id in locked)
        self._revisions_at = db.conn.total_changes
        sheet_id = self._current_sheet_id
        self._start_next_act.setEnabled(bool(sheet_id) and revisions.status(sheet_id).locked)

    def _follow_revisions(self) -> None:
        """After any change of the project (the timer): the title blocks' Rev. boxes and the tree's marks."""
        from app.database.connection import db
        if not project.is_open or not db.is_open or db.conn.total_changes == getattr(self, "_revisions_at", -1):
            return
        if (self._scene is not None and self._scene.busy()) or self._carry is not None:
            return
        self._refresh_title_blocks()

    @named("Release Revision")
    def _release_revision(self) -> None:
        """Sheet → Release Revision…"""
        from app.windows.dialogs.revision_dialogs import ReleaseDialog
        if not project.is_open:
            return
        from app.exports.release_outbox import outbox
        outbox.prune()                  # what an undone release had drawn is not written
        dlg = ReleaseDialog(self._current_sheet_id, self)
        if dlg.exec() != ReleaseDialog.DialogCode.Accepted or not dlg.released:
            return
        self._after_release(dlg.released, dlg.write_pdf)

    def _after_release(self, released: list, write_pdf: bool = False) -> None:
        names = {sh["id"]: sh["name"] for sh in project.get_sheets()}
        said = ", ".join(f"{names.get(r.sheet_id, '?')} as {r.revision}" for r in released[:4])
        undo.describe(said + (f" +{len(released) - 4}" if len(released) > 4 else ""))
        self._refresh_title_blocks()
        pdfs = self.draw_release_pdfs(released) if write_pdf else 0
        self.statusBar().showMessage(
            f"Released {said}{' …' if len(released) > 4 else ''}." +
            (f" {pdfs} PDF{'s' if pdfs != 1 else ''} will be written to Exports/Released when the project "
             "is saved." if pdfs else ""), 12000)

    # ── Release outputs (Phase 11c part 3, §162 point 8) ─────────────────────

    def _release_options(self):
        """How a release's PDFs are written: long pages as last chosen in Export PDF…."""
        from app.exports import sheet_pdf
        long_pages = str(app_settings("SheetOutput").value("long_pages", sheet_pdf.LONG_USER_UNIT))
        if long_pages not in sheet_pdf.LONG_PAGES:
            long_pages = sheet_pdf.LONG_USER_UNIT
        return sheet_pdf.Options(long_pages=long_pages)

    def draw_release_pdfs(self, released: list) -> int:
        """
        A PDF of each sheet just released (§162 point 8a): the sheet as
        released, at its size, into the outbox — moved to Exports/Released
        when the project is saved. Returns how many were drawn.
        """
        from app.database.sheet_numbers import sheet_label
        from app.exports import run
        from app.exports import sheet_pages as sp
        from app.exports.release_outbox import SHEET, outbox
        from app.windows.dialogs.sheet_output_dialog import Pick
        count = 0
        for r in released:
            name = (f"{run.safe(project.name or 'Project')} – {run.safe(sheet_label(r.sheet_id))} – "
                    f"Rev {run.safe(r.revision)}.pdf")
            path = outbox.place(name)
            try:
                self.output_sheets([Pick(r.sheet_id, sp.SIZE, "A3")], self._release_options(), True, path)
            except OSError as exc:
                QMessageBox.warning(self, "Release Revision", f"The PDF of the release could not be drawn:\n{exc}")
                continue
            outbox.add(SHEET, r.id, r.revision, path)
            count += 1
        return count

    @named("Release Project Version")
    def _release_project_version(self) -> None:
        """Project → Release Project Version…"""
        from app.exports.release_outbox import outbox
        from app.windows.dialogs.project_version_dialogs import ProjectVersionDialog
        if not project.is_open:
            return
        outbox.prune()
        dlg = ProjectVersionDialog(self)
        if dlg.exec() != ProjectVersionDialog.DialogCode.Accepted or dlg.version is None:
            return
        self._after_version(dlg.version, dlg.released, dlg.package, dlg.file_sets)

    def _after_version(self, version, released: list, package: bool, file_sets) -> None:
        undo.describe(version.version)
        self._refresh_title_blocks()
        files = 0
        try:
            files = self.draw_version_outputs(version, package, file_sets)
        except OSError as exc:
            QMessageBox.warning(self, "Release Project Version",
                                f"{version.version} is released, but its files could not be drawn:\n{exc}")
        self.statusBar().showMessage(
            f"Released project version {version.version}: {len(released)} sheet{'s' if len(released) != 1 else ''} "
            "released." + (f" {files} file{'s' if files != 1 else ''} will be written to Exports/Released/"
                           f"{version.folder_name} when the project is saved." if files else ""), 15000)

    def draw_version_outputs(self, version, package: bool = True, file_sets=None) -> int:
        """
        What a project version writes (§162 point 8b), drawn now into the
        outbox: the drawing package of every sheet and — file_sets, a
        fileset.FileSet — a file set for each harness. Returns the file count.
        """
        from app.database.connection import db
        from app.exports import package as pkg
        from app.exports import publications as pubs
        from app.exports import run
        from app.exports import sheet_pages as sp
        from app.exports.release_outbox import VERSION, outbox
        from app.windows.dialogs.sheet_output_dialog import Pick
        if not package and file_sets is None:
            return 0
        folder = outbox.place(version.folder_name)
        folder.mkdir(parents=True, exist_ok=True)
        opts = self._release_options()
        harnesses = [r["id"] for r in db.fetchall("SELECT id FROM harnesses ORDER BY order_index, name")]
        if package:
            picks = [Pick(sh["id"], sp.SIZE, "A3") for sh in project.get_sheets()]
            spec = pkg.Spec(pubs.PACKAGE_TITLE, True, True, run.Choice(harnesses, {run.BOM}, True), True,
                            version.version)
            name = f"{run.safe(project.name or 'Project')} – {pubs.PACKAGE_TITLE} – {run.safe(version.version)}.pdf"
            if picks:
                self.output_sheets(picks, opts, True, folder / name, spec=spec)
        if file_sets is not None and harnesses:
            self.export_file_sets(harnesses, file_sets, folder, self._release_options())
        item = outbox.add(VERSION, version.id, version.version, folder)
        return item.files

    def _project_history(self) -> None:
        from app.windows.dialogs.project_version_dialogs import ProjectHistoryDialog
        if project.is_open:
            ProjectHistoryDialog(self).exec()

    def open_file_sets(self, harness_id: int | None = None) -> None:
        """File → Export Harness File Sets…"""
        if not project.is_open:
            return
        from app.windows.dialogs.file_set_dialog import FileSetDialog
        FileSetDialog(self, harness_id).exec()

    def export_file_sets(self, harness_ids: list[int], fs, folder: Path, opts=None) -> list[Path]:
        """A file set (fileset.FileSet) for each of the harnesses, each in its own folder below `folder`."""
        from PySide6.QtWidgets import QApplication

        from app.database.sheet_numbers import sheet_label
        from app.exports import fileset, sheet_pdf
        opts = opts or self._release_options()
        sheets = {hid: fileset.harness_sheet(hid) for hid in harness_ids}
        written: list[Path] = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            with self.print_scenes([sid for sid in sheets.values() if sid]) as scenes:
                for hid in harness_ids:
                    sid = sheets[hid]
                    job = None
                    if sid and sid in scenes:
                        scene = scenes[sid]
                        mode, paper = fs.mode_for(scene.page_width_mm, scene.page_height_mm)
                        job = sheet_pdf.SheetJob(sid, scene, sheet_label(sid), mode, paper,
                                                 sheet_pdf.release_note(sid))
                    written += fileset.write(hid, folder, fs, job, opts)
        finally:
            QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(f"{len(written)} file{'s' if len(written) != 1 else ''} written to {folder}",
                                     8000)
        return written

    def _revision_history(self) -> None:
        from app.windows.dialogs.revision_dialogs import HistoryDialog
        if self._current_sheet_id:
            HistoryDialog(self._current_sheet_id, self).exec()

    @named("Start Next Revision")
    def _start_next_revision(self) -> None:
        from app.database import revisions
        sheet_id = self._current_sheet_id
        if not sheet_id or not revisions.status(sheet_id).locked:
            return
        revisions.start_next(sheet_id)
        self._refresh_title_blocks()
        now = revisions.status(sheet_id)
        self.statusBar().showMessage(f"The sheet is open for changes; it stays {now.revision} until it is "
                                     "released again.", 8000)

    @named("Revision Settings")
    def _revision_settings(self) -> None:
        from app.windows.dialogs.revision_dialogs import RevisionSettingsDialog
        if not project.is_open:
            return
        dlg = RevisionSettingsDialog(self)
        if dlg.exec() == RevisionSettingsDialog.DialogCode.Accepted and dlg.changed:
            self._refresh_title_blocks()
            self.statusBar().showMessage("Revision settings saved.", 5000)

    def _locked(self, sheet_id: int | None) -> bool:
        """This sheet is released and locked: say so in the status bar (nothing is changed)."""
        from app.database import revisions
        why = revisions.lock_refusal(sheet_id) if sheet_id else ""
        if why:
            self.statusBar().showMessage(why, 8000)
        return bool(why)

    @named("Edit Title Block")
    def _edit_title_block(self) -> None:
        """Sheet → Title Block… / double-click the title block."""
        from app.database import title_block as tb
        from app.windows.dialogs.title_block_dialog import TitleBlockDialog
        sheet_id = self._current_sheet_id
        if not sheet_id or not project.is_open or self._locked(sheet_id):
            return
        was_on = tb.shown(sheet_id)[0]
        dlg = TitleBlockDialog(sheet_id, self)
        if dlg.exec() != TitleBlockDialog.DialogCode.Accepted or not dlg.changed:
            return
        self._refresh_title_blocks()
        note = "Title block saved."
        under = tb.under_block(sheet_id) if not was_on else []
        if under:                        # switched on over what is drawn there: nothing is moved
            note = (f"The title block now covers {', '.join(under[:5])}{' …' if len(under) > 5 else ''} — "
                    "move them clear of it (rule check: TITLE_BLOCK).")
        self.statusBar().showMessage(note, 10000)

    def _preferences(self) -> None:
        from app.windows.dialogs.title_block_dialog import PreferencesDialog
        PreferencesDialog(self).exec()

    @named("Make Landscape")
    def _make_landscape(self, sheet_id: int | None) -> bool:
        """Turn a portrait sheet; only an empty one (§156). Says why not in the status bar."""
        from app.database import title_block as tb
        if not sheet_id or self._locked(sheet_id):
            return False
        try:
            tb.make_landscape(sheet_id)
        except ValueError as exc:
            self.statusBar().showMessage(str(exc), 8000)
            return False
        view = self._views.get(sheet_id)
        sheet = project.get_sheet(sheet_id)
        if view is not None and sheet is not None:
            self._build_view(view, sheet)
            if view.canvas is not None:
                view.canvas.fit_page()
            if view is self._active_view:
                self._activate(view, sheet)
        if sheet is not None:
            self.statusBar().showMessage(f"{sheet['name']} is now landscape "
                                         f"({sheet['page_width_mm']:.0f} × {sheet['page_height_mm']:.0f} mm).", 6000)
        return True

    def _new_canvas(self, view: SheetView, scene: SheetScene) -> SheetCanvas:
        canvas = SheetCanvas(scene)
        canvas.cursor_moved.connect(self._on_cursor_moved)
        canvas.zoom_changed.connect(lambda scale, v=view: self._active_view is v and self._on_zoom_changed(scale))
        # Ctrl+click cross-navigation
        canvas.ctrl_click_instance.connect(self._on_canvas_ctrl_click)
        canvas.ctrl_click_segment.connect(self._on_canvas_ctrl_click_segment)
        canvas.ctrl_click_wire.connect(self._on_canvas_ctrl_click_wire)
        canvas.crosshair_key.connect(self._crosshair_act.toggle)
        if self._device_tree_panel:
            canvas.ctrl_click_accessory.connect(self._device_tree_panel.highlight_accessory)
        if self._device_tree_panel:
            canvas.plain_left_click.connect(self._device_tree_panel.clear_highlight)
        # Tabs are dragged onto an area (its frame), not into the drawing.
        canvas.setAcceptDrops(False)
        canvas.viewport().setAcceptDrops(False)
        canvas.viewport().installEventFilter(self)
        canvas.setProperty("sheet_id", view.sheet_id)
        return canvas

    def eventFilter(self, obj, event) -> bool:  # type: ignore[override]
        """
        A click into a sheet that is not active makes it active first. A
        selection dragged out of its sheet is watched: held over another
        sheet's tab, its row in the Sheet tree or another area, it is
        carried there (§157).
        """
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress:
            canvas = obj.parent() if obj is not None else None
            sheet_id = canvas.property("sheet_id") if canvas is not None else None
            view = self._views.get(sheet_id) if sheet_id is not None else None
            if view is not None and view is not self._active_view and view.canvas is canvas:
                self._sync_views()
                self._activate(view)
        elif kind == QEvent.Type.MouseMove and self._carry is None \
                and event.buttons() & Qt.MouseButton.LeftButton:
            canvas = obj.parent() if obj is not None else None
            sheet_id = canvas.property("sheet_id") if canvas is not None else None
            view = self._views.get(sheet_id) if sheet_id is not None else None
            if (view is not None and view.canvas is canvas and view.scene is not None
                    and view.scene._move_session is not None and not view.is_harness):
                self._watch_drag(view, obj, event.globalPosition().toPoint())
        elif kind == QEvent.Type.MouseButtonRelease and self._drag_hover is not None:
            self._end_drag_hover()
        return super().eventFilter(obj, event)  # type: ignore[arg-type]

    # ── Moving items to another sheet (§157, windows/sheet_carry.py) ──────────

    def _fill_move_to_sheet_menu(self) -> None:
        """Edit → Move Selection to Sheet: the other logical sheets."""
        menu = self._move_to_sheet_menu
        menu.clear()
        scene = self._scene
        ok = scene is not None and self._harness_editor is None and bool(scene.selectedItems())
        sheets = [sh for sh in project.get_sheets()
                  if sh["sheet_type"] != "harness" and sh["id"] != self._current_sheet_id] if ok else []
        for sh in sheets:
            number = (sh.get("number") or "").strip()
            act = menu.addAction(f"{number}  {sh['name']}" if number else sh["name"])
            act.triggered.connect(lambda _checked=False, sid=sh["id"]: self.move_selection_to_sheet(sid))
        if not sheets:
            menu.addAction("Select items on a logical sheet first" if not ok
                           else "No other logical sheet — add one first").setEnabled(False)

    def move_selection_to_sheet(self, target_sheet_id: int) -> bool:
        """
        Move to Sheet ▸: the target sheet opens with the selection's outlines
        on the cursor; a click puts them down (red: they would collide — the
        click then cancels), Esc cancels. Returns whether the carry started.
        """
        from app.database.op_base import OperationRefused
        from app.windows import sheet_carry
        scene = self._scene
        if scene is None or self._harness_editor is not None or self._carry is not None:
            return False
        if self._locked(scene.sheet_id) or self._locked(target_sheet_id):
            return False
        try:
            plan = sheet_carry.selection_plan(scene)
        except OperationRefused as exc:
            self.statusBar().showMessage(f"Not moved: {exc}", 8000)
            return False
        shapes = sheet_carry.shapes_of(scene, plan)
        return sheet_carry.SheetCarry(self, plan, shapes, target_sheet_id, drag=False).start()

    def _watch_drag(self, view: SheetView, viewport, global_pos) -> None:
        """A selection is being dragged: is it held over another sheet?"""
        from app.windows import sheet_carry
        inside = viewport.rect().contains(viewport.mapFromGlobal(global_pos))
        found = None if inside else sheet_carry.sheet_under(self, global_pos)
        if found is None or found[0] == view.sheet_id:
            if self._drag_hover is not None:
                self._end_drag_hover()
            return
        sheet_id, at_once = found
        if self._drag_hover is not None and self._drag_hover[1] == sheet_id:
            return
        sheet = project.get_sheet(sheet_id)
        if sheet is None:
            return
        self._drag_hover = (view, sheet_id)
        if sheet["sheet_type"] == "harness":
            self._hover_timer.stop()
            self.statusBar().showMessage(f"{sheet['name']} is a harness sheet: items move between logical "
                                         "sheets only.", 5000)
            return
        self.statusBar().showMessage(f"Hold to move the selection to {sheet['name']}…", 3000)
        self._hover_timer.start(0 if at_once else sheet_carry.HOVER_MS)

    def _end_drag_hover(self) -> None:
        self._hover_timer.stop()
        self._drag_hover = None

    def _on_drag_hover_timeout(self) -> None:
        hover, self._drag_hover = self._drag_hover, None
        if hover is None:
            return
        view, sheet_id = hover
        if view.scene is not None and view.scene._move_session is not None:
            self._start_drag_carry(view, sheet_id)

    def _start_drag_carry(self, view: SheetView, target_sheet_id: int) -> bool:
        """
        The dragged selection goes back to where it was on its own sheet and
        is carried to the target sheet as outlines, the mouse button still
        down: releasing it there drops it.
        """
        from app.database.op_base import OperationRefused
        from app.windows import sheet_carry
        scene = view.scene
        if scene is None or scene._move_session is None or self._carry is not None:
            return False
        session, scene._move_session = scene._move_session, None
        grabbed = session.grabbed
        grabber = scene.mouseGrabberItem()
        if grabber is not None:
            grabber.ungrabMouse()               # first: on the way back nothing snaps to the grid or mates
            from app.canvas.items.placement_item import PlacementItem
            if isinstance(grabber, PlacementItem):
                grabber._dragging = False
        session.cancel()
        try:
            plan = sheet_carry.selection_plan(scene)
        except OperationRefused as exc:
            self.statusBar().showMessage(f"Not moved: {exc}", 8000)
            return False
        shapes = sheet_carry.shapes_of(scene, plan, grabbed)
        return sheet_carry.SheetCarry(self, plan, shapes, target_sheet_id, drag=True).start()

    def _activate(self, view: SheetView, sheet: dict | None = None) -> None:
        """Make an open sheet the one menus and tools work on; bring its tab forward."""
        self._active_view = view
        if view.pane is not None:
            view.pane.bring_to_front(view)
            self._last_pane = view.pane
        self._outline_active()
        sheet = sheet or project.get_sheet(view.sheet_id)
        if sheet is None:
            return
        if view.scene is not None:
            self._show_title_block(view.scene)       # "3 of 19" follows sheets added or deleted
        detail = self._harness_sheet_detail(sheet) if sheet["sheet_type"] == "harness" else ""
        self._update_sheet_actions(sheet)
        self._sheet_panel.select_sheet(view.sheet_id)
        self._mark_open_sheets()
        self._status_sheet.setText(
            f"{project.name}  →  {sheet['name']} "
            f"({sheet['page_width_mm']:.0f} × {sheet['page_height_mm']:.0f} mm){detail}"
        )
        if view.canvas is not None:
            self._on_zoom_changed(view.canvas.current_scale())
            view.canvas.setFocus()
        self._on_mode_changed(view.scene.mode if view.scene is not None else SceneMode.SELECT)

    def _present_none(self) -> None:
        """No sheet active (none open, or the last tab closed)."""
        self._active_view = None
        self._outline_active()
        self._update_sheet_actions(None)
        self._mark_open_sheets()
        self._status_sheet.setText(project.name if project.is_open else "No project open")
        self._status_zoom.setText("")
        self._on_mode_changed(SceneMode.SELECT)

    def _outline_active(self) -> None:
        if self._area is None:
            return
        split = len(self._area.visible_panes()) > 1
        active = self._active_view.pane if self._active_view is not None else None
        for pane in self._area.panes:
            pane.set_active(split and pane is active)

    def _mark_open_sheets(self) -> None:
        self._sheet_panel.set_open_sheets(set(self._views), self._current_sheet_id)

    def _on_view_shown(self, view: SheetView) -> None:
        """A tab clicked to the front: it becomes the active sheet (redrawn if out of date)."""
        if view is not self._active_view:
            self._open_sheet(view.sheet_id)

    def _on_pane_pressed(self, pane: SheetPane) -> None:
        view = pane.current_view()
        if view is not None and view is not self._active_view:
            self._open_sheet(view.sheet_id)

    def _sync_views(self) -> None:
        """
        After a change, the other visible sheets redraw from the project (hidden
        tabs when they are shown). The active sheet made the change, so it is
        current; rebuilding the others is upkeep, not a change of theirs.
        """
        from app.database.connection import db
        if self._area is None or not db.is_open:
            return
        now = db.conn.total_changes
        active = self._active_view
        if active is not None:
            active.built_at = now
        for view in self._area.visible_views():
            if view is not active and view.built_at < now:
                sheet = project.get_sheet(view.sheet_id)
                if sheet is not None:
                    self._build_view(view, sheet, background=True)
        after = db.conn.total_changes
        if after != now:
            for view in self._views.values():
                if view.built_at >= now:
                    view.built_at = after

    def _close_active_sheet(self) -> None:
        """File → Close Sheet (Cmd+W)."""
        if self._active_view is not None:
            self._close_view(self._active_view)

    def _close_view(self, view: SheetView) -> None:
        """Close a sheet's tab: only the view goes; the next tab of its area becomes active."""
        pane = view.pane
        if self._carry is not None and self._carry.target == view.sheet_id:
            self._carry.cancel()
        if pane is not None:
            pane.remove_view(view)
        self._views.pop(view.sheet_id, None)
        if view.canvas is not None:
            view.canvas.deleteLater()
        view.canvas = view.scene = view.harness_editor = None
        if view is not self._active_view:
            self._mark_open_sheets()
            return
        self._active_view = None
        visible = self._area.visible_views() if self._area is not None else []
        nxt = (pane.current_view() if pane is not None else None) or next(iter(visible), None)
        if nxt is not None:
            self._open_sheet(nxt.sheet_id)
        else:
            self._present_none()

    def set_sheet_layout(self, name: str) -> None:
        """View → Sheet Layout: one area, left / right, top / bottom, four quadrants."""
        if name not in LAYOUT_TITLES:
            return
        app_settings("MainWindow").setValue("sheet_layout", name)
        self._layout_acts[name].setChecked(True)
        if self._area is None:
            return
        self._area.set_layout(name)
        self._sync_views()
        if self._active_view is not None:
            self._activate(self._active_view)
        else:
            self._outline_active()

    def _on_move_requested(self, view: SheetView, target: str) -> None:
        """A tab's right-click → Move to …: another area, or (one area) split with it there."""
        if self._area is None:
            return
        if self._area.layout_name == LAYOUT_SINGLE and target in SPLIT_TARGETS:
            layout, index = SPLIT_TARGETS[target]
            self.set_sheet_layout(layout)
            first, second = self._area.panes[0], self._area.panes[1]
            if index == 1:
                self._move_view(view, second)
            else:                         # this tab stays first; the others go to the other side
                for other in list(first.ordered_views()):
                    if other is not view:
                        first.remove_view(other)
                        second.add_view(other, front=False)
                self._activate(view)
            return
        pane = self._area.pane_named(target)
        if pane is not None:
            self._move_view(view, pane)

    def _move_view_to(self, sheet_id: int, pane: SheetPane) -> None:
        """A tab dropped on an area."""
        view = self._views.get(sheet_id)
        if view is not None:
            self._move_view(view, pane)

    def _move_view(self, view: SheetView, pane: SheetPane) -> None:
        if view.pane is pane:
            return
        if view.pane is not None:
            view.pane.remove_view(view)
        pane.add_view(view)
        self._sync_views()
        self._activate(view)

    # ── Found items in the other visible areas (§101) ─────────────────────────

    def _found_items(self, view: SheetView, refs: list) -> list:
        """The items of refs drawn on this view's sheet."""
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.wire_item import WireItem
        from app.database.connection import db
        from app.database.wires import physical_wire_of
        if view.scene is None:
            return []
        conns: set[int] = set()
        for kind, ident in refs:
            if kind == "wire":
                conns |= {c.id for c in physical_wire_of(ident)} | {ident}
        instances = {i for k, i in refs if k == "instance"}
        ed = view.harness_editor
        if ed is None:
            return [it for it in view.scene.items()
                    if (isinstance(it, PlacementItem) and it.instance_id in instances)
                    or (isinstance(it, WireItem) and it.segment.connection_id in conns)]
        found: list = []
        for kind, ident in refs:
            got: list = []
            if kind == "instance":
                got = [ed.node_for_instance(ident)]
            elif kind == "wire":
                parts = {c.id for c in physical_wire_of(ident)} | {ident}
                route = next((ed.routes[c] for c in parts if c in ed.routes), None)
                got = [ed.segments.get(s) for s in (route.segment_ids if route else [])]
                if not any(got):        # a jumper, or not routed: the connectors at its ends
                    row = db.fetchone("SELECT from_instance_id, to_instance_id FROM wire_connections "
                                      "WHERE id = ?", (ident,))
                    ends = (row["from_instance_id"], row["to_instance_id"]) if row else ()
                    got = [ed.node_for_instance(i) for i in dict.fromkeys(ends) if i]
            elif kind == "accessory":
                got = [ed.accessories.items.get(ident)]
            elif kind == "segment":
                got = [ed.segments.get(ident)]
            found += [g for g in got if g is not None and g not in found]
        return found

    def _echo_found(self, refs: list) -> None:
        """
        View → Show Found Items in → All Visible Areas: the other visible
        sheets that have these items select and centre them too. Hidden tabs
        are left alone.
        """
        from app.canvas.items.wire_item import WireItem
        if self._area is None or not refs or not self._found_all_act.isChecked():
            return
        for view in self._area.visible_views():
            if view is self._active_view or view.scene is None or view.canvas is None:
                continue
            items = self._found_items(view, refs)
            if not items:
                continue
            view.scene.clearSelection()
            rect = None
            for it in items:
                it.setSelected(True)
                if isinstance(it, WireItem):
                    it.selected_leg = None
                    it.update()
                r = it.sceneBoundingRect()
                rect = r if rect is None else rect.united(r)
            if rect is not None:
                view.canvas.centerOn(rect.center())

    def _open_harness_sheet(self, sheet: dict, scene: SheetScene) -> None:
        from app.canvas.harness_editor import HarnessEditor
        editor = HarnessEditor(scene, sheet, self)
        editor.status.connect(lambda msg: self.statusBar().showMessage(msg, 8000))
        editor.changed.connect(self._on_harness_changed)
        self._harness_editor = editor
        editor.load()
        if sheet.get("harness_id") is None:
            self.statusBar().showMessage(
                "This harness sheet shows no harness yet — Sheet → Assign Harness…", 10000)

    @staticmethod
    def _harness_sheet_detail(sheet: dict) -> str:
        from app.database.instance_queries import get_all_harnesses
        names = {h.id: h.name for h in get_all_harnesses()}
        hid = sheet.get("harness_id")
        name = names.get(hid, "no harness") if hid is not None else "no harness"
        scale = "1:1" if sheet.get("true_scale") else "not to scale"
        return f"  ·  {name}, {scale}"

    def _on_harness_changed(self) -> None:
        """Segments, lengths or harness membership changed on the open harness sheet."""
        undo.name_step("Edit Harness Sheet")
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        nav = getattr(self, "_navigator", None)
        if nav is not None and nav.isVisible():
            nav.reload_nets()

    def open_export_dialog(self, harness_id: int | None = None, infrastructure: bool = False,
                           parent=None) -> None:
        """File → Export Reports… / the Navigator's Export…: the harness shown is ticked."""
        if not project.is_open:
            return
        from app.windows.dialogs.export_dialog import ExportDialog
        if harness_id is None and not infrastructure and self._harness_editor is not None:
            harness_id = self._harness_editor.harness_id     # the open harness sheet's
        ExportDialog(parent or self, harness_id, infrastructure).exec()

    # ── PDF and printing (Phase 11c, §162) ───────────────────────────────────

    def open_sheet_output(self, printing: bool = False) -> None:
        """File → Export PDF… / Print…: the open sheet is chosen."""
        if not project.is_open:
            return
        from app.windows.dialogs.sheet_output_dialog import SheetOutputDialog
        SheetOutputDialog(self, printing, self._current_sheet_id).exec()
        undo.name_step("Edit Publications")         # a publication saved or deleted in it: one step
        self._refresh_modified()

    @contextmanager
    def print_scenes(self, sheet_ids: list[int]):
        """
        A scene for every sheet, current with the project: an open sheet's own
        (rebuilt if it is behind), else one built for the moment and dropped after.
        """
        from app.database.connection import db
        scenes: dict[int, SheetScene] = {}
        made: list[SheetView] = []
        try:
            for sid in sheet_ids:
                sheet = project.get_sheet(sid)
                if sheet is None:
                    continue
                view = self._views.get(sid)
                if view is None:
                    view = SheetView(sid, sheet["sheet_type"], sheet["name"])
                    made.append(view)
                    self._build_view(view, sheet, background=True)
                elif view.scene is None or (view is not self._active_view
                                            and view.built_at < db.conn.total_changes):
                    self._build_view(view, sheet, background=True)
                assert view.scene is not None
                scenes[sid] = view.scene
            yield scenes
        finally:
            for view in made:
                if view.canvas is not None:
                    view.canvas.deleteLater()
                view.canvas = view.scene = view.harness_editor = None

    def output_sheets(self, picks: list, opts, mark_unreleased: bool = True, path: Path | None = None,
                      printer=None, spec=None) -> Path | None:
        """
        The picked sheets (dialog `Pick`s) as one PDF at `path`, or on `printer`.
        Several sheets get port links and bookmarks; `spec` (package.Spec) adds
        a cover, a sheet index and reports.
        """
        from PySide6.QtWidgets import QApplication

        from app.database.sheet_numbers import sheet_label
        from app.exports import package, sheet_pdf
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            with self.print_scenes([p.sheet_id for p in picks]) as scenes:
                jobs = [sheet_pdf.SheetJob(p.sheet_id, scenes[p.sheet_id], sheet_label(p.sheet_id), p.mode, p.paper,
                                           sheet_pdf.release_note(p.sheet_id) if mark_unreleased else "")
                        for p in picks if p.sheet_id in scenes]
                if printer is not None:
                    if spec is not None:
                        package.print_package(jobs, printer, opts, spec)
                    else:
                        sheet_pdf.print_jobs(jobs, printer, opts)
                    return None
                assert path is not None
                if not opts.title:
                    opts.title = path.stem
                if spec is not None or len(jobs) > 1:
                    written = package.write(jobs, path, opts, spec)
                else:
                    written = sheet_pdf.write_pdf(jobs, path, opts)
        finally:
            QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(f"PDF written: {written.name}", 8000)
        return written

    def output_publication(self, pub, path: Path | None = None, printer=None) -> Path | None:
        """A publication (the Export PDF dialog's choices, saved or not) as a PDF at `path`, or on `printer`."""
        from app.exports import package, run, sheet_pdf
        from app.exports import sheet_pages as sp
        from app.windows.dialogs.sheet_output_dialog import Pick
        picks = [Pick(sid, mode, pub.tile_paper if mode == sp.TILES else pub.fit_paper)
                 for sid, mode in pub.sheet_modes()]
        opts = sheet_pdf.Options(black_and_white=pub.black_and_white, long_pages=pub.long_pages)
        spec = None
        if pub.package:
            reports = run.Choice(list(pub.report_harnesses), set(pub.workbooks), pub.infrastructure)
            if not ((reports.harnesses and reports.workbooks) or reports.infrastructure):
                reports = None
            spec = package.Spec(pub.title, pub.cover, pub.index, reports, pub.pieces)
        return self.output_sheets(picks, opts, pub.mark_unreleased, path, printer, spec)

    def _fill_publication_menu(self) -> None:
        from app.exports import publications as pubs
        menu = self._publication_menu
        menu.clear()
        saved = pubs.all_publications() if project.is_open else []
        for pub in saved:
            menu.addAction(pub.name).triggered.connect(lambda _on=False, n=pub.name: self.export_publication(n))
        if not saved:
            none = menu.addAction("No publications yet — save one in Export PDF…")
            none.setEnabled(False)

    def publication_path(self, name: str) -> Path:
        import datetime

        from app.exports import run
        return run.default_folder() / (f"{run.safe(project.name or 'Project')} – {run.safe(name)} – "
                                       f"{datetime.date.today().isoformat()}.pdf")

    def export_publication(self, name: str, ask: bool = True) -> Path | None:
        """File → Export Publication → ‹name›: its PDF into the Exports folder, from the sheets as they stand."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        from app.exports import publications as pubs
        saved = pubs.get(name)
        pub = pubs.present(saved) if saved is not None else None
        if pub is None or not pub.sheets:
            if ask:
                QMessageBox.information(self, "Export Publication",
                                        f"\"{name}\" has no sheets left in this project.")
            return None
        path = self.publication_path(name)
        if ask and path.exists():
            reply = QMessageBox.question(self, "Export Publication", f"{path.name} already exists.\n\nReplace it?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if reply != QMessageBox.StandardButton.Yes:
                return None
        try:
            written = self.output_publication(pub, path=path)
        except OSError as exc:
            QMessageBox.critical(self, "Export Publication", f"Could not write the PDF:\n{exc}")
            return None
        if ask and written is not None:
            box = QMessageBox(self)
            box.setWindowTitle("Export Publication")
            box.setText(f"Written to\n{written}")
            open_pdf = box.addButton("Open PDF", QMessageBox.ButtonRole.ActionRole)
            open_folder = box.addButton("Open Folder", QMessageBox.ButtonRole.ActionRole)
            box.addButton(QMessageBox.StandardButton.Close)
            box.exec()
            if box.clickedButton() is open_pdf:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(written)))
            elif box.clickedButton() is open_folder:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(written.parent)))
        return written

    @named("Project Settings")
    def _project_settings(self) -> None:
        """File → Project Settings…: enforcement mode, ambient temperature."""
        if not project.is_open:
            return
        from app.windows.dialogs.project_settings_dialog import ProjectSettingsDialog
        dlg = ProjectSettingsDialog(self)
        if dlg.exec() != ProjectSettingsDialog.DialogCode.Accepted or not dlg.changed:
            return
        # the settings changed, not the wires the re-check below touches (§165)
        words = list(dict.fromkeys(dlg.changed_words))
        undo.describe(", ".join(words[:3]) + (f" +{len(words) - 3}" if len(words) > 3 else ""))
        if dlg.renamed:                 # the title, the status bar and the exports follow
            self.setWindowTitle(f"{project.name}[*] — {APP_FULL_TITLE}")
            if self._active_view is not None:
                self._activate(self._active_view)
            else:
                self._present_none()
            self._refresh_modified()
        # Everything that shows violations or lengths depends on these.
        if self._harness_editor is not None:
            self._harness_editor.refresh()
        else:
            self._sync_wires()
        self._on_harness_changed()   # Device Tree and Net List
        self._refresh_title_blocks()
        self.statusBar().showMessage("Project settings saved.", 5000)

    @named("Grid Settings")
    def _grid_settings(self) -> None:
        """Sheet → Grid Settings…: project defaults and this sheet's override."""
        if not self._current_sheet_id or not self._scene:
            return
        from app.windows.dialogs.grid_settings_dialog import GridSettingsDialog
        dlg = GridSettingsDialog(self._current_sheet_id, self)
        if dlg.exec() != GridSettingsDialog.DialogCode.Accepted:
            return
        self._apply_grid()

    @named("Text Size")
    def _text_size(self) -> None:
        """Sheet → Text Size…: project default and this sheet's own size."""
        if not self._current_sheet_id or not self._scene:
            return
        from app.windows.dialogs.text_size_dialog import TextSizeDialog
        dlg = TextSizeDialog(self._current_sheet_id, self)
        if dlg.exec() != TextSizeDialog.DialogCode.Accepted:
            return
        self.apply_text_size()

    def apply_text_size(self) -> None:
        """Show the open sheet with its current text size."""
        if not self._current_sheet_id or not self._scene:
            return
        scale, own = project.sheet_text_scale(self._current_sheet_id)
        self._scene.set_text_scale(scale)
        self._refresh_modified()
        self.statusBar().showMessage(
            f"Text size on this sheet: {scale * 100:g} %" + ("" if own else " (project default)"), 5000)

    def _apply_grid(self) -> None:
        """Show the open sheet with its current effective grid."""
        if not self._current_sheet_id or not self._scene:
            return
        display, snap, _own = project.sheet_grid(self._current_sheet_id)
        wire = project.sheet_wire_grid(self._current_sheet_id)[0]
        self._scene.set_display_grid(display)
        self._scene.set_snap_grid(snap)
        self._scene.wire_snap_grid_mm = wire
        self.statusBar().showMessage(
            f"Grid: visible {display:g} mm, snap {snap:g} mm, wires {wire:g} mm.", 5000)

    def _toggle_wire_end_snap(self, on: bool) -> None:
        """View → Snap to Wire Ends: a preference, remembered between sessions."""
        app_settings("MainWindow").setValue("snap_wire_ends", on)
        for view in self._views.values():
            if view.scene is not None:
                view.scene.snap_wire_ends = on

    def _toggle_wire_middle_snap(self, on: bool) -> None:
        """View → Snap to Wire Middles (T-junctions): a preference."""
        app_settings("MainWindow").setValue("snap_wire_middles", on)
        for view in self._views.values():
            if view.scene is not None:
                view.scene.snap_wire_middles = on

    def _toggle_scale_check(self, on: bool) -> None:
        if self._harness_editor is not None:
            self._harness_editor.set_scale_check(on)

    def set_appearance(self, style: str) -> None:
        """View → Appearance: switch style, redraw what is open (zoom and place kept)."""
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.port_item import SheetPortItem
        from app.utils import theme
        theme.set_style(style)
        for key, act in self._appearance_acts.items():
            act.setChecked(key == style)
        self._show_crosshair_look()                    # Standard is the look's own colour
        self._sheet_panel.apply_style()
        if self._device_tree_panel:
            self._device_tree_panel.apply_style()
        for view in list(self._views.values()):
            if view.scene is None:
                continue
            with self._acting_on(view):
                view.scene.apply_style()
                for item in view.scene.items():
                    if isinstance(item, (NetLabelItem, SheetPortItem)):
                        item.restyle()
                view.scene.relayout_labels()
                if view.harness_editor is not None:
                    view.harness_editor.refresh()
                view.scene.update()
        self.statusBar().showMessage(
            f"Appearance: {theme.STYLES[style]}. The Database Editor picks it up when reopened.", 6000)

    def _clear_highlight(self) -> None:
        """View → Clear Highlight (Escape): selection on every open sheet, Device Tree highlight."""
        for view in self._views.values():
            if view.scene is not None:
                view.scene.clearSelection()
        if self._device_tree_panel:
            self._device_tree_panel.clear_all()
        self.statusBar().showMessage("Highlight cleared.", 3000)

    def _toggle_crosshair(self, on: bool) -> None:
        """View → Crosshair (§187): every open sheet has it; a preference."""
        from app.canvas import crosshair
        crosshair.set_enabled(on)
        for view in self._views.values():
            if view.canvas is not None:
                view.canvas.crosshair.set_on(on)

    def _build_crosshair_look(self, colours: QMenu, widths: QMenu) -> None:
        """View → Crosshair Look ▸ Colour ▸ / Thickness ▸ (§188)."""
        from app.canvas import crosshair
        from app.canvas import markups as mk
        self._crosshair_colour_acts: dict[str, QAction] = {}
        self._crosshair_width_acts: dict[str, QAction] = {}
        colour_group, width_group = QActionGroup(self), QActionGroup(self)
        for name in crosshair.COLOURS:
            word = mk.COLOUR_WORDS.get(name, "Standard")
            act = colours.addAction(word)
            act.setProperty("strip_id", f"View/Crosshair Colour {word}")
            act.triggered.connect(lambda _c=False, n=name: self.set_crosshair_look(colour=n))
            self._crosshair_colour_acts[name] = colour_group.addAction(act)
        self._crosshair_colour_acts[crosshair.STANDARD].setToolTip("Follows View → Appearance")
        for name in crosshair.WIDTHS:
            act = widths.addAction(name.capitalize())
            act.setProperty("strip_id", f"View/Crosshair {name.capitalize()}")
            act.triggered.connect(lambda _c=False, n=name: self.set_crosshair_look(width=n))
            self._crosshair_width_acts[name] = width_group.addAction(act)
        for act in (*self._crosshair_colour_acts.values(), *self._crosshair_width_acts.values()):
            act.setCheckable(True)
        self._show_crosshair_look()

    def _show_crosshair_look(self) -> None:
        """The menu's ticks and colour squares (Standard's follows the look)."""
        from app.canvas import crosshair
        from app.windows.tool_strip import colour_icon
        for name, act in self._crosshair_colour_acts.items():
            act.setIcon(colour_icon(crosshair.hex_colour(name)))
            act.setChecked(name == crosshair.colour_name())
        for name, act in self._crosshair_width_acts.items():
            act.setChecked(name == crosshair.width_name())

    def set_crosshair_look(self, colour: str | None = None, width: str | None = None) -> None:
        """A colour or a thickness chosen: every open sheet shows it; a preference."""
        from app.canvas import crosshair
        crosshair.save_look(colour or crosshair.colour_name(), width or crosshair.width_name())
        self._show_crosshair_look()
        for view in self._views.values():
            if view.canvas is not None:
                view.canvas.crosshair.read_look()
        if not self._crosshair_act.isChecked():
            self.statusBar().showMessage("The crosshair is off: press C on a sheet to see it.", 6000)

    def _toggle_wire_colours(self, on: bool) -> None:
        """View → Wire Colours (§170): every open logical sheet shows it."""
        from app.canvas import wire_colours
        wire_colours.set_enabled(on)
        for view in self._views.values():
            if view.scene is not None and not view.is_harness:
                wire_colours.apply(view.scene)

    def _toggle_jumper_loops(self, on: bool) -> None:
        if self._harness_editor is not None:
            self._harness_editor.set_show_jumper_loops(on)

    def _toggle_markups(self, on: bool) -> None:
        if self._scene is not None:
            self._scene.markups.set_shown(on)

    def _start_markup(self, kind: str) -> None:
        """Draw → Markup ▸ (and the tool strip): the Markup tool with this shape (§182)."""
        scene = self._scene
        if scene is None:
            return
        scene.markups.kind = kind
        if scene.mode == SceneMode.MARKUP:
            scene.markups.cancel()
            self._on_mode_changed(SceneMode.MARKUP)      # another shape: the strip and status follow
        else:
            scene.set_mode(SceneMode.MARKUP)

    def _build_markup_colours(self) -> None:
        """The eight markup colours (Draw → Markup ▸ Colour ▸, the tool strip's colour button)."""
        from app.canvas import markups as mk
        menu = self._markup_colour_menu
        self._markup_colour_acts: dict[str, QAction] = {}
        for name, word in mk.COLOUR_WORDS.items():
            act = menu.addAction(mk.swatch(name), word)
            act.setCheckable(True)
            act.setProperty("strip_id", f"Draw/Markup Colour {word}")
            act.triggered.connect(lambda _c=False, n=name: self._set_markup_colour(n))
            self._markup_colour_acts[name] = act
        mk.colour_listeners.append(self._markup_colour_shown)
        self._markup_colour_shown(mk.current_colour())

    def _markup_colour_shown(self, colour: str) -> None:
        for name, act in self._markup_colour_acts.items():
            act.setChecked(name == colour)
        strip = getattr(self, "_tool_strip", None)
        if strip is not None:
            strip.show_colour(colour)

    def _set_markup_colour(self, colour: str) -> None:
        from app.canvas import markups as mk
        if self._scene is not None:
            self._scene.markups.set_colour(colour)       # the selected markups take it too
        else:
            mk.save_colour(colour)

    def _toggle_table_leaders(self, on: bool) -> None:
        if self._harness_editor is not None:
            self._harness_editor.set_show_table_leaders(on)

    @named("Assign to Harness")
    def _assign_harness(self) -> None:
        """
        Bind a harness sheet that has no harness (e.g. made before harness
        sheets were bound), or one with nothing drawn on it yet to another.
        """
        from PySide6.QtWidgets import QInputDialog
        from app.database import harness_queries as hq
        from app.database.connection import db
        if not self._current_sheet_id:
            return
        free = hq.harnesses_without_sheet()
        if not free:
            QMessageBox.information(self, "Assign Harness",
                                    "Every harness already has a harness sheet. "
                                    "Create a harness in the Device Tree first.")
            return
        names = [n for _, n in free]
        now = hq.sheet_harness_id(self._current_sheet_id)
        current = next((r["name"] for r in db.fetchall("SELECT id, name FROM harnesses") if r["id"] == now), None)
        prompt = (f"This sheet shows {current}; nothing is drawn on it yet.\nHarness drawn on this sheet:"
                  if current else "Harness drawn on this sheet:")
        name, ok = QInputDialog.getItem(self, "Assign Harness", prompt, names, 0, False)
        if not ok:
            return
        try:
            hq.set_sheet_harness(self._current_sheet_id, free[names.index(name)][0])
        except hq.HarnessError as exc:
            QMessageBox.warning(self, "Assign Harness", str(exc))
            return
        self._open_sheet(self._current_sheet_id)

    def _load_sheet_items(self, sheet_id: int, scene: SheetScene) -> None:
        """Load all persisted canvas items onto the scene."""
        from app.canvas.items.wire_item import WireItem
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.placement_item import PlacementItem
        from app.database.net_queries import (
            get_wire_segments_for_sheet, get_net_labels_for_sheet,
            get_sheet_ports_for_sheet,
        )
        from app.database.instance_queries import get_placements_for_sheet
        from app.database.component_queries import get_component

        for seg in get_wire_segments_for_sheet(sheet_id):
            if seg.points:
                scene.addItem(WireItem(seg))

        for label in get_net_labels_for_sheet(sheet_id):
            item = NetLabelItem(label)
            item.label_edited.connect(self._on_label_renamed)
            item.move_finished.connect(self._on_label_moved)
            scene.addItem(item)

        for port in get_sheet_ports_for_sheet(sheet_id):
            port_item = SheetPortItem(port)
            port_item.move_finished.connect(self._on_port_moved)
            port_item.edit_requested.connect(self._edit_port)
            scene.addItem(port_item)
        self._refresh_port_references(scene)

        for pl in get_placements_for_sheet(sheet_id):
            pins = self._pins_for(pl.component_id, pl.instance_id)
            comp = get_component(pl.component_id) if pl.component_id else None
            default_gender = comp.attributes.get("gender") if comp else None
            item = PlacementItem(pl, pins=pins, default_gender=default_gender)
            item.move_finished.connect(self._on_placement_moved)
            item.selected_changed.connect(self._on_placement_selected)
            item.resize_finished.connect(self._on_placement_resized)
            item.pin_layout_changed.connect(self._on_pin_layout_changed)
            scene.addItem(item)

        from app.canvas.wire_links import refresh_label_displays
        refresh_label_displays(scene)

        from app.canvas import cable_display
        from app.canvas.items.cable_marker_item import CableMarkerItem
        from app.database import cable_queries as cabq
        for m in cabq.get_markers(sheet_id):
            marker = CableMarkerItem(m.id, m.cable_id, m.x, m.y, "", False)
            marker.move_finished.connect(lambda mid, x, y: cabq.move_marker(mid, x, y))
            marker.remove_cable_requested.connect(self._remove_cable)
            marker.delete_requested.connect(self._delete_cable_marker)
            scene.addItem(marker)
        cable_display.refresh(scene)
        from app.canvas import parts_layout, wire_colours
        wire_colours.apply(scene)                 # View → Wire Colours (§170)
        parts_layout.apply_inner_names(scene)     # built-in connector pin names inside the device (§172)

    @staticmethod
    def _pins_for(component_id: int, instance_id: int) -> list:
        """Library pins, or a splice's own ports (one per wire drawn onto it)."""
        from app.database.component_queries import get_component, get_pins
        from app.database.splice_queries import get_ports
        comp = get_component(component_id) if component_id else None
        if comp is not None and comp.component_type == "splice":
            return get_ports(instance_id)
        return get_pins(component_id) if component_id else []

    # ── Cables (Phase 8a, design log §107) ─────────────────────────────────────

    @named("Assign to Cable")
    def _assign_to_cable(self, segment_ids: list, x: float, y: float) -> None:
        """Selected wires → Assign to Cable…: they become conductors; a marker is put where clicked."""
        import json
        from app.database import cable_queries as cabq
        from app.database import wire_type_queries as wtq
        from app.database.connection import db
        from app.database.wires import ensure_wire_numbers, physical_wire_of, wire_label
        from app.windows.dialogs.cable_dialog import CableAssignDialog, WireChoice
        from app.windows.dialogs.wire_properties_dialog import describe_end
        if not self._current_sheet_id:
            return
        numbers = ensure_wire_numbers()
        choices, seen = [], set()
        for seg in segment_ids:
            conn = wtq.ensure_segment_connection(seg)
            group = {c.id for c in physical_wire_of(conn.id)} | {conn.id}
            if group & seen:
                continue
            seen |= group
            net = db.fetchone("SELECT name FROM nets WHERE id = ?", (conn.net_id,))
            attrs: dict = {}
            if conn.wire_type_id:
                row = db.fetchone("SELECT attributes_json FROM components WHERE id = ?", (conn.wire_type_id,))
                attrs = json.loads(row["attributes_json"] or "{}") if row else {}
            choices.append(WireChoice(
                conn.id, wire_label(numbers.get(conn.id)) or "wire", net["name"] if net else "",
                f"{describe_end(conn.from_instance_id, conn.from_pin_id)} → "
                f"{describe_end(conn.to_instance_id, conn.to_pin_id)}",
                str(attrs.get("color") or ""), float(attrs.get("cross_section_mm2") or 0)))
        dlg = CableAssignDialog(choices, self)
        if dlg.exec() != CableAssignDialog.DialogCode.Accepted or dlg.cable_id is None:
            return
        if not any(m.cable_id == dlg.cable_id for m in cabq.get_markers(self._current_sheet_id)):
            cabq.create_marker(dlg.cable_id, self._current_sheet_id, x, y)
        cable = cabq.get_cable(dlg.cable_id)
        self._open_sheet(self._current_sheet_id)       # wire types (cores), marker, orange
        if cable is not None:
            self.statusBar().showMessage(
                f"{', '.join(c.label for c in choices)} → {cable.label} ({cable.type_name}): conductors "
                + ", ".join(cabq.conductor_label(cable, no) for _cid, no in dlg.mapping()) + ".", 10000)

    @named("Remove from Cable")
    def _remove_from_cable(self, segment_ids: list) -> None:
        from app.database import cable_queries as cabq
        from app.database.connection import db
        ids = [r["connection_id"] for seg in segment_ids
               if (r := db.fetchone("SELECT connection_id FROM wire_segments WHERE id = ?", (seg,)))
               and r["connection_id"]]
        cabq.remove_wires(ids)
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)
        self.statusBar().showMessage(f"{len(ids)} wire{'s' if len(ids) != 1 else ''} taken out of the cable "
                                     "(they keep their wire type).", 6000)

    @named("Remove Cable")
    def _remove_cable(self, cable_id: int) -> None:
        """A marker's right-click → Remove Cable: its wires leave it (they stay on the sheet)."""
        from app.database import cable_queries as cabq
        cable = cabq.get_cable(cable_id)
        if cable is None:
            return
        cabq.remove_wires([cid for ids in cable.assigned.values() for cid in ids])
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)
        self.statusBar().showMessage(f"Cable {cable.label} removed — its wires stay.", 6000)

    @named("Delete Cable Marker")
    def _delete_cable_marker(self, marker_id: int) -> None:
        from app.canvas.items.cable_marker_item import CableMarkerItem
        from app.database import cable_queries as cabq
        cabq.delete_marker(marker_id)
        if self._scene is not None:
            for it in self._scene.items():
                if isinstance(it, CableMarkerItem) and it.marker_id == marker_id:
                    self._scene.removeItem(it)

    @named("Rename Sheet")
    def _rename_sheet(self, sheet_id: int, name: str) -> None:
        project.rename_sheet(sheet_id, name)
        view = self._views.get(sheet_id)
        if view is not None and view.pane is not None:
            view.pane.rename(view, name)
        self._on_sheet_numbers_changed()

    @named("Sheet Numbers")
    def _on_sheet_numbers_changed(self) -> None:
        """Sheet numbers or names changed (§120): the open sheets' frames show them."""
        from app.database.sheet_numbers import sheet_label
        for sheet_id, view in self._views.items():
            if view.scene is not None:
                view.scene.set_sheet_label(sheet_label(sheet_id))
                self._refresh_port_references(view.scene)   # "3.F8" carries the sheet number
        self._refresh_title_blocks()

    @named("Delete Sheet")
    def _delete_sheet(self, sheet_id: int) -> None:
        project.delete_sheet(sheet_id)
        if self._device_tree_panel:
            self._device_tree_panel.reload()   # instances may now be orphaned
        view = self._views.get(sheet_id)
        if view is not None:
            self._close_view(view)      # the next open tab becomes active, if any

    # ─────────────────────────────────────────────────────────────────────────
    # WIRE / LABEL / PORT
    # ─────────────────────────────────────────────────────────────────────────

    @named("Draw Wire")
    def _on_wire_drawn(self, points: list) -> None:
        if not self._current_sheet_id or not self._scene:
            return
        from app.canvas.items.wire_item import WireItem
        from app.canvas.wire_links import part_connector_refusal, pin_points
        from app.database.net_queries import extend_or_create_wire_segment

        refusal = part_connector_refusal(self._scene, points)
        if refusal:                    # however it was drawn: never into a device's own connector
            self.statusBar().showMessage(refusal, 8000)
            return
        from app.canvas.wire_links import lead_fit_plan
        _why, device, connector = lead_fit_plan(self._scene, points)
        fitted_note = self._fit_to_device(device, connector) if device and connector else ""

        # A wire ended (or started) on the middle of another wire, with T-junction
        # snapping on, makes a junction there: only junctions join such wires.
        from app.canvas.wire_links import junction_on_wire_middle
        tees = ([pt for pt in (points[0], points[-1]) if junction_on_wire_middle(self._scene, pt)]
                if self._scene.snap_wire_middles else [])
        # A wire drawn from a flying lead's loose end (§141) does not extend the lead
        # (it is pre-wired): the two are joined there by a junction.
        locked_ends = [pt for pt in (points[0], points[-1])
                       if any(it.segment.locked and it.segment.points and any(
                           abs(e.x - pt.x) < 0.01 and abs(e.y - pt.y) < 0.01
                           for e in (it.segment.points[0], it.segment.points[-1]))
                           for it in self._scene.items() if isinstance(it, WireItem))]
        tees += [pt for pt in locked_ends if pt not in tees]

        # With wire-end snapping off, wires join only where they really touch.
        seg, removed_ids = extend_or_create_wire_segment(
            self._current_sheet_id, points, pin_points=pin_points(self._scene),
            snap_radius=2.0 if self._scene.snap_wire_ends else 0.01,
        )

        wire_items = {
            item.segment_id: item
            for item in self._scene.items()
            if isinstance(item, WireItem)
        }
        for rid in removed_ids:
            stale = wire_items.get(rid)
            if stale is not None:
                self._scene.removeItem(stale)

        existing_item = wire_items.get(seg.id)
        if existing_item is not None:
            existing_item.update_points(seg)
        else:
            self._scene.addItem(WireItem(seg))
        if tees:
            from app.database.net_queries import create_junction
            for pt in tees:
                create_junction(self._current_sheet_id, pt.x, pt.y)
        self._sync_wires()
        if fitted_note:
            self.statusBar().showMessage(fitted_note, 8000)

    @named("Place Net Label")
    def _on_label_placed(self, x: float, y: float) -> None:
        """L: a label drops onto the wire and shows its net; it asks for nothing (§126)."""
        if not self._current_sheet_id or not self._scene:
            return
        from app.database.net_queries import create_net_label
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.wire_links import snap_to_wire
        from app.models.net import NetLabelData
        on_wire = snap_to_wire(self._scene, x, y) is not None
        x, y = self._label_anchor(x, y)
        label = NetLabelData(sheet_id=self._current_sheet_id, net_name="", x=x, y=y)
        create_net_label(label)
        item = NetLabelItem(label)
        item.label_edited.connect(self._on_label_renamed)
        item.move_finished.connect(self._on_label_moved)
        self._scene.addItem(item)
        self._sync_wires()
        if not on_wire:
            self.statusBar().showMessage(
                "The label is on no wire: move it onto a wire to show that wire's net.", 6000)

    @named("Place Sheet Port")
    def _on_port_placed(self, x: float, y: float) -> None:
        if not self._current_sheet_id or not self._scene:
            return
        from app.database.net_queries import create_sheet_port
        from app.canvas.items.port_item import SheetPortItem
        from app.models.net import SheetPortData
        from app.windows.dialogs.net_label_dialog import SheetPortDialog
        dlg = SheetPortDialog(parent=self, sheet_id=self._current_sheet_id)
        if dlg.exec() != SheetPortDialog.DialogCode.Accepted:
            self._set_scene_mode(SceneMode.SELECT)
            return
        x, y = self._port_anchor(x, y)   # onto a loose wire end / a wire: names its net
        port = SheetPortData(sheet_id=self._current_sheet_id,
                             port_name=dlg.port_name, net_name=dlg.net_name,
                             direction=dlg.direction, x=x, y=y, shows=dlg.shows)
        create_sheet_port(port)
        port_item = SheetPortItem(port)
        port_item.move_finished.connect(self._on_port_moved)
        port_item.edit_requested.connect(self._edit_port)
        self._scene.addItem(port_item)
        self._set_scene_mode(SceneMode.SELECT)
        self._sync_wires()
        if dlg.net_typed and self._align_ports(port):   # its own net name: the matching ports follow
            self._open_sheet(self._current_sheet_id)

    @named("Rename Net")
    def _on_label_renamed(self, label_id: int, new_name: str) -> None:
        """
        A name typed into a net label renames the net of the wire it sits on,
        on every sheet, with its sheet ports (rename_net). A name another net
        already has asks "connect?" first (§126). The label only shows its net,
        so it follows.
        """
        from app.database.connection import db
        from app.database.net_queries import get_net_labels_for_sheet
        from app.windows.net_naming import rename_net_asking
        if not self._current_sheet_id or not new_name.strip():
            return
        label = next((lbl for lbl in get_net_labels_for_sheet(self._current_sheet_id)
                      if lbl.id == label_id), None)
        if label is None:
            return
        net_id = self._net_named_by(label.x, label.y)
        if net_id is None:
            self.statusBar().showMessage(
                "This label is on no wire: move it onto a wire to name that wire's net.", 8000)
            return
        row = db.fetchone("SELECT name FROM nets WHERE id = ?", (net_id,))
        old = row["name"] if row else "?"
        if rename_net_asking(self, net_id, new_name, "Rename Net"):
            self._open_sheet(self._current_sheet_id)
            self.statusBar().showMessage(f"Net {old} renamed to {new_name.strip()} on every sheet.", 8000)

    def _net_named_by(self, x: float, y: float) -> int | None:
        """
        The net of the wire under a label or port at (x, y). Sitting on the wire,
        it names (or only shows) that net — also when the names on the net
        disagree; rename_net then makes them one again.
        """
        from app.canvas.wire_links import wire_under_label
        from app.database.connection import db
        if self._scene is None:
            return None
        wire = wire_under_label(self._scene, x, y)
        if wire is None or not wire.segment.connection_id:
            return None
        row = db.fetchone("SELECT n.id, n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
                          "WHERE wc.id = ?", (wire.segment.connection_id,))
        return row["id"] if row else None

    def _label_anchor(self, x: float, y: float) -> tuple[float, float]:
        """A label dropped near a wire lands on it (naming its net); else on the grid."""
        from app.canvas.wire_links import snap_to_wire
        scene = self._scene
        if scene is None:
            return x, y
        on_wire = snap_to_wire(scene, x, y)
        if on_wire is not None:
            return on_wire.x, on_wire.y
        g = scene.snap_grid_mm
        return round(x / g) * g, round(y / g) * g

    def _port_anchor(self, x: float, y: float) -> tuple[float, float]:
        """
        A sheet port goes on a loose wire end within reach, else like a net
        label — on the middle of a wire at the nearest grid point along it,
        where there is one (ports on the connectors' grid).
        """
        if self._scene is None:
            return x, y
        end = self._scene.find_wire_end(x, y)
        if end is not None:
            return end.x, end.y
        ax, ay = self._label_anchor(x, y)
        from app.canvas.wire_links import snap_to_wire, wire_under_label
        wire, g = wire_under_label(self._scene, ax, ay), self._scene.snap_grid_mm
        if wire is not None and g > 0:
            gx, gy = round(ax / g) * g, round(ay / g) * g
            if (snap_to_wire(self._scene, gx, gy, radius=1e-6) is not None
                    and wire_under_label(self._scene, gx, gy) is wire):
                return gx, gy
        return ax, ay

    @named("Move Net Label")
    def _on_label_moved(self, label_id: int, x: float, y: float) -> None:
        from app.canvas.items.net_label_item import NetLabelItem
        from app.database.net_queries import update_net_label
        if not self._scene:
            return
        item = next((it for it in self._scene.items()
                     if isinstance(it, NetLabelItem) and it.label_data.id == label_id), None)
        if item is None:
            return
        ax, ay = self._label_anchor(x, y)
        item.setPos(QPointF(ax, ay))     # updates label_data via itemChange
        update_net_label(item.label_data)
        self._sync_wires()

    def _port_item(self, port_id: int):
        from app.canvas.items.port_item import SheetPortItem
        if self._scene is None:
            return None
        return next((it for it in self._scene.items()
                     if isinstance(it, SheetPortItem) and it.port_data.id == port_id), None)

    def _goto_port(self, sheet_id: int, port_id: int) -> None:
        """Open the sheet of a matching port, select it and centre on it."""
        if sheet_id != self._current_sheet_id:
            self._open_sheet(sheet_id)
        item = self._port_item(port_id)
        if item is None or self._scene is None or self._canvas is None:
            return
        self._scene.clearSelection()
        item.setSelected(True)
        self._canvas.centerOn(item.sceneBoundingRect().center())
        self.statusBar().showMessage(f"Sheet port {item.port_data.port_name}.", 5000)

    @named("Edit Port")
    def _edit_port(self, port_id: int, disconnect: bool = False) -> None:
        """
        Double-click / right-click → Edit Port…: name, net name, direction.

        Ports with the same name on other sheets are one connection, so a new
        port name renames them too and they stay connected; a new net name
        renames the net on every sheet, through them (rename_net). Right-click
        → Rename and Disconnect… (disconnect) changes only this port: it no
        longer matches the others, and its net is renamed on this sheet only.
        """
        from app.canvas.wire_links import port_net_name
        from app.database.net_queries import matching_ports, rename_net, update_sheet_port
        from app.windows.dialogs.net_label_dialog import SheetPortDialog
        item = self._port_item(port_id)
        if item is None:
            return
        data = item.port_data
        partners = [p for p, _sheet in matching_ports(data)]
        dlg = SheetPortDialog(parent=self, sheet_id=data.sheet_id, port_id=data.id)
        dlg.set_values(data.port_name, data.net_name, data.direction, data.shows)
        if disconnect:
            dlg.setWindowTitle(f"{APP_NAME} — Rename and Disconnect Port")
        if dlg.exec() != SheetPortDialog.DialogCode.Accepted:
            return
        old_name, new_name = data.port_name, dlg.port_name
        # The net field left empty: the connection's net, else the port keeps its own —
        # a port name never stands in for a net (§118).
        old_net = port_net_name(data)
        new_net = dlg.net_name.strip() or (dlg.partner_net() if not disconnect else "") or old_net
        data.shows = dlg.shows
        if disconnect:
            data.port_name, data.net_name, data.direction = new_name, new_net, dlg.direction
            update_sheet_port(data)
            item.refresh()
            self._sync_wires()          # the port may now name a different net (this sheet)
            if new_name != old_name:
                self.statusBar().showMessage(
                    f"Port {new_name} renamed alone: disconnected from {old_name} on "
                    f"{len(partners)} other sheet{'s' if len(partners) != 1 else ''}.", 8000)
            return

        # Renaming keeps the connection: the new name must not be another connection's.
        # (A port without matching ports takes any name: that is how ports are connected.)
        if new_name != old_name and partners:
            from app.database.net_queries import get_sheet_ports_for_sheet as ports_on
            ours = {data.id, *[p.id for p in partners]}
            taken = [sheet["name"] for sheet in project.get_sheets()
                     if any(p.port_name == new_name and p.id not in ours for p in ports_on(sheet["id"]))]
            if taken:
                QMessageBox.warning(
                    self, "Sheet Port",
                    f"A port named '{new_name}' already exists on sheet '{taken[0]}'. Renaming "
                    f"this port and its matching ports to it would join the two connections.\n\n"
                    "To connect this port to that one instead, use right-click → Rename and Disconnect….")
                return
        # A new net name for the net the port carries: renamed on every sheet.
        renamed_net = False
        net_id = self._net_named_by(data.x, data.y) if new_net and new_net != old_net else None
        if net_id is not None:
            try:
                rename_net(net_id, new_net, join=True)   # a port joins a net of that name (§126)
            except ValueError as exc:
                QMessageBox.warning(self, "Sheet Port", str(exc))
                return
            renamed_net = True
        from app.database.net_queries import get_sheet_ports_for_sheet
        for partner in partners:        # as stored now (rename_net may have changed them)
            fresh = next((p for p in get_sheet_ports_for_sheet(partner.sheet_id) if p.id == partner.id), None)
            if fresh is not None and fresh.port_name != new_name:
                fresh.port_name = new_name
                update_sheet_port(fresh)
        data.port_name, data.net_name, data.direction = new_name, new_net, dlg.direction
        update_sheet_port(data)
        aligned = self._align_ports(data)              # the matching ports name the same net
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)   # other open sheets follow (redraw)
        parts = []
        if new_name != old_name and partners:
            parts.append(f"Port {old_name} renamed to {new_name} on "
                         f"{len(partners) + 1} sheets — still connected")
        elif new_name != old_name:
            parts.append(f"Port {old_name} renamed to {new_name}")
        if renamed_net:
            parts.append(f"net {old_net} renamed to {new_net} on every sheet")
        if aligned:
            parts.append(("the matching ports now name" if aligned != 1 else "the matching port now names")
                         + f" net {new_net}")
        if parts:
            self.statusBar().showMessage("; ".join(parts) + ".", 8000)

    @named("Align Ports")
    def _align_ports(self, port) -> int:
        """
        Matching ports (the same port name on other sheets) must name the same
        net (design log §115): those naming another one take this port's — their
        wire's net is renamed there (rename_net), or only the port's net name if
        it is on no wire. Returns how many ports changed.
        """
        from app.canvas.wire_links import port_net_name
        from app.database import net_queries as nq
        from app.database.connection import db
        net = port_net_name(port)
        changed, problems = 0, []
        if not net:
            return 0
        for other, sheet_name in nq.matching_ports(port):
            if port_net_name(other) == net:
                continue
            seg = next((sg for sg in nq.get_wire_segments_for_sheet(other.sheet_id)
                        if sg.connection_id and nq._on_polyline(sg.points, other.x, other.y)), None)
            row = (db.fetchone("SELECT net_id FROM wire_connections WHERE id = ?", (seg.connection_id,))
                   if seg is not None else None)
            try:
                if row is not None:
                    nq.rename_net(row["net_id"], net, join=True)
                else:
                    other.net_name = net
                    nq.update_sheet_port(other)
            except ValueError as exc:
                problems.append(f"{sheet_name}: {exc}")
                continue
            changed += 1
        if problems:
            QMessageBox.warning(self, "Sheet Port", "The matching port could not take net "
                                f"{net}:\n\n" + "\n".join(problems))
        return changed

    @named("Move Sheet Port")
    def _on_port_moved(self, port_id: int, x: float, y: float) -> None:
        from app.canvas.items.port_item import SheetPortItem
        from app.database.net_queries import update_sheet_port
        if not self._scene:
            return
        for it in self._scene.items():
            if isinstance(it, SheetPortItem) and it.port_data.id == port_id:
                ax, ay = self._port_anchor(x, y)
                it.setPos(QPointF(ax, ay))       # onto a wire end / wire within reach, else the grid
                update_sheet_port(it.port_data)
                self._sync_wires()               # the port names the net it sits on
                return

    # ─────────────────────────────────────────────────────────────────────────
    # COMPONENT PLACEMENT (Phase 4)
    # ─────────────────────────────────────────────────────────────────────────

    def start_place_component(self, component_id: int) -> None:
        """
        Called by Database Editor's component browser Place button.
        Activates placement mode on the current scene.
        """
        if not self._scene:
            QMessageBox.information(
                self, "Place Component",
                "Open or create a sheet first, then place a component."
            )
            return
        from app.database.component_queries import get_component
        comp = get_component(component_id)
        if not comp:
            return
        if comp.component_type == "accessory":
            if self._harness_editor is None:
                QMessageBox.information(
                    self, "Place Accessory",
                    "Accessories (conduit, tape, clamps, splitters…) go on harness sheets.\n\n"
                    "Open the harness sheet, then place it (Draw → Place Accessory, A).")
                return
            self._harness_editor.start_place_accessory(component_id)
            return
        if self._harness_editor is not None:
            QMessageBox.information(
                self, "Place Component",
                "Harness sheets show connectors already placed on the logical sheets.\n\n"
                "Place the component on a logical sheet, then use "
                "Draw → Place Connector / Device Reference (I) here.")
            return
        if comp.component_type == "wire":
            # A wire type is not a part on the sheet: it is applied to drawn wires.
            self._start_wire_type_tool(component_id)
            return
        # Get symbol dimensions if available
        from app.database.component_queries import get_symbols
        syms = get_symbols(component_id)
        w = syms[0].width_mm  if syms and syms[0].width_mm  else 12.0
        h = syms[0].height_mm if syms and syms[0].height_mm else  8.0
        self._scene.start_place(component_id, sym_width=w, sym_height=h)

    def _start_place_instance(self, instance_id: int) -> None:
        """Device Tree → "Place on current sheet": drop another placement of
        an existing instance (how an orphaned instance gets back onto a sheet)."""
        from app.database.instance_queries import get_instance
        inst = get_instance(instance_id)
        if not inst:
            return
        if self._harness_editor is not None:
            if inst.component_type == "splice":
                self._harness_editor.start_place_splice(instance_id)
            else:
                self._harness_editor.start_place_connector(instance_id)
            return
        self.start_place_component(inst.component_id)
        if self._scene and self._scene.mode == SceneMode.PLACE:
            self._placing_instance_id = instance_id

    def _on_tool_requested(self, tool: str) -> None:
        if tool == "wire_type":
            self._start_wire_type_tool()
        elif tool == "place":
            self._start_place_from_menu()

    def _start_wire_type_tool(self, wire_type_id: int | None = None) -> None:
        """
        Draw > Wire Type (T): choose a wire type, then click wires to apply it.
        A wire without a label gets one where it was clicked, showing its net
        name and the new wire type.
        """
        if not self._scene:
            QMessageBox.information(self, "Wire Type", "Open or create a sheet first.")
            return
        from app.database.component_queries import get_all_components, get_component
        if wire_type_id is None:
            from PySide6.QtWidgets import QInputDialog
            from app.models.cable import SUB_CABLE_CONDUCTOR
            wires = [w for w in get_all_components("wire") if w.sub_type != SUB_CABLE_CONDUCTOR]
            if not wires:
                QMessageBox.information(self, "Wire Type",
                                        "The library has no wire types yet (component type 'wire').")
                return
            names = [w.name for w in wires]
            last = getattr(self, "_last_wire_type_name", None)
            name, ok = QInputDialog.getItem(self, "Wire Type", "Apply which wire type?",
                                            names, names.index(last) if last in names else 0, False)
            if not ok:
                return
            wire_type_id = wires[names.index(name)].id
        comp = get_component(wire_type_id)
        if comp is None:
            return
        self._last_wire_type_name = comp.name
        self._scene.start_wire_type(comp.id, comp.name)

    @named("Set Wire Type")
    def _on_wire_type_clicked(self, segment_id: int, x: float, y: float) -> None:
        if not self._scene:
            return
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.wire_links import wire_under_label
        from app.database import wire_type_queries as wtq
        from app.database.net_queries import create_net_label
        from app.models.net import NetLabelData

        type_id, type_name = self._scene.wire_type_id, self._scene.wire_type_name
        conn = wtq.ensure_segment_connection(segment_id)
        from app.database import cable_queries as cabq
        in_cable = cabq.cable_of(conn.id)
        if in_cable is not None:
            cable, no = in_cable
            self.statusBar().showMessage(
                f"Not changed: this wire is conductor {cabq.conductor_label(cable, no)} of cable {cable.label} — "
                "its type is the cable's core. Right-click → Remove from Cable first.", 10000)
            return
        violations, blocked = wtq.check_wire_type_change(conn, type_id)
        if blocked:
            self.statusBar().showMessage(
                f"Strict enforcement — {type_name} not applied: " + "; ".join(violations), 10000)
            return
        wtq.set_wire_type(conn.id, type_id)
        through_ports = self._propagate_type_through_ports(conn.id, show=False)

        has_label = any(
            isinstance(it, NetLabelItem)
            and (w := wire_under_label(self._scene, it.label_data.x, it.label_data.y)) is not None
            and w.segment_id == segment_id
            for it in self._scene.items()
        )
        if not has_label:
            # Shows the wire's current net name and type, like every label (§126).
            label = NetLabelData(sheet_id=self._current_sheet_id or 0, net_name="", x=x, y=y)
            create_net_label(label)
            item = NetLabelItem(label)
            item.label_edited.connect(self._on_label_renamed)
            item.move_finished.connect(self._on_label_moved)
            self._scene.addItem(item)
        self._sync_wires()
        msg = f"{type_name} applied."
        if violations:
            msg += "  Warnings: " + "; ".join(violations)
        if through_ports:
            msg += "  " + through_ports
        self.statusBar().showMessage(msg, 10000)

    def _start_place_from_menu(self) -> None:
        """Draw > Place Component — opens DB editor if no project."""
        if not project.is_open:
            return
        self._open_database_editor()

    @named("Place Item")
    def _on_component_placed(self, component_id: int, x: float, y: float) -> None:
        """Scene signals a click in PLACE mode. Show instance dialog, commit."""
        if not self._current_sheet_id or not self._scene:
            return
        from app.database.component_queries import get_component
        from app.database.instance_queries import create_instance
        from app.windows.dialogs.instance_dialog import InstanceDialog

        from app.database.instance_queries import get_instance, get_placements_for_instance

        comp = get_component(component_id)
        if not comp:
            return
        from app.canvas import parts_placing as parts
        problem = parts.placing_problem(component_id)
        if problem:
            self._placing_instance_id = None
            self.statusBar().showMessage(problem, 10000)
            return

        existing_id, self._placing_instance_id = self._placing_instance_id, None
        inst = get_instance(existing_id) if existing_id else None
        if inst is None:
            dlg = InstanceDialog(
                component_id   = component_id,
                component_name = comp.name,
                component_type = comp.component_type,
                parent         = self,
            )
            if dlg.exec() != InstanceDialog.DialogCode.Accepted:
                return
            inst = dlg.build_instance()
            if comp.component_type == "device_assembly":
                # A device assembly is placed as its device, with the connectors fitted (§141).
                from app.models.device_parts import device_assembly
                inst.assembly_component_id = component_id
                inst.component_id = device_assembly(comp.attributes).device_id or component_id
            create_instance(inst)
            if comp.component_type == "test_contact":       # the set's contacts TP1.1 … (§169)
                from app.database.contacts import make_contacts
                make_contacts(inst, dlg.contact_count() or 1)
            is_main = True
        else:
            # Re-placement: becomes the main placement only if it has none left
            is_main = not any(p.is_main for p in get_placements_for_instance(inst.id))
        self._put_on_sheet(comp, inst, x, y, is_main, bool(existing_id))

    def _put_on_sheet(self, comp, inst, x: float, y: float, is_main: bool = True,
                      re_placed: bool = False) -> None:
        """
        The item's instance at (x, y) on the open sheet, with the parts it
        brings — the place tool after its dialog, and the AI's place_item
        (§153), which makes the item without a dialog.
        """
        from app.canvas import parts_placing as parts
        from app.canvas.items.placement_item import PlacementItem
        from app.database.component_queries import get_component
        from app.database.instance_queries import create_placement
        from app.models.instance import PlacementData
        if not self._current_sheet_id or self._scene is None:
            return
        component_id = comp.id
        if comp.component_type in ("cable_assembly", "test_contact"):
            # No symbol of its own: a cable assembly's two ends and its conductors (§141),
            # a test contact set's contacts (§169).
            self._place_parts(inst.id, x, y)
            return
        if inst.component_id != component_id:
            comp = get_component(inst.component_id) or comp
            component_id = comp.id

        pl = PlacementData(
            instance_id    = inst.id,
            sheet_id       = self._current_sheet_id,
            x_mm           = x, y_mm = y,
            is_main        = is_main,
            component_name = comp.name,
            component_type = comp.component_type,
            sub_type       = comp.sub_type,
            designation    = inst.designation,
            symbol_width_mm  = comp.attributes.get("symbol_width_mm",  12.0),
            symbol_height_mm = comp.attributes.get("symbol_height_mm",  8.0),
        )
        from app.database import item_values
        values = item_values.of_item(inst.id)        # its value under the designation (§175)
        if values is not None:
            pl.value, pl.rating = values.shown, values.rating
        create_placement(pl)

        pins = self._pins_for(component_id, inst.id)
        item = PlacementItem(pl, pins=pins, default_gender=comp.attributes.get("gender"))
        item.move_finished.connect(self._on_placement_moved)
        item.selected_changed.connect(self._on_placement_selected)
        item.resize_finished.connect(self._on_placement_resized)
        item.pin_layout_changed.connect(self._on_pin_layout_changed)
        self._scene.addItem(item)

        if parts.has_parts(component_id) or inst.assembly_component_id:
            self._place_parts(inst.id, x, y)
            return

        # Add to device tree (a re-placed instance is already there; reload
        # so its orphaned colour clears)
        if self._device_tree_panel:
            if re_placed:
                self._device_tree_panel.reload()
            else:
                self._device_tree_panel.add_instance_to_tree(inst)

    def _place_parts(self, instance_id: int, x: float, y: float) -> None:
        """The parts an item brings (§141): made and placed, then the sheet is shown again."""
        from app.canvas import parts_placing as parts
        if not self._current_sheet_id:
            return
        try:
            notes = parts.place_parts(instance_id, self._current_sheet_id, x, y)
        except parts.PartsError as exc:
            notes = [str(exc)]
        self._open_sheet(self._current_sheet_id)
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        if notes:
            self.statusBar().showMessage("  ".join(notes), 10000)

    @named("Move")
    def _on_placement_moved(self, placement_id: int, x: float, y: float) -> None:
        from app.canvas.items.placement_item import PlacementItem
        from app.database.instance_queries import update_placement_position
        update_placement_position(placement_id, x, y)
        if not self._scene:
            return
        moved = next((it for it in self._scene.items()
                      if isinstance(it, PlacementItem) and it.placement_id == placement_id), None)
        if moved is not None and moved.border_spot is not None:
            # A built-in connector slid along its device's border (§142): its spot is the device's.
            from app.database.instance_queries import update_placement_pin_layout, update_placement_transform
            dev = moved.device_item()
            if dev is not None:
                layout = dict(dev.placement_data.pin_layout or {})
                layout["parts"] = {**(layout.get("parts") or {}),
                                   moved.placement_data.part_slot: list(moved.border_spot)}
                dev.placement_data.pin_layout = layout
                update_placement_pin_layout(dev.placement_id, layout)
            pl = moved.placement_data
            update_placement_transform(placement_id, pl.rotation, pl.mirror_x, pl.mirror_y)
            moved.border_spot = None
        if moved is not None and moved.mated_with is not None and not self._new_mating_ok(moved):
            # Don't Mate (an item dragged without being selected first): back where it was.
            if moved.press_pos is not None:
                moved.setPos(moved.press_pos)
                update_placement_position(placement_id, moved.placement_data.x_mm, moved.placement_data.y_mm)
            moved.set_mated_with(None)
        # Dragging a multi-selection moves every selected placement, but only
        # the one under the mouse reports it.
        for item in self._scene.selectedItems():
            if isinstance(item, PlacementItem) and item.placement_id != placement_id:
                pl = item.placement_data
                update_placement_position(item.placement_id, pl.x_mm, pl.y_mm)
        self._follow_pins()
        note, self._mating_note = self._mating_note, ""
        if note:
            self.statusBar().showMessage(note, 6000)
        elif moved is not None and moved.mated_with is None and moved.refused_by is not None:
            self.statusBar().showMessage(self._refused_mating_text(moved, moved.refused_by), 8000)

    @staticmethod
    def _refused_mating_text(moved, other) -> str:
        """Dragged face to face onto a connector the library does not list for it (§137)."""
        from app.database import matings as mq
        me, it = moved.placement_data, other.placement_data
        why = (f"{me.component_name} has no Mates with list" if not mq.mates_of(me.component_id or 0)
               else f"{me.component_name} does not list {it.component_name} under Mates with")
        return (f"{me.designation} does not snap onto {it.designation}: {why} — "
                f"Database Editor → the connector's Mating tab.")

    def _new_mating_ok(self, moved) -> bool:
        """
        A connector just snapped onto a counterpart (§137), before the move is
        stored. When nets on the two sides have different names given by the
        user, ask first: Connect joins each into the counterpart's name; Don't
        Mate returns False, and the drag is undone. True otherwise.
        """
        from PySide6.QtWidgets import QMessageBox

        from app.database import matings as mq
        from app.database import net_queries as nq
        other = moved.mated_with
        sheet = self._current_sheet_id
        if other is None or not sheet:
            return True
        if tuple(sorted((moved.placement_id, other.placement_id))) in mq.sheet_pairs(sheet):
            return True                                   # mated before this drag
        conflicts = mq.name_conflicts(sheet, other.instance_id, moved.instance_id)
        if not conflicts:
            return True
        me, it = moved.placement_data.designation, other.placement_data.designation
        lines = "\n".join(f"  pin {num}:  {mine}  →  {theirs}" for num, _a, theirs, _b, mine in conflicts[:12])
        if len(conflicts) > 12:
            lines += f"\n  … and {len(conflicts) - 12} more"
        box = QMessageBox(QMessageBox.Icon.Question, "Mate Connectors",
                          f"Mating {me} with {it} connects nets with different names:\n\n{lines}\n\n"
                          f"Connect them? Each takes the name on {it}.", parent=self)
        connect = box.addButton("Connect", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Don't Mate", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(connect)
        box.exec()
        if box.clickedButton() is connect:
            for _num, _net_a, name_a, net_b, _name_b in conflicts:
                try:
                    nq.rename_net(net_b, name_a, join=True)
                except ValueError:
                    pass                    # joined already, through an earlier pin
            return True
        self._mating_note = f"{me} not mated with {it}: the nets stay apart."
        return False

    @named("Unmate")
    def _unmate(self, placement_id: int) -> None:
        """Right-click → Unmate (§137): push the connector 10 mm straight back from its counterpart."""
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.matings import UNMATE_DISTANCE_MM
        from app.database.instance_queries import update_placement_position
        if self._scene is None:
            return
        item = next((it for it in self._scene.items()
                     if isinstance(it, PlacementItem) and it.placement_id == placement_id), None)
        if item is None or item.mated_with is None:
            return
        faces = item.mating_faces()
        if not faces:
            return
        _tip, d, _gender = next(iter(faces.values()))
        item.press_pos = QPointF(item.pos())           # it is the one that moved ("X11 unmated from X10")
        item.setPos(item.pos() - d * UNMATE_DISTANCE_MM)
        update_placement_position(item.placement_id, item.placement_data.x_mm, item.placement_data.y_mm)
        self._follow_pins()

    def _placement_item(self, placement_id: int):
        from app.canvas.items.placement_item import PlacementItem
        if self._scene is None:
            return None
        return next((it for it in self._scene.items()
                     if isinstance(it, PlacementItem) and it.placement_id == placement_id), None)

    def _relayout_builtins(self, device_item) -> None:
        """A device's built-in connectors back on its border (§142), stored."""
        from app.canvas import parts_layout
        from app.canvas.items.placement_item import PlacementItem
        from app.database.instance_queries import update_placement_position, update_placement_transform
        if self._scene is None or device_item is None:
            return
        children = [it for it in self._scene.items() if isinstance(it, PlacementItem)
                    and it.placement_data.parent_instance_id == device_item.instance_id
                    and it.placement_data.part_role == "builtin"]
        if not children:
            return
        parts_layout.place_on_border(device_item, children)
        for c in children:
            pl = c.placement_data
            update_placement_transform(c.placement_id, pl.rotation, pl.mirror_x, pl.mirror_y)
            update_placement_position(c.placement_id, pl.x_mm, pl.y_mm)

    def _seat_builtins_on_sheet(self) -> None:
        """Every device's built-in connectors on its border (§142) — also ones drawn before that rule."""
        from app.canvas.items.placement_item import PlacementItem
        if self._scene is None:
            return
        items = [it for it in self._scene.items() if isinstance(it, PlacementItem)]
        parents = {it.placement_data.parent_instance_id for it in items
                   if it.placement_data.part_role == "builtin"}
        for dev in items:
            if dev.instance_id not in parents:
                continue
            kids = [it for it in items if it.placement_data.parent_instance_id == dev.instance_id
                    and it.placement_data.part_role == "builtin"]
            before = [(k.pos(), k.placement_data.rotation, k.placement_data.mirror_x) for k in kids]
            from app.canvas import parts_layout
            parts_layout.place_on_border(dev, kids)
            if before != [(k.pos(), k.placement_data.rotation, k.placement_data.mirror_x) for k in kids]:
                self._relayout_builtins(dev)

    @named("Resize")
    def _on_placement_resized(self, placement_id: int, width_mm: float, height_mm: float) -> None:
        """Resized by any of its eight grips (§142): its size and place, its built-in connectors follow."""
        from app.database.instance_queries import (
            update_placement_pin_layout, update_placement_position, update_placement_size,
        )
        update_placement_size(placement_id, width_mm, height_mm)
        item = self._placement_item(placement_id)
        if item is not None:
            update_placement_position(placement_id, item.placement_data.x_mm, item.placement_data.y_mm)
            if item.placement_data.pin_layout:          # the edges not dragged kept their pins in place
                update_placement_pin_layout(placement_id, item.placement_data.pin_layout)
            self._relayout_builtins(item)
        self._follow_pins()

    @named("Move Pin")
    def _on_pin_layout_changed(self, placement_id: int, layout: dict) -> None:
        """A pin square dragged along the border (§142): this drawing's layout, wires follow."""
        from app.database.instance_queries import update_placement_pin_layout
        update_placement_pin_layout(placement_id, layout)
        self._follow_pins()

    @named("Resize Symbol")
    def _set_symbol_scale(self, placement_id: int, scale: float) -> None:
        """Right-click → Size ▸ on a device drawn from a symbol (§163): its first pin stays, wires follow."""
        from app.database.instance_queries import update_placement_pin_layout, update_placement_position
        item = self._placement_item(placement_id)
        if item is None or not item.is_drawn:
            return
        item.set_symbol_scale(scale)
        update_placement_pin_layout(placement_id, item.placement_data.pin_layout)
        update_placement_position(placement_id, item.placement_data.x_mm, item.placement_data.y_mm)
        self._relayout_builtins(item)
        self._follow_pins()
        self.statusBar().showMessage(f"{item.placement_data.designation} at {scale * 100:g} %.", 5000)

    @named("Reset Pin Layout")
    def _reset_pin_layout(self, placement_id: int) -> None:
        """Right-click → Reset Pin Layout: the library's layout again (the built-in connectors' spots stay)."""
        from app.database.instance_queries import update_placement_pin_layout
        item = self._placement_item(placement_id)
        if item is None:
            return
        layout = {k: v for k, v in (item.placement_data.pin_layout or {}).items() if k != "pins"}
        update_placement_pin_layout(placement_id, layout)
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)

    @named("Rotate / Flip")
    def _on_placement_transformed(
        self, placement_id: int, rotation: float, mirror_x: bool, mirror_y: bool
    ) -> None:
        from app.canvas.items.placement_item import PlacementItem
        from app.database.instance_queries import (
            update_placement_position, update_placement_transform,
        )
        update_placement_transform(placement_id, rotation, mirror_x, mirror_y)
        item = next((it for it in self._scene.items()
                     if isinstance(it, PlacementItem) and it.placement_id == placement_id),
                    None) if self._scene else None
        if item is not None:   # re-snapped to the grid after the rotate / flip
            update_placement_position(placement_id, item.placement_data.x_mm, item.placement_data.y_mm)
            # A device's built-in connectors stay on its border; one turned alone goes back (§142).
            self._relayout_builtins(item.device_item() if item.placement_data.part_role == "builtin" else item)
        self._follow_pins()

    def _set_orient_by_hand(self, on: bool) -> None:
        """Sheet → Orient Items by Hand (§177): on a harness sheet, items stay as turned by R / Y / X."""
        if self._harness_editor is not None:
            self._harness_editor.set_by_hand(on)

    def refresh_current_sheet(self) -> None:
        """
        Rebuild the open sheet from the database after library edits (pins
        added, removed, renumbered), keeping wire ends attached to their pins.
        """
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)   # also re-attaches wire ends

    @named("Move")
    def _on_selection_moved(self, result) -> None:
        """
        A moved selection or a dragged wire leg (move_session): store the
        wires, labels and junctions that followed, re-derive nets, and say
        if a wire now lies on top of another against the rule.
        """
        from app.database import net_queries as nq
        if self._scene is None:
            return
        for seg_id, points in result.wires.items():
            nq.update_wire_segment_points(seg_id, points)
        from app.database.instance_queries import update_placement_position
        for part in getattr(result, "placements", []):     # parts moved with their device (§141)
            update_placement_position(part.placement_id, part.placement_data.x_mm, part.placement_data.y_mm)
        for label in result.labels:
            nq.update_net_label(label.label_data)
        for jid, (x, y) in result.junctions.items():
            nq.move_junction(jid, x, y)
        # Moved sheet ports are stored with their wires, before nets and wire IDs
        # are worked out: else, for a moment, a port is off the wire end that
        # followed it, its port-joined wire splits and a part gets a new wire ID
        # (reported: W061 counting up while its port was moved; design log §116).
        from app.canvas.items.port_item import SheetPortItem
        for item in self._scene.selectedItems():
            if isinstance(item, SheetPortItem):
                nq.update_sheet_port(item.port_data)
        self._sync_wires()
        from app.canvas.wire_links import refresh_wire_conflicts
        changed = set(result.wires)
        clash = [p for p in refresh_wire_conflicts(self._scene) if changed & set(p)]
        if clash:
            from app.canvas.items.wire_item import WireItem
            items = {it.segment_id: it for it in self._scene.items() if isinstance(it, WireItem)}
            names = sorted({self._scene.wire_name(items[i]) for p in clash for i in p if i in items})
            self.statusBar().showMessage(
                f"{', '.join(names)} now lie on top of each other without splitting to different "
                "pins — shown in red (DRC: WIRE_OVERLAP). Select one and drag its leg away.", 12000)

    def _follow_pins(self) -> None:
        """Keep wire ends attached to pins after placements change shape or place."""
        if self._scene:
            from app.canvas.wire_links import follow_pins
            self._after_wire_sync(follow_pins(self._scene))

    @named("Delete")
    def _delete_selected(self) -> None:
        if self._scene:
            self._scene.delete_selected()

    @named("Delete")
    def _delete_annotations(self, wire_ids: list, label_ids: list, port_ids: list) -> None:
        """Delete wires, net labels and sheet ports from the current sheet."""
        if not self._scene:
            return
        from app.canvas.items.net_label_item import NetLabelItem
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.wire_item import WireItem
        from app.database import net_queries as nq

        wires, labels, ports = set(wire_ids), set(label_ids), set(port_ids)
        for item in list(self._scene.items()):
            if isinstance(item, WireItem) and item.segment_id in wires:
                nq.delete_wire(item.segment_id)
            elif isinstance(item, NetLabelItem) and item.label_data.id in labels:
                nq.delete_net_label(item.label_data.id)
            elif isinstance(item, SheetPortItem) and item.port_data.id in ports:
                nq.delete_sheet_port(item.port_data.id)
            else:
                continue
            self._scene.removeItem(item)
        self._lead_note = ""
        self._sync_wires()
        n = len(wires) + len(labels) + len(ports)
        msg = f"Deleted {n} item{'s' if n != 1 else ''}."
        if self._lead_note:                             # e.g. an extension gone: the device changed
            msg += f"  {self._lead_note}"
        self.statusBar().showMessage(msg, 8000 if self._lead_note else 4000)

    @named("Delete Wire Leg")
    def _delete_wire_legs(self, legs: list) -> None:
        """Delete single legs of wires: shortens them, or splits them in two."""
        self._lead_note = ""
        split = len(self._remove_wire_legs(legs))
        n = len(legs)
        msg = f"Deleted {n} wire leg{'s' if n != 1 else ''}."
        if split:
            msg += (f" {split} wire{'s were' if split != 1 else ' was'} split in two — "
                    "draw from one loose end to the other to join them again.")
        if self._lead_note:
            msg += f"  {self._lead_note}"
        self.statusBar().showMessage(msg, 8000)

    def _remove_wire_legs(self, legs: list) -> list[int]:
        """Delete wire legs on the open sheet and re-derive; returns the new second parts' segment ids."""
        sheet_id = self._current_sheet_id
        if not self._scene or not sheet_id:
            return []
        from app.canvas.items.wire_item import WireItem
        from app.database import net_queries as nq
        items = {it.segment_id: it for it in self._scene.items() if isinstance(it, WireItem)}
        parts: list[int] = []
        for seg_id, leg in legs:
            new_id = nq.delete_wire_leg(seg_id, leg)
            fresh = {s.id: s for s in nq.get_wire_segments_for_sheet(sheet_id)}
            item = items.get(seg_id)
            if item is not None:
                if seg_id in fresh:
                    item.update_points(fresh[seg_id])
                else:
                    self._scene.removeItem(item)
            if new_id is not None and new_id in fresh:
                self._scene.addItem(WireItem(fresh[new_id]))
                parts.append(new_id)
        self._sync_wires()
        return parts

    def _wire_net(self, segment_id: int) -> tuple[int, int, str] | None:
        """(connection id, net id, net name) of a drawn wire, if it has a net."""
        from app.database.connection import db
        row = db.fetchone("SELECT wc.id AS conn_id, n.id AS net_id, n.name FROM wire_segments ws "
                          "JOIN wire_connections wc ON wc.id = ws.connection_id "
                          "JOIN nets n ON n.id = wc.net_id WHERE ws.id = ?", (segment_id,))
        return (row["conn_id"], row["net_id"], row["name"]) if row else None

    @named("Cut Net Here")
    def _cut_net(self, segment_id: int, leg: int) -> None:
        """
        Right-click a wire leg → Cut Net Here: the leg goes, as with Delete
        This Leg, and the wires on the far side become a net of their own with
        a new automatic name (§126). The cut wire keeps the net. Delete This
        Leg instead keeps both sides on one net, to be redrawn.
        """
        from app.database import net_queries as nq
        from app.database.connection import db
        before = self._wire_net(segment_id)
        sheet_id = self._current_sheet_id
        if before is None or not sheet_id:
            self._delete_wire_legs([(segment_id, leg)])
            return
        conn_id, _net, name = before
        piece = next((p for p in nq.net_pieces(before[1]) if conn_id in p), {conn_id})
        new_parts = self._remove_wire_legs([(segment_id, leg)])
        now = self._wire_net(segment_id)
        if now is None:
            return
        new_conns = {r["connection_id"] for r in db.fetchall(
            f"SELECT connection_id FROM wire_segments WHERE id IN ({','.join('?' * len(new_parts))})",
            tuple(new_parts))} if new_parts else set()
        sheet_of = {r["id"]: r["sheet_id"] for r in db.fetchall(
            "SELECT wc.id, n.sheet_id FROM wire_connections wc JOIN nets n ON n.id = wc.net_id")}
        far, stuck = [], 0
        for p in nq.net_pieces(now[1]):
            if conn_id in p or not (p & (piece | new_conns)):
                continue
            if len({sheet_of.get(c) for c in p}) > 1:
                stuck += 1                     # continues through a sheet port: stays on the net
                continue
            far.append(nq.give_new_automatic_net(sheet_id, p))
        if far:
            self._sync_wires()
        # An automatic net is split by the cut itself: the far side already has another name.
        others = {r["name"] for r in db.fetchall(
            f"SELECT DISTINCT n.name FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
            f"WHERE wc.id IN ({','.join('?' * len(piece | new_conns))}) AND n.id <> ?",
            (*(piece | new_conns), now[1]))}
        if others:
            self.statusBar().showMessage(
                f"Net {name} cut — this side is {now[2]}, the other side {', '.join(sorted(others))}"
                + (" (part of it continues through a sheet port and stays on the net)." if stuck else "."),
                10000)
        else:
            self.statusBar().showMessage(
                f"Leg deleted, but {name} is still one net: the two sides are still connected "
                "(through a pin, splice, junction or sheet port).", 10000)

    @named("Separate from Net")
    def _separate_from_net(self, segment_id: int) -> None:
        """
        Right-click a wire → Separate from Net: the wire and everything
        connected to it leave a net that lies in several pieces joined only by
        their name, and get a new automatic name of their own (§126). The
        rule is net_editing.separate_from_net, shared with the AI (§152).
        """
        from app.database.net_editing import separate_from_net
        here = self._wire_net(segment_id)
        if here is None or not self._current_sheet_id:
            return
        try:
            name, new, n = separate_from_net(here[0])
        except ValueError as exc:
            text = str(exc)
            self.statusBar().showMessage(text[0].upper() + text[1:], 10000)
            return
        self._open_sheet(self._current_sheet_id)
        self.statusBar().showMessage(
            f"Separated from {name}: {n} wire{'s are' if n != 1 else ' is'} now {new} — rename it in "
            "Wire Properties, or by typing into a label.", 10000)

    @named("Delete Junction")
    def _delete_junctions(self, junction_ids: list) -> None:
        """Delete T-junctions: the wires through them are no longer joined there."""
        from app.database.net_queries import delete_junction
        for jid in junction_ids:
            delete_junction(jid)
        self._sync_wires()
        n = len(junction_ids)
        self.statusBar().showMessage(f"Deleted {n} junction{'s' if n != 1 else ''}.", 4000)

    @named("Replace with Splice")
    def _replace_junction_with_splice(self, junction_id: int) -> None:
        """
        Right-click a junction → Replace with Splice…: the wires through it are
        split there and attached to the ports of a new splice placed at the
        junction (each wire end on a port slot pointing back along the wire).
        """
        import math

        from PySide6.QtWidgets import QInputDialog

        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.wire_item import WireItem
        from app.canvas.wire_links import wires_through
        from app.database import instance_queries as iq
        from app.database import net_queries as nq
        from app.database.component_queries import get_all_components
        from app.database.splice_queries import PORT_SLOTS
        from app.models.instance import InstanceData, PlacementData
        from app.models.net import Point
        from app.utils.wire_geometry import move_end
        scene, sheet_id = self._scene, self._current_sheet_id
        if scene is None or not sheet_id:
            return
        junction = next((j for j in nq.get_junctions(sheet_id) if j[0] == junction_id), None)
        if junction is None:
            return
        _jid, cx, cy = junction
        splices = get_all_components("splice")
        if not splices:
            QMessageBox.information(self, "Replace with Splice",
                                    "The library has no splice components (component type 'splice').")
            return
        comp = splices[0]
        if len(splices) > 1:
            names = [c.name for c in splices]
            name, ok = QInputDialog.getItem(self, "Replace with Splice", "Splice to use:", names, 0, False)
            if not ok:
                return
            comp = splices[names.index(name)]

        items = {it.segment_id: it for it in scene.items() if isinstance(it, WireItem)}
        through = wires_through(scene, cx, cy)

        def at_end(pts: list) -> int | None:
            for k, p in ((0, pts[0]), (-1, pts[-1])):
                if math.hypot(p.x - cx, p.y - cy) <= 0.01:
                    return k
            return None
        arms_needed = sum(1 if at_end(items[sid].segment.points) is not None else 2 for sid in through)
        if arms_needed > len(PORT_SLOTS):
            QMessageBox.warning(self, "Replace with Splice",
                                f"{arms_needed} wire ends meet here; a splice takes at most {len(PORT_SLOTS)}.")
            return

        arms: list[tuple[int, bool]] = []          # (wire, its start is at the junction)
        for sid in through:
            k = at_end(items[sid].segment.points)
            if k is not None:
                arms.append((sid, k == 0))
            else:
                new_id = nq.split_wire_at(sid, cx, cy)
                arms.append((sid, False))
                if new_id is not None:
                    arms.append((new_id, True))
        fresh = {sg.id: sg for sg in nq.get_wire_segments_for_sheet(sheet_id)}
        free = list(PORT_SLOTS)
        for sid, at_start in arms:
            pts = list(fresh[sid].points)
            nb = pts[1] if at_start else pts[-2]
            d = math.hypot(nb.x - cx, nb.y - cy) or 1.0
            want = ((nb.x - cx) / d * 3.0, (nb.y - cy) / d * 3.0)
            slot = min(free, key=lambda s: math.hypot(s[0] - want[0], s[1] - want[1]))
            free.remove(slot)
            end = Point(round(cx + slot[0], 6), round(cy + slot[1], 6))
            nq.update_wire_segment_points(sid, move_end(pts, at_start, end))
        nq.delete_junction(junction_id)

        inst = InstanceData(component_id=comp.id, designation=iq.auto_designate(comp.id))
        iq.create_instance(inst)
        pl = PlacementData(instance_id=inst.id, sheet_id=sheet_id, x_mm=cx, y_mm=cy, is_main=True,
                           component_name=comp.name, component_type=comp.component_type,
                           sub_type=comp.sub_type, designation=inst.designation)
        iq.create_placement(pl)

        fresh = {sg.id: sg for sg in nq.get_wire_segments_for_sheet(sheet_id)}
        for sid, _at_start in arms:
            if sid in items:
                items[sid].update_points(fresh[sid])
            else:
                scene.addItem(WireItem(fresh[sid]))
        item = PlacementItem(pl, pins=[])
        item.move_finished.connect(self._on_placement_moved)
        item.selected_changed.connect(self._on_placement_selected)
        item.resize_finished.connect(self._on_placement_resized)
        item.pin_layout_changed.connect(self._on_pin_layout_changed)
        scene.addItem(item)
        self._sync_wires()          # the wire ends on its slots become its ports
        from app.database import lead_fitting as lf
        joint = lf.joint_of_lead(inst.id)       # at a flying lead's end: the device's joint (§145)
        if joint:
            self._refresh_designations()
            self._sync_wires()
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        self.statusBar().showMessage(
            f"Junction replaced by splice {joint or inst.designation} ({comp.name}) with {len(arms)} ports"
            + (" — a part of the device (its lead's joint)." if joint else "."), 8000)

    # ── Connectors fitted to flying leads (§145, §148) ──────────────────────

    def _fit_to_device(self, device_id: int, connector_id: int) -> str:
        """The connector becomes a fitted part of the device; its symbol shows the new name."""
        from app.database import lead_fitting as lf
        from app.database.instance_queries import get_instance
        before = get_instance(connector_id)
        name = lf.fit_connector(device_id, connector_id)
        self._refresh_designations()
        dev = get_instance(device_id)
        old = before.designation if before is not None else "?"
        return (f"{old} is now {name}, fitted to {dev.designation if dev else '?'}'s leads "
                f"(part of {dev.designation if dev else '?'}, in no harness).")

    def _refresh_designations(self) -> None:
        """Placement items whose designation changed in the project show the new one."""
        if self._scene is None or self._harness_editor is not None:
            return
        from app.canvas.items.placement_item import PlacementItem
        from app.database.instance_queries import get_placements_for_sheet
        fresh = {pl.id: pl for pl in get_placements_for_sheet(self._current_sheet_id or 0)}
        for it in self._scene.items():
            if isinstance(it, PlacementItem):
                pl = fresh.get(it.placement_id)
                if pl is not None and (pl.designation, pl.part_role) != (it.placement_data.designation,
                                                                          it.placement_data.part_role):
                    it.update_placement(pl)

    def _reconcile_lead_assemblies(self) -> str:
        """After an edit: each device with flying leads is the assembly its drawing shows (§145)."""
        if self._scene is None or self._harness_editor is not None or not self._current_sheet_id:
            return ""
        from app.database import lead_fitting as lf
        notes = [n for n in (lf.reconcile_assembly(d) for d in lf.devices_with_leads(self._current_sheet_id)) if n]
        return "  ".join(notes)

    @named("Connect Lead")
    def _on_wire_end_moved(self, wire, before: list, after: list) -> None:
        """
        A wire's loose end dragged (§145): onto a pin of a free connector, a
        flying lead makes it a fitted part of its device; anywhere else it is
        only moved. Refused: back where it was, with the reason.
        """
        from app.canvas.move_session import apply_points
        from app.canvas.wire_links import lead_fit_plan, refresh_wire_conflicts
        from app.database import net_queries as nq
        if self._scene is None:
            return
        why, device, connector = lead_fit_plan(self._scene, after, wire)
        if why:
            apply_points(wire, before)
            self.statusBar().showMessage(why, 10000)
            return
        note = self._fit_to_device(device, connector) if device and connector else ""
        undo.describe(self._lead_step_text(wire, after))
        apply_points(wire, after)
        nq.update_wire_segment_points(wire.segment_id, after)
        self._sync_wires()
        refresh_wire_conflicts(self._scene)
        if note:
            self.statusBar().showMessage(note, 10000)

    def _lead_step_text(self, wire, points: list) -> str:
        """What a dragged wire end now connects, for the History ("A2-W2 1 → A2-X16:1")."""
        from app.canvas.wire_links import end_key_at
        from app.database.connection import db
        what = self._scene.wire_name(wire) if self._scene is not None else ""
        lead = db.fetchone("SELECT c.name, cc.conductor_no FROM cable_conductors cc JOIN cables c "
                           "ON c.id = cc.cable_id WHERE cc.connection_id = ?", (wire.segment.connection_id,))
        if lead is not None:
            what = f"{lead['name']} {lead['conductor_no']}"
        if self._scene is None:
            return what
        for pt in (points[-1], points[0]):
            key = end_key_at(self._scene, pt)
            if key[0] == "pin" and len(key) == 3:
                pin = db.fetchone("SELECT ci.designation, p.pin_number FROM component_instances ci, pins p "
                                  "WHERE ci.id = ? AND p.id = ?", (key[1], key[2]))
                if pin is not None:
                    return f"{what} → {pin['designation']}:{pin['pin_number']}"
        return what

    @named("Save as Device Assembly")
    def _save_as_device_assembly(self, device_id: int) -> None:
        """Right-click a device → Save as Device Assembly…: the drawing's assembly into the library."""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit

        from app.database import lead_fitting as lf
        from app.database.instance_queries import get_instance
        dev = get_instance(device_id)
        if dev is None:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Save as Device Assembly")
        form = QFormLayout(dlg)
        name = QLineEdit(lf.suggested_assembly_name(device_id))
        ipn = QLineEdit()
        ipn.setPlaceholderText("optional — the company's own part number")
        form.addRow("Name:", name)
        form.addRow("Internal P/N:", ipn)
        fitted = ", ".join(sorted({f.slot for f in lf.actual_assembly(device_id).fitted if f.cavities}))
        form.addRow("", QLabel(f"{dev.component_name} with {fitted or '—'} fitted, as drawn on the sheet "
                               "(cavities and extensions included)."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.save_device_assembly(device_id, name.text(), ipn.text())

    def save_device_assembly(self, device_id: int, name: str, internal_part_number: str = "") -> bool:
        from app.database import lead_fitting as lf
        undo.describe(name.strip())
        try:
            lf.save_as_assembly(device_id, name, internal_part_number)
        except lf.AssemblyError as exc:
            QMessageBox.warning(self, "Save as Device Assembly", str(exc))
            return False
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        db_editor = getattr(self, "_db_editor", None)
        if db_editor is not None and db_editor.isVisible():
            db_editor.reload_all()
        self.statusBar().showMessage(f"Saved as the device assembly {name.strip()} in the library.", 8000)
        return True

    @named("Wire Properties")
    def _edit_selected_wire(self) -> None:
        if not self._scene:
            return
        wires, _, _ = self._scene.selected_annotation_ids()
        if len(wires) != 1:
            QMessageBox.information(self, "Wire Properties", "Select one wire first.")
            return
        self._edit_wire_properties(wires[0])

    @named("Wire Properties")
    def open_wire_properties(self, segment_id: int, sheet_id: int) -> None:
        """
        From the Net List / Device Tree: edit the wire. On a logical sheet,
        show the wire's sheet and select it first. On a harness sheet, stay
        there: the segments the wire runs through are selected instead.
        """
        from app.canvas.items.wire_item import WireItem
        from app.database.connection import db
        ed = self._harness_editor
        row = db.fetchone("SELECT connection_id FROM wire_segments WHERE id = ?", (segment_id,))
        if ed is not None and row and row["connection_id"] in ed.routes:
            self._show_wire_route(segment_id)
            self._edit_wire_properties(segment_id)
            return
        # Not in this harness (or a logical sheet is open): go to the wire's sheet.
        if sheet_id != self._current_sheet_id:
            self._open_sheet(sheet_id)
        if self._scene:
            self._scene.clearSelection()
            for it in self._scene.items():
                if isinstance(it, WireItem) and it.segment_id == segment_id:
                    it.setSelected(True)
        self._edit_wire_properties(segment_id)

    def _show_wire_route(self, segment_id: int) -> None:
        """On the open harness sheet, select the segments this wire runs through (if any)."""
        from app.database.connection import db
        ed = self._harness_editor
        row = db.fetchone("SELECT connection_id FROM wire_segments WHERE id = ?", (segment_id,))
        route = ed.routes.get(row["connection_id"]) if ed is not None and row else None
        if ed is not None:
            ed.show_items([ed.segments[s] for s in (route.segment_ids if route else [])
                           if s in ed.segments])

    @named("Wire Properties")
    def _edit_wire_properties(self, segment_id: int) -> None:
        from app.windows.dialogs.wire_properties_dialog import WirePropertiesDialog
        dlg = WirePropertiesDialog(segment_id, self)
        if dlg.exec() == WirePropertiesDialog.DialogCode.Accepted:
            if dlg.result_connection is not None:
                self._propagate_type_through_ports(dlg.result_connection.id)
            if self._harness_editor is not None:
                # Wire type / harness changes can change routes and lengths here.
                self._harness_editor.refresh()
                return
            if dlg.renamed and self._current_sheet_id:
                # Labels and sheet ports were renamed in the database, on every sheet
                # the net is on: this sheet reloads, the other open ones follow.
                self._open_sheet(self._current_sheet_id)
                self.statusBar().showMessage(
                    f"Net {dlg.renamed[0]} renamed to {dlg.renamed[1]} on every sheet — its labels and "
                    "sheet ports follow.", 8000)
                return
            self._sync_wires()

    def _propagate_type_through_ports(self, connection_id: int, show: bool = True) -> str:
        """
        A wire type set on one side of a sheet port is the other side's too.
        Returns the status text (also shown unless show is False).
        """
        from app.database.net_queries import propagate_wire_type
        changed, skipped = propagate_wire_type(connection_id)
        msg = (f"Wire type also set on {len(changed)} wire{'s' if len(changed) != 1 else ''} "
               "joined through sheet ports.") if changed else ""
        if skipped:
            msg += " Not set on the wire joined through a sheet port (Strict): " + "; ".join(skipped)
        msg = msg.strip()
        if msg and show:
            self.statusBar().showMessage(msg, 10000)
        return msg

    def _refresh_port_references(self, scene) -> None:
        """The sheet ports show where their matching ports are now (zones, §121), and whether
        a wire reaches them (else their connection point is marked, §122)."""
        from app.canvas.items.port_item import SheetPortItem
        from app.canvas.items.wire_item import WireItem
        from app.database.net_queries import _on_polyline, port_references
        if scene is None:
            return
        wires = [it.segment.points for it in scene.items() if isinstance(it, WireItem)]
        for it in scene.items():
            if isinstance(it, SheetPortItem):
                it.set_references(port_references(it.port_data))
                it.set_on_wire(any(_on_polyline(pts, it.port_data.x, it.port_data.y) for pts in wires))
                it.refresh()                     # its net may have changed too

    def _sync_wires(self) -> None:
        """Re-derive wire↔pin attachments and nets for the open sheet."""
        if self._scene:
            from app.canvas.wire_links import sync_wire_links
            from app.database.net_queries import reconcile_port_wire_types
            warnings = sync_wire_links(self._scene)
            self._refresh_port_references(self._scene)
            # Wires newly joined through ports take the joined wire's type.
            if self._harness_editor is None and reconcile_port_wire_types():
                from app.canvas.wire_links import refresh_label_displays
                refresh_label_displays(self._scene)
            self._after_wire_sync(warnings)

    def _after_wire_sync(self, warnings: list) -> None:
        if self._background:          # redrawing a sheet that is not active: nothing changed
            return
        note = self._reconcile_lead_assemblies()        # a fitted connector added / removed (§145)
        self._lead_note = note                          # kept for a message shown after this one
        if note:
            warnings = list(warnings) + [note]
        if self._scene is not None and self._harness_editor is None:
            from app.canvas import cable_display, wire_colours
            cable_display.refresh(self._scene)    # conductors, HV orange, markers follow the wires
            wire_colours.apply(self._scene)       # a wire type changed: its colour too (§170)
        if warnings:
            self.statusBar().showMessage("  ".join(warnings), 8000)
        if self._device_tree_panel:
            self._device_tree_panel.reload()   # typed wires are listed under harnesses
        nav = getattr(self, "_navigator", None)
        if nav is not None and nav.isVisible():
            nav.reload_nets()

    @named("Delete")
    def _delete_placements(self, placement_ids: list) -> None:
        """
        Remove placements from the current sheet. The master instances stay;
        any left with no placement anywhere become orphaned (shown in grey italics
        in the Device Tree, and placeable again).
        """
        if not self._scene:
            return
        from app.canvas.items.placement_item import PlacementItem
        from app.database.instance_queries import delete_placement

        items = {
            item.placement_id: item
            for item in self._scene.items()
            if isinstance(item, PlacementItem)
        }
        # A device's instance goes with its parts' instances on this sheet and the
        # conductors it owns here (§141); a cable assembly's when both its ends go.
        from app.database.connection import db
        from app.database import net_queries as nq
        gone = {items[p].instance_id for p in placement_ids if p in items}
        extra = [it.placement_id for it in items.values()
                 if it.placement_data.parent_instance_id in gone and it.placement_id not in placement_ids
                 and it.placement_data.part_role != "assembly_end"]
        placement_ids = list(placement_ids) + extra
        owners = gone | {r["parent_instance_id"] for r in db.fetchall(
            "SELECT DISTINCT parent_instance_id FROM component_instances WHERE part_role = 'assembly_end' "
            "AND parent_instance_id IS NOT NULL")
            if r["parent_instance_id"] is not None and all(
                it.placement_id in placement_ids for it in items.values()
                if it.placement_data.parent_instance_id == r["parent_instance_id"])}
        for owner in owners:
            for r in db.fetchall("SELECT ws.id FROM wire_segments ws JOIN wire_connections wc "
                                 "ON wc.id = ws.connection_id WHERE ws.sheet_id = ? AND wc.owner_instance_id = ?",
                                 (self._current_sheet_id, owner)):
                nq.delete_wire(r["id"])
        from app.database import cable_queries as cabq
        cabq.prune()
        # A connector fitted to a device's leads (or its joint) is removed from the device with
        # its last instance (§145): the device is then what is left — its leads end loose.
        removed_parts = [items[p] for p in placement_ids if p in items
                         and items[p].placement_data.part_role in ("fitted", "joint")
                         and items[p].placement_data.parent_instance_id not in gone]
        for pid in placement_ids:
            delete_placement(pid)
            item = items.get(pid)
            if item is not None:
                self._scene.removeItem(item)
        from app.database.instance_queries import delete_instance, get_placements_for_instance
        removed = []
        for it in removed_parts:
            if not get_placements_for_instance(it.instance_id):
                delete_instance(it.instance_id)
                removed.append(it.placement_data.designation)
        note = self._reconcile_lead_assemblies() if removed else ""
        if owners and self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)

        self._sync_wires()   # wires that ended on those pins come loose

        if self._device_tree_panel:
            self._device_tree_panel.reload()
        if self._props_panel:
            self._props_panel.clear()
        n = len(placement_ids)
        text = f"Deleted {n} instance{'s' if n != 1 else ''} — item{'s' if n != 1 else ''} kept in the Device Tree."
        if removed:
            text = f"Removed {', '.join(removed)} from the device: its leads end loose."
        self.statusBar().showMessage(f"{text}  {note}".strip(), 8000 if removed else 4000)

    def _on_scene_selection(self) -> None:
        """Only wires selected on a logical sheet: the Properties panel shows them (§138)."""
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.wire_item import WireItem
        if self._scene is None or self._harness_editor is not None or not self._props_panel:
            return
        try:
            chosen = self._scene.selectedItems()
        except RuntimeError:                # the scene is being replaced
            return
        wires = [it.segment_id for it in chosen if isinstance(it, WireItem)]
        if wires and not any(isinstance(it, PlacementItem) for it in chosen):
            self._props_panel.show_wires(wires)

    def _on_props_nets_changed(self, note: str) -> None:
        """A net renamed or joined in the Properties panel: the sheet shows it."""
        undo.name_step("Edit Net")
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)
        if self._props_panel:
            self._props_panel.refresh_nets()
        self.statusBar().showMessage(note, 8000)

    def _on_props_wires_changed(self, connection_ids: list, note: str) -> None:
        """Wire properties set for several wires: types go through sheet ports, the sheet follows."""
        undo.name_step("Edit Wire")
        for cid in connection_ids:
            self._propagate_type_through_ports(cid, show=False)
        self._sync_wires()
        self.statusBar().showMessage(note, 8000)

    def _on_placement_selected(self, placement_id: int, selected: bool) -> None:
        """When a placement is selected on canvas, show instance in properties."""
        if not selected:
            return
        if not self._scene:
            return
        from app.canvas.items.placement_item import PlacementItem
        chosen = list(dict.fromkeys(it.instance_id for it in self._scene.selectedItems()
                                    if isinstance(it, PlacementItem)))
        if len(chosen) > 1 and self._props_panel:
            self._props_panel.show_instances(chosen)        # several: one "Assigned to" for all (§134)
            return
        # Find the instance_id for this placement
        for item in self._scene.items():
            if isinstance(item, PlacementItem) and item.placement_id == placement_id:
                if self._props_panel:
                    self._props_panel.show_instance(item.instance_id)
                return

    # ─────────────────────────────────────────────────────────────────────────
    # CROSS-NAVIGATION (Phase 4)
    # ─────────────────────────────────────────────────────────────────────────

    def _on_canvas_ctrl_click(self, instance_id: int) -> None:
        """Ctrl+click on a placement → highlight in device tree (and the other visible sheets)."""
        if self._device_tree_panel:
            self._device_tree_panel.highlight_instance(instance_id, self._current_sheet_id)
        if self._props_panel:
            self._props_panel.show_instance(instance_id)
        self._echo_found([("instance", instance_id)])

    def _navigate_to_placement(self, kind: str, item_id: int, sheet_id: int) -> None:
        """Device Tree child row: open its sheet, select and centre that placement."""
        from app.canvas.items.placement_item import PlacementItem
        if sheet_id != self._current_sheet_id:
            self._open_sheet(sheet_id)
        if not self._scene or not self._canvas:
            return
        if kind == "view" and self._harness_editor is not None:      # a connector's pin side view … (§163)
            vitem = self._harness_editor.view_items.get(item_id)
            if vitem is not None:
                self._harness_editor.show_items([vitem])
            return
        if kind == "node" and self._harness_editor is not None:
            node = self._harness_editor.nodes.get(item_id)
            if node is not None:
                self._harness_editor.show_items([node])
                if node.instance_id is not None:
                    self._echo_found([("instance", node.instance_id)])
            return
        item = next((it for it in self._scene.items()
                     if isinstance(it, PlacementItem) and it.placement_id == item_id), None)
        if item is not None:
            self._scene.clearSelection()
            item.setSelected(True)
            self._canvas.centerOn(item.sceneBoundingRect().center())
            self._echo_found([("instance", item.instance_id)])

    def _accessory_item(self, sheet_id: int, placement_id: int):
        """Open the accessory's harness sheet (if needed) and return its item there."""
        if sheet_id != self._current_sheet_id:
            self._open_sheet(sheet_id)
        ed = self._harness_editor
        return ed.accessories.items.get(placement_id) if ed is not None else None

    def _show_accessory(self, sheet_id: int, placement_id: int) -> None:
        """Device Tree double-click on an accessory: select and centre it on its harness sheet."""
        item = self._accessory_item(sheet_id, placement_id)
        if item is None or self._harness_editor is None:
            self.statusBar().showMessage("That accessory is not drawn (its segments changed).", 6000)
            return
        self._harness_editor.show_items([item])
        self._echo_found([("accessory", placement_id)])
        from app.database.accessory_queries import path_text
        self.statusBar().showMessage(
            f"{item.placement.short_label}  {item.placement.component_name}  —  "
            f"{path_text(item.placement)}.", 8000)

    @named("Accessory Properties")
    def _edit_accessory(self, sheet_id: int, placement_id: int) -> None:
        """Device Tree → Accessory Properties…"""
        item = self._accessory_item(sheet_id, placement_id)
        if item is None or self._harness_editor is None:
            return
        self._harness_editor.show_items([item])
        self._harness_editor.accessories.edit(item)

    def _on_accessories_deleted(self, _ids: list) -> None:
        """Deleted in the Device Tree: the open harness sheet stops drawing them."""
        undo.name_step("Delete Accessory")
        if self._harness_editor is not None:
            self._harness_editor.accessories.rebuild()
        self._refresh_modified()

    def _on_tree_wires_changed(self) -> None:
        """A wire renamed (its ID shows on labels, tables, lists) or moved into / out of a loom."""
        undo.name_step("Edit Wire")
        if self._harness_editor is not None:
            self._harness_editor.refresh()
        elif self._scene is not None:
            from app.canvas import cable_display
            from app.canvas.wire_links import refresh_label_displays
            refresh_label_displays(self._scene)
            cable_display.refresh(self._scene)        # cable IDs on the markers
        nav = getattr(self, "_navigator", None)
        if nav is not None and nav.isVisible():
            nav.reload_nets()
        self._refresh_modified()

    def _on_instances_deleted(self, _instance_ids: list) -> None:
        """Instances deleted in the Device Tree: redraw the open sheet without them."""
        undo.name_step("Delete Item")
        if self._current_sheet_id:
            self._open_sheet(self._current_sheet_id)
        nav = getattr(self, "_navigator", None)
        if nav is not None and nav.isVisible():
            nav.reload_nets()
        self._refresh_modified()

    def _on_tree_instance_selected(self, instance_id: int) -> None:
        """Single-click in device tree → show in properties."""
        if self._props_panel:
            self._props_panel.show_instance(instance_id)

    @named("Assign")
    def _on_props_assign(self, instance_ids: list, section_id, harness_id) -> None:
        """Properties → Assigned to → Apply, for one item or several: the move with its checks."""
        if self.move_items(instance_ids, section_id, harness_id) and self._props_panel:
            if len(instance_ids) > 1:
                self._props_panel.show_instances(instance_ids)
            else:
                self._props_panel.show_instance(instance_ids[0])

    def _on_tree_instances_selected(self, instance_ids: list) -> None:
        """Several items selected in the Device Tree → one "Assigned to" for all (§134)."""
        if self._props_panel:
            self._props_panel.show_instances(list(instance_ids))

    # ── Moving items to another harness (design log §134) ───────────────────────

    @named("Move to Harness")
    def move_items(self, instance_ids: list, section_id: int | None, harness_id: int | None) -> bool:
        """
        Assign items to a section or harness, under §134's rules: refused (and
        why) while an item is on its old harness sheet or a wire of it runs to
        an item that stays; else asked to confirm when wires go along. Returns
        whether the items moved.
        """
        from app.database import harness_moves as hm
        plan = hm.check_move(list(instance_ids), section_id, harness_id)
        if not plan.ok:
            QMessageBox.warning(self, "Move to Another Harness",
                                f"Not moved to {plan.target_name}.\n\n{plan.refusal_text()}")
            return False
        if plan.wires:
            n = len(instance_ids)
            answer = QMessageBox.question(
                self, "Move to Another Harness",
                f"Move {n} item{'s' if n != 1 else ''} to {plan.target_name}?\n\n{plan.summary_text()}",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
            if answer != QMessageBox.StandardButton.Ok:
                return False
        hm.apply_move(plan)
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        self.refresh_current_sheet()
        n = len(instance_ids)
        self.statusBar().showMessage(
            f"{n} item{'s' if n != 1 else ''} now in {plan.target_name}"
            + (f", with {len(plan.wires)} wire{'s' if len(plan.wires) != 1 else ''}" if plan.wires else "")
            + ".", 8000)
        return True

    @named("Rename Item")
    def _rename_item(self, instance_id: int) -> None:
        """Device Tree → Rename…: an item's designation, under the Properties panel's rule (§165)."""
        from PySide6.QtWidgets import QInputDialog
        from app.database.instance_queries import get_instance, update_instance
        from app.database.operations import OperationRefused, check_designation
        inst = get_instance(instance_id)
        if inst is None:
            return
        old = inst.designation
        name, ok = QInputDialog.getText(self, "Rename Item", "New designation:", text=old)
        if not ok or name.strip() == old:
            return
        try:
            new = check_designation(instance_id, name)
        except OperationRefused as exc:
            QMessageBox.warning(self, "Rename Item", str(exc))
            return
        inst.designation = new
        update_instance(inst)
        undo.describe(f"{old} → {new}")
        self._on_instance_updated(instance_id)
        if self._props_panel is not None:
            self._props_panel.refresh_instance(instance_id)
        self.statusBar().showMessage(f"Renamed {old} to {new}.", 5000)

    @named("Rename Harness")
    def _rename_harness(self, harness_id: int) -> None:
        """Device Tree → Rename Harness…: only the name; offers to rename its harness sheet too."""
        from PySide6.QtWidgets import QInputDialog
        from app.database import harness_moves as hm
        from app.database import harness_queries as hq
        from app.database.connection import db
        row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (harness_id,))
        if row is None:
            return
        name, ok = QInputDialog.getText(self, "Rename Harness", "New name:", text=row["name"])
        if not ok or not name.strip() or name.strip() == row["name"]:
            return
        sheet_id = hq.harness_sheet_id(harness_id)
        sheet = project.get_sheet(sheet_id) if sheet_id is not None else None
        rename_sheet = False
        if sheet is not None and sheet["name"] != name.strip():
            rename_sheet = QMessageBox.question(
                self, "Rename Harness", f"Rename its harness sheet '{sheet['name']}' to "
                f"'{name.strip()}' too?") == QMessageBox.StandardButton.Yes
        try:
            hm.rename_harness(harness_id, name, rename_sheet)
        except ValueError as exc:
            QMessageBox.warning(self, "Rename Harness", str(exc))
            return
        if rename_sheet and sheet_id is not None:
            self._rename_sheet(sheet_id, name.strip())
            self._sheet_panel.load_sheets(project.get_sheets())
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        self.statusBar().showMessage(f"Harness {row['name']} renamed to {name.strip()}.", 6000)

    @named("Delete Harness")
    def _delete_harness(self, harness_id: int) -> None:
        from app.database import harness_moves as hm
        from app.database.connection import db
        row = db.fetchone("SELECT name FROM harnesses WHERE id = ?", (harness_id,))
        if row is None or QMessageBox.question(self, "Delete Harness", f"Delete the harness {row['name']}?") \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            hm.delete_harness(harness_id)
        except ValueError as exc:
            QMessageBox.warning(self, "Delete Harness", str(exc))
            return
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        self.refresh_current_sheet()
        self.statusBar().showMessage(f"Harness {row['name']} deleted.", 6000)

    def _move_everything(self, from_harness: int, to_harness: int) -> None:
        from app.database import harness_moves as hm
        items = hm.harness_items(from_harness)
        if not items:
            self.statusBar().showMessage("That harness has no items.", 5000)
            return
        self.move_items(items, None, to_harness)

    # ── Split Wire Here / Split Wires Along a Line (§134) ───────────────────────

    @named("Split Wire")
    def _split_wire_here(self, segment_id: int, x: float, y: float) -> None:
        from app.database import net_queries as nq
        new_id = nq.split_wire_gap(segment_id, x, y)
        if new_id is None:
            self.statusBar().showMessage("The wire was not split: right-click on the wire itself.", 6000)
            return
        self._after_splits([segment_id], [new_id])
        self.statusBar().showMessage("Wire split in two: the same net and properties, the second part a "
                                     "new wire ID.", 8000)

    @named("Split Wires Along a Line")
    def _split_wires_along(self, x1: float, y1: float, x2: float, y2: float) -> None:
        from app.database import net_queries as nq
        from app.models.net import Point
        if not self._current_sheet_id:
            return
        count, new_ids = nq.split_wires_along(self._current_sheet_id, Point(x1, y1), Point(x2, y2))
        if not count:
            self.statusBar().showMessage("The line crosses no wire (far enough from its ends).", 6000)
            return
        self._after_splits([], new_ids)
        self.statusBar().showMessage(f"{count} wire{'s' if count != 1 else ''} split along the line — "
                                     "the same nets and properties, the second parts new wire IDs.", 8000)

    def _after_splits(self, changed: list[int], new_ids: list[int]) -> None:
        """Redraw the split wires and their new parts, then re-derive."""
        from app.canvas.items.wire_item import WireItem
        from app.database import net_queries as nq
        if not self._scene or not self._current_sheet_id:
            return
        fresh = {s.id: s for s in nq.get_wire_segments_for_sheet(self._current_sheet_id)}
        for it in [i for i in self._scene.items() if isinstance(i, WireItem)]:
            if it.segment_id in fresh:
                it.update_points(fresh[it.segment_id])
        for sid in new_ids:
            if sid in fresh:
                self._scene.addItem(WireItem(fresh[sid]))
        self._sync_wires()

    def _on_canvas_ctrl_click_wire(self, segment_id: int) -> None:
        """Ctrl/Cmd+click on a wire → highlight it in the Device Tree."""
        if not self._device_tree_panel:
            return
        from app.database.connection import db
        row = db.fetchone("SELECT connection_id FROM wire_segments WHERE id = ?", (segment_id,))
        conn_id = row["connection_id"] if row else None
        if conn_id:
            self._echo_found([("wire", conn_id)])
        shown = self._device_tree_panel.highlight_wires([conn_id]) if conn_id else 0
        if not shown:
            self.statusBar().showMessage(
                "This wire has no wire type yet, so it is not listed in the Device Tree "
                "(give it a type with T or Wire Properties).", 8000)

    def _on_canvas_ctrl_click_segment(self, segment_id: int) -> None:
        """Ctrl/Cmd+click on a harness segment → highlight its wires in the Device Tree."""
        if self._harness_editor is None or not self._device_tree_panel:
            return
        from app.database.harness_queries import get_segment
        wires = self._harness_editor.wires_through(segment_id)
        shown = self._device_tree_panel.highlight_wires(wires)
        seg = get_segment(segment_id)
        label = seg.label if seg else "Segment"
        msg = f"{label}: {len(wires)} wire{'s' if len(wires) != 1 else ''} routed through"
        if shown < len(wires):
            msg += (f" — {len(wires) - shown} without a wire type "
                    f"{'is' if len(wires) - shown == 1 else 'are'} not listed in the Device Tree")
        self.statusBar().showMessage(msg + ".", 8000)

    def _on_tree_wire_double_clicked(self, segment_id: int, sheet_id: int, connection_id: int) -> None:
        """
        Double-click a wire in the Device Tree: show it. On a harness sheet
        routing it, select the segments it runs through; otherwise select the
        whole wire on its logical sheet (Wire Properties is on right-click).
        """
        ed = self._harness_editor
        route = ed.routes.get(connection_id) if ed is not None else None
        if ed is None or route is None:
            self._show_wire(connection_id, segment_id, sheet_id)
            self._echo_found([("wire", connection_id)])
            return
        if not route.segment_ids:
            ed.show_items([])
            self.statusBar().showMessage(f"Wire not routed on this sheet: {route.message}.", 8000)
            return
        ed.show_items([ed.segments[s] for s in route.segment_ids if s in ed.segments])
        labels = " + ".join(ed.segments[s].segment.label for s in route.segment_ids if s in ed.segments)
        length = route.text if route.length_mm is not None else route.message
        self.statusBar().showMessage(f"Wire runs through {labels}  —  {length}.", 8000)
        self._echo_found([("wire", connection_id)])

    def _show_wire(self, connection_id: int, segment_id: int, sheet_id: int) -> None:
        """
        Select and centre a whole wire on its logical sheet. A wire continuing
        through sheet ports has a part on several sheets: the open sheet's part
        is shown if it has one, so the sheet does not change needlessly.
        """
        from app.canvas.items.wire_item import WireItem
        from app.database.connection import db
        from app.database.wires import physical_wire_of, wire_label
        parts = [c.id for c in physical_wire_of(connection_id)] or [connection_id]
        marks = ",".join("?" * len(parts))
        segs = db.fetchall(f"SELECT id, sheet_id FROM wire_segments WHERE connection_id IN ({marks}) "
                           "ORDER BY id", tuple(parts))
        best = self._preferred_sheet([r["sheet_id"] for r in segs]) if segs else None
        here = next((r for r in segs if r["sheet_id"] == best), None)
        target = here or {"id": segment_id, "sheet_id": sheet_id}
        if target["sheet_id"] != self._current_sheet_id:
            self._open_sheet(target["sheet_id"])
        if self._scene is None or self._canvas is None:
            return
        item = next((it for it in self._scene.items()
                     if isinstance(it, WireItem) and it.segment_id == target["id"]), None)
        if item is None:
            return
        self._scene.clearSelection()
        item.setSelected(True)
        item.selected_leg = None            # the whole wire, not one leg
        item.update()
        self._canvas.centerOn(item.sceneBoundingRect().center())
        number = db.fetchone("SELECT wire_number FROM wire_connections WHERE id = ?", (connection_id,))
        label = wire_label(number["wire_number"]) if number else ""
        self.statusBar().showMessage(f"{label or 'Wire'} selected." , 5000)

    def show_report_items(self, harness_id: int | None, refs: list, where: str = "auto") -> None:
        """
        Project Navigator (BOM, Wire List, Segments): show what a row counts,
        whichever sheet is open — refs ("instance", id), ("wire", connection
        id), ("accessory", placement id), ("segment", id). A harness report
        goes to its harness sheet (opened if needed); devices, wires in no
        harness, a harness without a sheet, or where == "logical" go to the
        logical sheet. The main window comes to the front.
        """
        from app.database.harness_queries import harness_sheet_id
        self.raise_()
        self.activateWindow()
        sheet = harness_sheet_id(harness_id) if harness_id and where != "logical" else None
        if sheet is not None and (where == "harness" or self._drawn_on_harness_sheet(sheet, harness_id, refs)):
            self._show_on_harness_sheet(sheet, refs)
        elif sheet is not None:      # in the harness, but not drawn on its sheet yet
            self._show_on_logical_sheet(refs, "Not on the harness sheet yet — ")
        else:
            self._show_on_logical_sheet(refs)
        self._echo_found(refs)

    def _preferred_sheet(self, sheets: list[int]) -> int:
        """Of these sheets: the active one, else one in view, else one open in a tab, else the first."""
        visible = [v.sheet_id for v in self._area.visible_views()] if self._area is not None else []
        return next((s for s in [self._current_sheet_id, *visible, *self._views] if s in sheets), sheets[0])

    def _drawn_on_harness_sheet(self, sheet_id: int, harness_id: int | None, refs: list) -> bool:
        """Is any of refs drawn on this harness sheet (a connector placed, a wire routed)?"""
        from app.database import harness_queries as hq
        from app.database.connection import db
        nodes = {n.instance_id for n in hq.get_nodes(sheet_id) if n.instance_id}
        routes = None
        for kind, ident in refs:
            if kind in ("accessory", "segment") or (kind == "instance" and ident in nodes):
                return True
            if kind == "wire":
                routes = routes if routes is not None else hq.compute_routes(harness_id) if harness_id else {}
                route = routes.get(ident)
                if route is not None and route.segment_ids:
                    return True
                row = db.fetchone("SELECT from_instance_id, to_instance_id FROM wire_connections "
                                  "WHERE id = ?", (ident,))
                if row and (row["from_instance_id"] in nodes or row["to_instance_id"] in nodes):
                    return True
        return False

    def _show_on_harness_sheet(self, sheet_id: int, refs: list) -> None:
        from app.database.connection import db
        if sheet_id != self._current_sheet_id:
            self._open_sheet(sheet_id)
        ed = self._harness_editor
        if ed is None:
            return
        items: list = []
        missing = 0
        for kind, ident in refs:
            found: list = []
            if kind == "instance":
                found = [ed.node_for_instance(ident)]
            elif kind == "wire":
                route = ed.routes.get(ident)
                found = [ed.segments.get(s) for s in (route.segment_ids if route else [])]
                if not any(found):        # a jumper, or not routed: the connectors at its ends
                    row = db.fetchone("SELECT from_instance_id, to_instance_id FROM wire_connections "
                                      "WHERE id = ?", (ident,))
                    ends = (row["from_instance_id"], row["to_instance_id"]) if row else ()
                    found = [ed.node_for_instance(i) for i in dict.fromkeys(ends) if i]
            elif kind == "accessory":
                found = [ed.accessories.items.get(ident)]
            elif kind == "segment":
                found = [ed.segments.get(ident)]
            found = [f for f in found if f is not None]
            missing += not found
            items += [f for f in found if f not in items]
        ed.show_items(items)
        if not items:
            msg = "Not drawn on this harness sheet."
        elif len(refs) == 1 and refs[0][0] == "wire":
            route = ed.routes.get(refs[0][1])
            labels = " + ".join(it.segment.label for it in items if it in ed.segments.values())
            msg = (f"Wire runs through {labels}  —  {route.text if route.length_mm is not None else route.message}."
                   if route is not None and labels else "Wire shown at its connector (no segments).")
        else:
            msg = f"{len(items)} item{'s' if len(items) != 1 else ''} selected on the harness sheet."
            if missing:
                msg += f" {missing} not drawn here."
        self.statusBar().showMessage(msg, 8000)

    def _show_on_logical_sheet(self, refs: list, note: str = "") -> None:
        """Select the main placements and wires of refs on one logical sheet (the open one if it has any)."""
        from app.canvas.items.placement_item import PlacementItem
        from app.canvas.items.wire_item import WireItem
        from app.database.connection import db
        from app.database.instance_queries import get_placements_for_instance
        from app.database.wires import physical_wire_of
        targets: list[tuple[int, str, int]] = []      # (sheet id, "placement" | "wire", id)
        for kind, ident in refs:
            if kind == "instance":
                placements = get_placements_for_instance(ident)
                main = next((p for p in placements if p.is_main), placements[0] if placements else None)
                if main is not None:
                    targets.append((main.sheet_id, "placement", main.id))
            elif kind == "wire":
                parts = [c.id for c in physical_wire_of(ident)] or [ident]
                marks = ",".join("?" * len(parts))
                targets += [(r["sheet_id"], "wire", r["id"]) for r in db.fetchall(
                    f"SELECT ws.id, ws.sheet_id FROM wire_segments ws JOIN sheets s ON s.id = ws.sheet_id "
                    f"WHERE ws.connection_id IN ({marks}) AND s.sheet_type != 'harness' ORDER BY ws.id",
                    tuple(parts))]
        if not targets:
            instances = [i for k, i in refs if k == "instance"]
            if len(instances) == 1:
                self._navigate_to_instance(instances[0])   # only on a harness sheet, or not placed
            else:
                self.statusBar().showMessage(note + "not placed on a logical sheet."
                                             if note else "Not placed on a logical sheet.", 6000)
            return
        sheets = [t[0] for t in targets]
        sheet_id = self._preferred_sheet(sheets)
        if sheet_id != self._current_sheet_id:
            self._open_sheet(sheet_id)
        if self._scene is None or self._canvas is None:
            return
        placements = {i for sh, k, i in targets if sh == sheet_id and k == "placement"}
        segments = {i for sh, k, i in targets if sh == sheet_id and k == "wire"}
        self._scene.clearSelection()
        rect = None
        for it in self._scene.items():
            if ((isinstance(it, PlacementItem) and it.placement_id in placements)
                    or (isinstance(it, WireItem) and it.segment_id in segments)):
                it.setSelected(True)
                if isinstance(it, WireItem):
                    it.selected_leg = None        # the whole wire, not one leg
                    it.update()
                r = it.sceneBoundingRect()
                rect = r if rect is None else rect.united(r)
        if rect is not None:
            self._canvas.centerOn(rect.center())
        elsewhere = len({sh for sh in sheets if sh != sheet_id})
        self.statusBar().showMessage(
            note + ("selected on its logical sheet." if note else "Selected on this sheet.")
            + (f" Also on {elsewhere} other sheet{'s' if elsewhere != 1 else ''}." if elsewhere else ""), 8000)

    # ── AI access (Phase 10a, §149) ─────────────────────────────────────────

    def ai_show(self, names: list[str], sheet: str = "") -> dict:
        """
        The AI's show tool (§149, §151): items ("X16"), wire IDs ("W012") and
        nets ("Net CAN_H") selected and zoomed to on one sheet, opened if
        needed. `sheet`: a sheet's name or number, or "harness" for their
        harness sheet; without it the active sheet when they are drawn there
        (also a harness sheet), else their logical sheet. Not an edit; refused
        while the user is busy on the canvas or has a dialog open.
        """
        from PySide6.QtCore import QRectF
        from PySide6.QtWidgets import QApplication

        from app.ai_access.tools import ToolRefusal, _find_sheet, _wire_labels, require_project
        from app.database import harness_queries as hq
        from app.database.connection import db
        from app.database.wires import group_harness, physical_wire_of
        require_project()
        if self._scene is not None and self._scene.busy():
            raise ToolRefusal("The user is busy on the canvas (drawing or dragging) — try again in a moment.")
        if QApplication.activeModalWidget() is not None:
            raise ToolRefusal("The user has a dialog open in Dendrite — try again when it is closed.")
        by_label: dict[str, list[int]] = {}
        for cid, lbl in _wire_labels().items():
            by_label.setdefault(lbl.lower(), []).append(cid)
        sheets = {s["id"]: s for s in project.get_sheets()}
        found: dict[str, list[tuple[str, int]]] = {}       # name → its refs
        where: dict[str, set[int]] = {}                    # name → sheets it is drawn on (logical and harness)
        harness_of: dict[str, set[int]] = {}               # name → its harnesses
        not_found: list[str] = []
        for raw in names:
            name = (raw or "").strip()
            if not name:
                continue
            net = name[4:].strip() if name.lower().startswith("net ") else None
            item = None if net else (
                db.fetchone("SELECT id, harness_id FROM component_instances WHERE designation = ?", (name,))
                or db.fetchone("SELECT id, harness_id FROM component_instances WHERE lower(designation) = lower(?)",
                               (name,)))
            if item is not None:
                found[name] = [("instance", item["id"])]
                where[name] = {r["sheet_id"] for r in db.fetchall(
                    "SELECT sheet_id FROM placements WHERE instance_id = ? UNION "
                    "SELECT sheet_id FROM harness_nodes WHERE instance_id = ?", (item["id"], item["id"]))}
                harness_of[name] = {item["harness_id"]} - {None}
                continue
            cids = [] if net else by_label.get(name.lower(), [])
            if not cids:
                cids = [r["id"] for r in db.fetchall(
                    "SELECT wc.id FROM wire_connections wc JOIN nets n ON n.id = wc.net_id "
                    "WHERE lower(n.name) = lower(?)", (net or name,))]
            if not cids:
                not_found.append(name)
                continue
            found[name] = [("wire", c) for c in cids]
            marks = ",".join("?" * len(cids))
            on = {r["sheet_id"] for r in db.fetchall(
                f"SELECT DISTINCT ws.sheet_id FROM wire_segments ws JOIN sheets s ON s.id = ws.sheet_id "
                f"WHERE ws.connection_id IN ({marks}) AND s.sheet_type != 'harness'", tuple(cids))}
            hids: set[int] = set()
            for c in cids:
                hid = group_harness(physical_wire_of(c))
                if hid is not None:
                    hids.add(hid)
                    hs = hq.harness_sheet_id(hid)
                    # routed there, or its connectors are (the Project Navigator's rule)
                    if hs is not None and hs not in on and self._drawn_on_harness_sheet(hs, hid, [("wire", c)]):
                        on.add(hs)
            where[name], harness_of[name] = on, hids
        if not found:
            raise ToolRefusal("Nothing to show: " + ", ".join(not_found or ["no names given"])
                              + " not found (designations, wire IDs, or 'Net <name>').")

        # Which sheet: the one asked for, else the active one if they are drawn there, else their logical sheet.
        target: int | None = None
        want = (sheet or "").strip().lower()
        if want in ("harness", "harness sheet", "the harness sheet"):
            in_harnesses = sorted({h for n in found for h in harness_of.get(n, set())})
            hsheets = [s for s in (hq.harness_sheet_id(h) for h in in_harnesses) if s is not None]
            if not hsheets:
                raise ToolRefusal("No harness sheet to show them on: " + (
                    "their harness has no harness sheet." if in_harnesses else "they are in no harness."))
            target = next((s for s in hsheets if any(s in where[n] for n in found)), hsheets[0])
        elif want:
            target = _find_sheet(sheet)["id"]
        elif self._current_sheet_id is not None and any(self._current_sheet_id in w for w in where.values()):
            target = self._current_sheet_id
        refs = [r for n in found for r in found[n]]
        self.raise_()
        self.activateWindow()
        if target is not None and sheets.get(target, {}).get("sheet_type") == "harness":
            self._show_on_harness_sheet(target, refs)
        else:
            if target is not None and target != self._current_sheet_id:
                self._open_sheet(target)
            self._show_on_logical_sheet(refs)
        if self._scene is not None and self._canvas is not None:
            rect = None
            for it in self._scene.selectedItems():
                r = it.sceneBoundingRect()
                rect = r if rect is None else rect.united(r)
            if rect is not None:
                # zoom to them, but not closer than about a 160 × 100 mm view
                c = rect.center()
                w, h = max(rect.width() + 20, 160.0), max(rect.height() + 20, 100.0)
                self._canvas.fitInView(QRectF(c.x() - w / 2, c.y() - h / 2, w, h),
                                       Qt.AspectRatioMode.KeepAspectRatio)
                self._canvas._clamp_zoom()
                self._canvas.zoom_changed.emit(self._canvas.current_scale())
        here = self._current_sheet_id
        out: dict = {"sheet": sheets.get(here or 0, {}).get("name", ""), "shown": [], "not_drawn": [],
                     "not_found": not_found}
        also: dict[str, list[str]] = {}
        for name, on in where.items():
            out["shown" if here in on else "not_drawn"].append(name)
            others = sorted(sheets[s]["name"] for s in on if s != here and s in sheets)
            if others:
                also[name] = others
        if also:
            out["also_on"] = also
        for key in ("not_drawn", "not_found"):
            if not out[key]:
                del out[key]
        self.statusBar().showMessage(f"Shown for Claude Code: {', '.join(out['shown']) or '—'}.", 8000)
        return out

    def ai_edit(self, title: str, changes: list, library_add: bool = True, library_change: bool = False) -> dict:
        """
        The AI's edit tool (§152): one change set — the changes in order, all
        or nothing — as one undo step "Claude Code #n: <title>", listed in the
        Claude Code Changes panel. A refused change takes back the ones before
        it; the answer says which and why. Afterwards the rule check's new
        findings (and the totals) go back to the AI.
        """
        import time

        from PySide6.QtWidgets import QApplication

        from app.ai_access.tools import ToolRefusal, require_project, run_drc
        from app.database import operations as ops
        from app.windows import ai_drawing
        from app.windows.panels.ai_changes_panel import ChangeSet
        require_project()
        if (self._scene is not None and self._scene.busy()) or self._carry is not None:
            raise ToolRefusal("The user is busy on the canvas (drawing or dragging) — try again in a moment.")
        if QApplication.activeModalWidget() is not None:
            raise ToolRefusal("The user has a dialog open in Dendrite — try again when it is closed.")
        if not isinstance(changes, list) or not changes:
            raise ToolRefusal("No changes given: changes is a list of {\"op\": …} objects.")
        title = (title or "").strip() or "Changes"

        def key(f: dict) -> tuple:
            return f["sheet"], f["rule"], f["message"]
        from collections import Counter
        old_findings = run_drc()["findings"]
        before = {key(f) for f in old_findings}
        before_count = Counter((f["sheet"], f["rule"]) for f in old_findings)
        was_dirty = project.is_dirty
        undo.mark()                                    # the user's last action is its own step
        number = getattr(self, "_ai_counter", 0) + 1
        name = f"Claude Code #{number}: {title}"
        made: list = []
        try:
            placed: dict[int, str] = {}                # change number → the item it placed ($1, §153)
            ops.LIBRARY.start(library_add, library_change)   # what it may do to the library (§155)
            with undo.step(name):
                for i, change in enumerate(changes, 1):
                    op = change.get("op", "?") if isinstance(change, dict) else "?"
                    try:
                        change = ai_drawing.resolve_placed(change, placed, i)
                        result = ai_drawing.apply(self, change)  # drawing here, the rest in operations
                        made += result
                        if op == "place_item" and result and result[0].show:
                            placed[i] = result[0].show[0]
                    except ops.OperationRefused as exc:
                        raise ToolRefusal(f"Change {i} ({op}) refused: {exc} Nothing was changed.") from None
                    except Exception as exc:               # a fault in Dendrite: nothing is kept
                        import logging
                        logging.getLogger(__name__).exception("AI change %s failed", op)
                        raise ToolRefusal(f"Change {i} ({op}) failed in Dendrite: {type(exc).__name__}: {exc}. "
                                          "Nothing was changed.") from None
                if made:
                    undo.describe(made[0].text + (f" +{len(made) - 1}" if len(made) > 1 else ""))
        except ToolRefusal:
            ops.LIBRARY.end()
            undo.discard_pending()
            if not was_dirty:
                project.mark_saved()
            self._redraw_from_project()
            self.statusBar().showMessage(f"Claude Code's change set “{title}” was refused — nothing changed.", 8000)
            raise
        ops.LIBRARY.end()
        undo.mark()
        kept = undo.undo_name == name
        self._redraw_from_project()
        drc = run_drc()
        after_count = Counter((f["sheet"], f["rule"]) for f in drc["findings"])
        unseen = [f for f in drc["findings"] if key(f) not in before]
        # New: more findings of that rule on that sheet than before. Otherwise an old one reads
        # differently now (a list of names with a renamed item in it) — counted, not listed.
        new = [f for f in unseen if after_count[(f["sheet"], f["rule"])] > before_count[(f["sheet"], f["rule"])]]
        answer: dict = {"title": title, "changes": [c.text for c in made] or ["nothing changed"],
                        "drc": {"errors": drc["errors"], "warnings": drc["warnings"], "new_findings": new,
                                "reworded_findings": len(unseen) - len(new)}}
        if kept:
            self._ai_counter = number
            self._ai_changes_panel.add(ChangeSet(number, name, title, time.time(), made, new))
            self._ai_changes_dock.show()
            self._ai_changes_dock.raise_()
            answer["undo"] = f"One step in Dendrite's history: \"{name}\" (Edit → Undo, or the Claude Code Changes panel)."
            self.statusBar().showMessage(f"Claude Code: {title} — {len(made)} change{'s' if len(made) != 1 else ''}"
                                         + (f", {len(new)} new rule-check finding{'s' if len(new) != 1 else ''}"
                                            if new else "") + ".", 10000)
        return answer

    def _show_ai_change(self, names: list) -> None:
        """Double-click a line in the Claude Code Changes panel: show what it added or changed (§153)."""
        from app.ai_access.tools import ToolRefusal
        try:
            self.ai_show(list(names))
        except ToolRefusal as exc:
            self.statusBar().showMessage(str(exc), 8000)

    def start_ai_access(self) -> None:
        """At start-up (main.py, not in tests): the MCP server, if it is switched on (§149)."""
        self._ai_access().start_if_enabled()

    def _ai_access(self):
        if getattr(self, "_ai_server", None) is None:
            from app.ai_access.server import AiAccessServer
            self._ai_server = AiAccessServer(self)
            self._ai_server.changed.connect(self._update_ai_status)
        return self._ai_server

    def _update_ai_status(self) -> None:
        srv = getattr(self, "_ai_server", None)
        label = getattr(self, "_status_ai", None)
        if label is None:
            return
        if srv is None or not (srv.running or srv.error):
            label.setVisible(False)
            return
        label.setVisible(True)
        if srv.error:
            label.setText("AI access: off")
            label.setToolTip(f"Claude Code cannot connect: {srv.error}. Tools → Connect Claude Code…")
        elif srv.connected:
            label.setText("Claude Code connected")
            label.setToolTip("Claude Code read the project in the last 10 minutes. Tools → Connect Claude Code… "
                             "lists what it read.")
        else:
            label.setText("AI access on")
            label.setToolTip("Claude Code can read the open project (this computer only, with the key). "
                             "Tools → Connect Claude Code…")

    def _connect_claude_code(self) -> None:
        from app.windows.dialogs.ai_access_dialog import AiAccessDialog
        dlg = getattr(self, "_ai_dialog", None)
        if dlg is None or not dlg.isVisible():
            dlg = self._ai_dialog = AiAccessDialog(self._ai_access(), self)
        dlg.show()                    # not modal: show() is not refused while it is open
        dlg.raise_()
        dlg.activateWindow()

    def _navigate_to_instance(self, instance_id: int) -> None:
        """
        Double-click an instance row in the Device Tree → jump to its main
        placement (the logical sheet) and centre on it, whichever sheet is
        open. Its other placements — harness sheet nodes, further logical
        placements — are its child rows, each jumping to its own sheet
        (_navigate_to_placement). An instance only on a harness sheet goes
        there.
        """
        from app.database.instance_queries import get_placements_for_instance
        placements = get_placements_for_instance(instance_id)
        if not placements:
            from app.database.instance_queries import get_child_placements
            nodes = get_child_placements().get(instance_id, [])
            if nodes:
                self._navigate_to_placement(nodes[0]["kind"], nodes[0]["id"], nodes[0]["sheet_id"])
                return
            QMessageBox.information(self, "Navigate",
                "This item has no instances on any sheet yet.")
            return

        # Prefer the main placement
        main = next((p for p in placements if p.is_main), placements[0])

        if main.sheet_id != self._current_sheet_id:
            self._open_sheet(main.sheet_id)

        # Centre canvas on the placement
        if self._canvas and self._scene:
            from PySide6.QtCore import QPointF
            self._canvas.centerOn(QPointF(main.x_mm, main.y_mm))
            # Highlight — find and select the item
            for item in self._scene.items():
                from app.canvas.items.placement_item import PlacementItem
                if isinstance(item, PlacementItem) and item.placement_id == main.id:
                    self._scene.clearSelection()
                    item.setSelected(True)
                    break
        self._echo_found([("instance", instance_id)])

    def _on_instance_updated(self, instance_id: int) -> None:
        """Properties panel applied changes → refresh device tree."""
        undo.name_step("Edit Properties")
        if self._device_tree_panel:
            self._device_tree_panel.reload()
        if self._harness_editor is not None:
            self._harness_editor.refresh()   # its wires may have joined or left the harness
        elif self._scene:   # a connector changing harness can make wires cross harnesses
            from app.canvas import cable_display
            from app.canvas.items.placement_item import PlacementItem
            from app.canvas.wire_links import refresh_label_displays, refresh_wire_conflicts
            from app.database.instance_queries import get_placements_for_sheet
            # A new designation shows on the sheet at once — the item's and its parts' (A10-X1).
            fresh = {pl.id: pl for pl in get_placements_for_sheet(self._current_sheet_id or 0)}
            for it in self._scene.items():
                if isinstance(it, PlacementItem):
                    pl = fresh.get(it.placement_id)
                    if pl is not None and pl.designation != it.placement_data.designation:
                        it.update_placement(pl)
                    elif pl is not None and pl.pin_text != it.placement_data.pin_text:
                        it.update_placement(pl)               # a test contact's pin shown or changed (§176)
                    elif pl is not None:
                        it.set_value(pl.value, pl.rating)     # its value typed in Properties (§175)
            refresh_label_displays(self._scene)
            cable_display.refresh(self._scene)
            refresh_wire_conflicts(self._scene)

    # ─────────────────────────────────────────────────────────────────────────
    # TOOL MODE HELPERS
    # ─────────────────────────────────────────────────────────────────────────

    def _set_scene_mode(self, mode: SceneMode) -> None:
        if self._scene:
            self._scene.set_mode(mode)

    def _build_tool_strip(self) -> None:
        """The tool strip under the title bar (§178), shown unless hidden in View."""
        from app.utils.settings import app_settings
        from app.windows.tool_strip import ToolStrip
        self._tool_strip = ToolStrip(self, lambda: (self._logical_draw_acts, self._harness_draw_acts,
                                                    self._select_act),
                                     markup=lambda: (list(self._markup_acts.values()), self._markup_colour_menu))
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._tool_strip)
        shown = app_settings("ToolStrip").value("shown", True)
        shown = shown not in (False, "false", "0", 0)
        self._tool_strip.setVisible(shown)
        self._strip_act.blockSignals(True)
        self._strip_act.setChecked(shown)
        self._strip_act.blockSignals(False)
        self._tool_strip.visibilityChanged.connect(self._strip_act.setChecked)

    def _show_tool_strip(self, on: bool) -> None:
        from app.utils.settings import app_settings
        self._tool_strip.setVisible(on)
        app_settings("ToolStrip").setValue("shown", on)

    def _on_mode_changed(self, mode: SceneMode) -> None:
        strip = getattr(self, "_tool_strip", None)
        if strip is not None:
            if mode == SceneMode.MARKUP and self._scene is not None:
                strip.tool_pressed(self._markup_acts.get(self._scene.markups.kind))
            else:
                strip.tool_pressed(self._mode_acts.get(mode))
        labels = {
            SceneMode.SELECT: "",
            SceneMode.WIRE:  "WIRE  (click · double-click to finish · Shift: straight to a grid point · Shift+Option: 5° steps · Tab toggle H/V · Esc cancel)",
            SceneMode.LABEL: "NET LABEL  (click to place · Esc cancel)",
            SceneMode.PORT:  "SHEET PORT  (click to place · Esc cancel)",
            SceneMode.KNIFE: "SPLIT WIRES  (drag a line across wires: each is split where it crosses · Esc done)",
            SceneMode.PLACE: "PLACE  (click to drop component · Esc cancel)",
            SceneMode.WIRE_TYPE: (
                f"WIRE TYPE {getattr(self._scene, 'wire_type_name', '')}  "
                "(click wires to apply · Esc done)"
            ),
            SceneMode.SEGMENT: "SEGMENT  (click node to node · empty canvas adds a breakout · Esc ends)",
            SceneMode.BREAKOUT: "BREAKOUT POINT  (click to place · on a segment splits it · Esc done)",
            SceneMode.NODE_PLACE: "PLACE CONNECTOR  (click to drop · Esc cancel)",
            SceneMode.SPLICE: "PLACE SPLICE  (click the segment it sits on · Esc cancel)",
            SceneMode.MARKUP: (
                "TEXT  (click where it goes and type · Enter new line · click elsewhere or Esc to finish)"
                if self._scene is not None and self._scene.markups.kind == "text" else
                f"{self._markup_acts[self._scene.markups.kind].text().upper() if self._scene else 'MARKUP'}  "
                "(drag it out · Shift: 45° / square / circle · Esc done)"),
        }
        if mode != SceneMode.PLACE:
            self._placing_instance_id = None   # place cancelled or finished
        txt = labels.get(mode, "")
        self._status_mode.setText(txt)
        self._status_mode.setVisible(bool(txt))

    # ─────────────────────────────────────────────────────────────────────────
    # DRC
    # ─────────────────────────────────────────────────────────────────────────

    def _run_drc(self) -> None:
        if not self._current_sheet_id:
            return
        from app.database.net_queries import run_basic_drc
        violations = run_basic_drc(self._current_sheet_id)
        if not violations:
            QMessageBox.information(self, "Design Rule Check", "No violations found.")
        else:
            lines = [f"[{v.severity.upper()}] {v.message}" for v in violations]
            QMessageBox.warning(
                self, "Design Rule Check",
                f"{len(violations)} violation(s):\n\n" + "\n".join(lines)
            )

    # ─────────────────────────────────────────────────────────────────────────
    # STATUS BAR
    # ─────────────────────────────────────────────────────────────────────────

    def _on_cursor_moved(self, x_mm: float, y_mm: float) -> None:
        self._status_cursor.setText(f"X: {x_mm:,.1f}  Y: {y_mm:,.1f} mm")

    def _on_zoom_changed(self, scale: float) -> None:
        self._status_zoom.setText(f"Zoom: {scale:.3f} px/mm")

    # ─────────────────────────────────────────────────────────────────────────
    # VIEW ACTIONS
    # ─────────────────────────────────────────────────────────────────────────

    def _fit_page(self) -> None:
        if self._canvas:
            self._canvas.fit_page()

    def _toggle_grid(self) -> None:
        if self._scene:
            self._scene.set_show_grid(not self._scene.show_grid)

    def _open_database_editor(self) -> None:
        from app.windows.database_editor import DatabaseEditorWindow
        if not hasattr(self, "_db_editor") or not self._db_editor.isVisible():
            self._db_editor = DatabaseEditorWindow(self)
        self._db_editor.show()
        self._db_editor.raise_()
        self._db_editor.activateWindow()

    def _open_project_navigator(self) -> None:
        from app.windows.project_navigator import ProjectNavigatorWindow
        if not hasattr(self, "_navigator") or not self._navigator.isVisible():
            self._navigator = ProjectNavigatorWindow(self)
        self._navigator.show()
        self._navigator.raise_()
        self._navigator.activateWindow()
