# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Database Editor Window.
Tabs: Components (browser + detail), Terminal Groups, Module Library, Symbol
Layouts (§174). At the right of the tab row: New Device…, Symbols…, Import… and
Export… (the component seed library, seeds/*.json); the Library menu holds the
same, for those who look there.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMessageBox, QSplitter, QStyle,
    QStyleOptionTab, QStylePainter, QTabBar, QTabWidget, QWidget,
)

from app.utils.settings import app_settings
from app.database.undo import named
from app.models.project import project
from app.utils.constants import APP_NAME
from app.windows.panels.component_browser_panel import ComponentBrowserPanel
from app.windows.panels.component_detail_panel import ComponentDetailPanel
from app.windows.panels.symbol_layouts_panel import SymbolLayoutsPanel
from app.windows.panels.terminal_group_panel import TerminalGroupPanel


class ActionTabBar(QTabBar):
    """
    Buttons drawn as tabs, so they look exactly like the tabs beside them in
    any style (§174): a click runs the button's action (`clicked(index)`);
    no tab is ever shown chosen.
    """

    clicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setDrawBase(False)
        self.setExpanding(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._pressed = -1

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = self.tabAt(event.position().toPoint())
            self.update()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        index, self._pressed = self._pressed, -1
        self.update()
        if index >= 0 and self.tabAt(event.position().toPoint()) == index:
            self.clicked.emit(index)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        event.accept()

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QStylePainter(self)
        for i in range(self.count()):
            opt = QStyleOptionTab()
            self.initStyleOption(opt, i)
            opt.state &= ~QStyle.StateFlag.State_Selected
            opt.state &= ~QStyle.StateFlag.State_HasFocus
            if i == self._pressed:
                opt.state |= QStyle.StateFlag.State_Sunken
            painter.drawControl(QStyle.ControlElement.CE_TabBarTab, opt)


class DatabaseEditorWindow(QMainWindow):
    """Separate window for creating and editing all database components."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — Database Editor")
        self.setMinimumSize(960, 640)

        self._build_ui()
        self._build_menus()
        self._restore_state()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self._tabs = QTabWidget()

        # ── Tab 1: Component Browser + Detail ─────────────────────────────────
        self._browser   = ComponentBrowserPanel()
        self._detail    = ComponentDetailPanel()

        comp_splitter = QSplitter(Qt.Orientation.Horizontal)
        comp_splitter.addWidget(self._browser)
        comp_splitter.addWidget(self._detail)
        comp_splitter.setStretchFactor(0, 0)
        comp_splitter.setStretchFactor(1, 1)
        comp_splitter.setSizes([260, 680])

        self._tabs.addTab(comp_splitter, "Components")

        # ── Tab 2: Terminal Groups ─────────────────────────────────────────────
        self._tg_panel = TerminalGroupPanel()
        self._tabs.addTab(self._tg_panel, "Terminal Groups")

        # ── Tab 3: Module Library (Phase 11 stub) ─────────────────────────────
        mod_stub = QLabel(
            "<h3>Module Library</h3>"
            "<p>Browse, preview, and import <code>.emod</code> module files.</p>"
            "<p><i>Available from Phase 11.</i></p>"
        )
        mod_stub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mod_stub.setTextFormat(Qt.TextFormat.RichText)
        self._tabs.addTab(mod_stub, "Module Library")

        # ── Tab 4: Symbol Layouts (§129; a window of its own before §174) ─────
        self._layouts = SymbolLayoutsPanel()
        self._layouts.layouts_changed.connect(self._on_layouts_changed)
        self._tabs.addTab(self._layouts, "Symbol Layouts")
        self._tabs.currentChanged.connect(self._on_tab_changed)

        # ── What the Library menu holds, at the right of the tab row (§174) ──
        corner = ActionTabBar()
        self._corner_buttons: dict[str, int] = {}
        actions = []
        for title, tip, slot in (
                ("New Device…", "Make a device step by step: general, pins, built-in connectors, attached "
                                "cables, views, symbol", self._new_device),
                ("Symbols…", "Drawn symbols for devices: relays, fuses, switches …", self._symbols),
                ("Import…", "Import a component library (seed file, .json) into this project",
                 self._import_library),
                ("Export…", "Export this project's components as a library (seed file, .json)",
                 self._export_library)):
            index = corner.addTab(title)
            corner.setTabToolTip(index, tip)
            self._corner_buttons[title] = index
            actions.append(slot)
        corner.clicked.connect(lambda i: actions[i]())
        self._corner = corner
        holder = QWidget()                     # a margin, so the last one is not cut by the window's edge
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 8, 0)
        row.addWidget(corner)
        self._tabs.setCornerWidget(holder, Qt.Corner.TopRightCorner)

        self.setCentralWidget(self._tabs)

        # ── Wire up signals ───────────────────────────────────────────────────
        self._browser.component_selected.connect(self._on_component_selected)
        self._browser.component_add.connect(self._on_component_add)
        self._browser.component_deleted.connect(self._on_component_deleted)
        self._browser.place_requested.connect(self._on_place_requested)

        self._detail.edit_requested.connect(self._on_component_edit)
        self._detail.pin_table_requested.connect(self._on_pin_table)
        self._detail.views_requested.connect(self._on_views_action)
        self._detail.symbol_requested.connect(self._on_symbol_action)
        self._detail.layout_changed.connect(lambda _cid: self._on_layouts_changed())

    def _build_menus(self) -> None:
        lib_menu = self.menuBar().addMenu("&Library")

        import_act = QAction("Import Library…", self)
        import_act.triggered.connect(self._import_library)
        lib_menu.addAction(import_act)

        export_act = QAction("Export Library…", self)
        export_act.triggered.connect(self._export_library)
        lib_menu.addAction(export_act)

        lib_menu.addSeparator()
        device_act = QAction("New Device…", self)
        device_act.setToolTip("Make a device step by step: general, pins, built-in connectors, attached cables, "
                              "views, symbol (design log §163)")
        device_act.triggered.connect(self._new_device)
        lib_menu.addAction(device_act)
        layouts_act = QAction("Symbol Layouts…", self)
        layouts_act.triggered.connect(self._symbol_layouts)
        lib_menu.addAction(layouts_act)
        symbols_act = QAction("Symbols…", self)
        symbols_act.setToolTip("Drawn symbols for devices: relays, fuses, switches … (design log §163)")
        symbols_act.triggered.connect(self._symbols)
        lib_menu.addAction(symbols_act)

    # ── Symbol layouts (design log §129, §174) ───────────────────────────────

    def _symbol_layouts(self) -> None:
        """Library → Symbol Layouts…: the tab."""
        self._tabs.setCurrentWidget(self._layouts)

    def _on_tab_changed(self, _index: int) -> None:
        if self._tabs.currentWidget() is self._layouts and project.is_open:     # counts may have changed
            self._layouts.reload()

    def _on_layouts_changed(self) -> None:
        """A layout or a component's choice changed: the open sheets draw with it right away."""
        self._detail.refresh()
        main = self._main_window()
        if main:
            main.refresh_current_sheet()

    def reload_all(self) -> None:
        """After undo / redo: the library list and the open component are read again."""
        self._browser.reload()
        self._detail.refresh()
        if self._layouts.loaded and project.is_open:
            self._layouts.reload()

    # ── Library import / export ───────────────────────────────────────────────

    @named("Import Library")
    def _import_library(self) -> None:
        if not project.is_open:
            self._show_no_project_message()
            return
        from app.utils.seed_importer import (
            DEFAULT_SEED_PATH, SeedFormatError, import_seed_file,
        )
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Component Library", str(DEFAULT_SEED_PATH),
            "Seed library (*.json)",
        )
        if not path:
            return
        try:
            result = import_seed_file(Path(path))
        except SeedFormatError as e:
            QMessageBox.warning(self, "Import Library", f"Nothing was imported.\n\n{e}")
            return
        self._browser.reload()
        main = self._main_window()
        if main and main._device_tree_panel:
            main._device_tree_panel.reload()   # new sections / harnesses
        QMessageBox.information(self, "Import Library", result.summary())

    def _export_library(self) -> None:
        if not project.is_open:
            self._show_no_project_message()
            return
        from app.utils.installed import save_folder
        from app.utils.seed_importer import export_to_seed_file
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Component Library",
            str(save_folder() / "exported.json"),
            "Seed library (*.json)",
        )
        if not path:
            return
        try:
            count = export_to_seed_file(Path(path))
        except ValueError as e:
            QMessageBox.warning(self, "Export Library", str(e))
            return
        QMessageBox.information(
            self, "Export Library", f"Exported {count} components to\n{path}"
        )

    # ── Show / activation ─────────────────────────────────────────────────────

    def _main_window(self):
        """The owning MainWindow, found via the parent chain."""
        from app.windows.main_window import MainWindow
        p = self.parent()
        while p:
            if isinstance(p, MainWindow):
                return p
            p = p.parent() if hasattr(p, 'parent') else None
        return None

    def _on_place_requested(self, component_id: int) -> None:
        """User clicked 'Place on Sheet' in the component browser."""
        main = self._main_window()
        if main:
            main.start_place_component(component_id)
            self.hide()   # close DB editor so canvas is accessible

    # ── Coming back to the front (hand-test request, 2026-11-24) ─────────────
    # On a Mac, closing a window the editor opened (Edit…, Pin Table, Parts,
    # Symbols, a file box …) brought the main window to the front and left the
    # editor behind it. Every dialog of the editor that closes hands the front
    # back to the editor.

    def _owns(self, widget) -> bool:
        w = widget.parentWidget() if widget is not None else None
        while w is not None:
            if w is self:
                return True
            w = w.parentWidget()
        return False

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # type: ignore[override]
        if event.type() == QEvent.Type.Hide:
            from PySide6.QtWidgets import QDialog
            if isinstance(obj, QDialog) and self._owns(obj):
                QTimer.singleShot(0, self.come_back)
        return False

    def come_back(self) -> None:
        """The editor to the front again, with the focus (after a window of its own closed)."""
        if self.isVisible():
            self.raise_()
            self.activateWindow()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None and not getattr(self, "_watching", False):
            app.installEventFilter(self)
            self._watching = True
        if project.is_open:
            self._browser.reload()
            if self._tabs.currentWidget() is self._layouts:
                self._layouts.reload()
        else:
            self._show_no_project_message()

    def _show_no_project_message(self) -> None:
        QMessageBox.information(
            self,
            "No Project Open",
            "Open or create a project first, then use the Database Editor\n"
            "to add components to it.",
        )

    # ── Browser signals ───────────────────────────────────────────────────────

    def _on_component_selected(self, component_id: int) -> None:
        self._detail.show_component(component_id)
        main = self._main_window()
        if main:
            main.show_model_of_component(component_id)     # the 3D Model panel follows (§163)

    @named("Add Component")
    def _on_component_add(self, component_type: str, sub_type) -> None:
        if not project.is_open:
            self._show_no_project_message()
            return

        from app.models.component import Component, default_attributes
        from app.windows.dialogs.component_dialog import ComponentDialog

        # Pre-select the right type if triggered from category right-click
        comp = Component()
        if component_type:
            comp.component_type = component_type
            comp.sub_type       = sub_type
            comp.attributes     = default_attributes(component_type, sub_type)

        dlg = ComponentDialog(self, component=None)

        # Pre-select type in combo if we know it
        if component_type:
            for i in range(dlg._type_combo.count()):
                if dlg._type_combo.itemData(i) == (component_type, sub_type):
                    dlg._type_combo.setCurrentIndex(i)
                    break

        if dlg.exec() == ComponentDialog.DialogCode.Accepted:
            self._browser.add_component(dlg.component)
            self._browser.select_component(dlg.component.id)
            self._detail.show_component(dlg.component.id)

    @named("Delete Component")
    def _on_component_deleted(self, component_id: int) -> None:
        # Detail panel will show nothing after deletion
        # (component_deleted emitted after tree removal, detail just clears)
        self._detail._show_empty()

    # ── Detail signals ────────────────────────────────────────────────────────

    @named("Edit Component")
    def _on_component_edit(self, component_id: int) -> None:
        from app.database.component_queries import get_component
        from app.windows.dialogs.component_dialog import ComponentDialog

        comp = get_component(component_id)
        if not comp:
            return
        dlg = ComponentDialog(self, component=comp)
        if dlg.exec() == ComponentDialog.DialogCode.Accepted:
            self._browser.refresh_component(dlg.component)
            self._detail.show_component(component_id)
            main = self._main_window()
            if main:                 # what the sheet shows may follow the part (pin names §172, gender §171)
                main.refresh_current_sheet()

    @named("Pin Table")
    def _on_pin_table(self, component_id: int) -> None:
        from app.database.component_queries import get_component
        from app.windows.dialogs.pin_table_dialog import PinTableDialog

        comp = get_component(component_id)
        if not comp:
            return
        dlg = PinTableDialog(component_id, comp.name, self)
        if dlg.exec() == PinTableDialog.DialogCode.Accepted:
            self._detail.refresh()
            main = self._main_window()
            if main:
                main.refresh_current_sheet()   # pins may have moved or gone

    # ── The guided New Device flow (Phase 11e part 2b, design log §163) ─────

    def _new_device(self) -> None:
        if not project.is_open:
            self._show_no_project_message()
            return
        from app.database.undo import undo
        from app.windows.dialogs.new_device_dialog import NewDeviceDialog
        dlg = NewDeviceDialog(self)
        with undo.step("New Device"):               # everything made in the flow: one undo step
            dlg.exec()
        self.reload_all()
        if dlg.component_id is not None:
            self._browser.select_component(dlg.component_id)
            self._detail.show_component(dlg.component_id)
            main = self._main_window()
            if main:
                main.refresh_current_sheet()

    # ── Drawn symbols (Phase 11e part 2, design log §163) ───────────────────

    def _symbols(self) -> None:
        if not project.is_open:
            self._show_no_project_message()
            return
        from app.windows.dialogs.symbols_dialog import SymbolsDialog
        dlg = SymbolsDialog(self)
        dlg.symbols_changed.connect(self._on_layouts_changed)
        dlg.exec()
        self._on_layouts_changed()

    def _on_symbol_action(self, component_id: int, action: str) -> None:
        from app.database import drawn_symbols as ds
        from app.database.component_queries import get_component
        comp = get_component(component_id)
        if comp is None:
            return
        if action == "choose":
            self._choose_symbol(comp, self._detail.chosen_symbol_id())
        elif action == "pins":
            sym = ds.symbol_of(comp.id)
            if sym is not None:
                self._choose_symbol(comp, sym.id, ask_pins=True)
        elif action == "edit":
            self._edit_part_symbol(comp)
        elif action == "draw":
            self._draw_part_symbol(comp)

    def _choose_symbol(self, comp, symbol_id: int | None, ask_pins: bool = False) -> None:
        """Box or a drawn symbol for a device; where names differ, the Symbol Pins table is asked."""
        from app.database import drawn_symbols as ds
        from app.database.undo import undo
        from app.windows.dialogs.symbols_dialog import SymbolPinsDialog
        mapping: dict[str, str] = {}
        if symbol_id is not None:
            sym = ds.get(symbol_id)
            if sym is None:
                return
            same = ds.symbol_of(comp.id)
            mapping = ds.pin_map(comp.id) if same is not None and same.id == symbol_id else {}
            needs = ds.part_needs(comp.id)
            found = ds.problems(comp.id, sym.data, mapping)
            pins_missing = any(p.startswith("Pin") for p in found)
            if ask_pins or (pins_missing and len(sym.data["pins"]) >= len(needs.pins)):
                dlg = SymbolPinsDialog(comp.name, sym.name, sym.data, needs.pins, mapping, self)
                if dlg.exec() != SymbolPinsDialog.DialogCode.Accepted:
                    self._detail.refresh()
                    return
                mapping = dlg.mapping()
        try:
            with undo.step("Choose Symbol"):
                ds.use(comp.id, symbol_id, mapping)
        except ds.SymbolRefused as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            self._detail.refresh()
            return
        self._on_layouts_changed()

    def _edit_part_symbol(self, comp) -> None:
        from app.database import drawn_symbols as ds
        from app.database.undo import undo
        from app.windows.symbol_editor import SymbolEditor
        sym = ds.symbol_of(comp.id)
        if sym is None:
            return
        others = [n for n in ds.users(sym.id) if n != comp.name]
        if others and QMessageBox.question(
                self, APP_NAME, f'"{sym.name}" is also used by {", ".join(others[:6])}'
                f'{" …" if len(others) > 6 else ""}. A change shows on all of them. Go on?\n\n'
                "(Library → Symbols… → Duplicate makes a copy for this part alone.)"
        ) != QMessageBox.StandardButton.Yes:
            return
        editor = SymbolEditor(sym.data, sym.name, ds.part_needs(comp.id), comp.name, self)
        if editor.exec() != SymbolEditor.DialogCode.Accepted:
            return
        try:
            with undo.step("Edit Symbol"):
                ds.save(sym.id, editor.result_data())
        except ds.SymbolRefused as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        lost = ds.misfits(sym.id)
        if lost:
            QMessageBox.information(self, APP_NAME, f"{', '.join(lost)}: the symbol is not complete for "
                                    "it — the box is drawn until it is.")
        self._on_layouts_changed()

    def _draw_part_symbol(self, comp) -> None:
        """A new symbol for this part, starting from a box with its pins and built-in connectors."""
        from app.database import drawn_symbols as ds
        from app.database.undo import undo
        from app.windows.symbol_editor import SymbolEditor
        name, ok = QInputDialog.getText(self, APP_NAME, "Name of the new symbol:", text=comp.name)
        name = name.strip()
        if not ok or not name:
            return
        if ds.by_name(name) is not None:
            QMessageBox.warning(self, APP_NAME, f'There is a symbol called "{name}" already.')
            return
        editor = SymbolEditor(ds.box_like(comp.id), name, ds.part_needs(comp.id), comp.name, self)
        if editor.exec() != SymbolEditor.DialogCode.Accepted:
            return
        try:
            with undo.step("Draw Symbol"):
                sym = ds.create(name, editor.result_data())
                if not ds.problems(comp.id, sym.data):
                    ds.use(comp.id, sym.id)
        except ds.SymbolRefused as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        if ds.symbol_of(comp.id) is None or ds.symbol_of(comp.id).id != sym.id:   # type: ignore[union-attr]
            QMessageBox.information(self, APP_NAME, f'"{name}" is saved but not complete for {comp.name} yet: '
                                    "it keeps its box. Choose the symbol once it is complete.")
        self._on_layouts_changed()

    # ── Views from STEP models (Phase 11e, design log §163) ─────────────────

    def _on_views_action(self, component_id: int, action: str) -> None:
        from app.database.component_queries import get_component
        comp = get_component(component_id)
        if comp is None:
            return
        if action == "import":
            self._import_views(comp)
        elif action == "edit":
            self._edit_view(comp)
        elif action == "rename":
            self._rename_view(comp)
        elif action == "delete":
            self._delete_view(comp)
        elif action == "copy":
            self._copy_views(comp)

    def _views_changed(self) -> None:
        self._detail.refresh()
        main = self._main_window()
        if main:
            main.refresh_current_sheet()
            main.refresh_model_panel()

    def _import_views(self, comp) -> None:
        from app.database import part_views as pv
        from app.windows.dialogs.step_import_dialog import StepImportDialog
        if pv.has_views(comp.id) and QMessageBox.question(
                self, APP_NAME, f"{comp.name} has views already. Importing a STEP model replaces its views "
                "and its 3D model. Go on?") != QMessageBox.StandardButton.Yes:
            return
        path, _ = QFileDialog.getOpenFileName(self, f"Import Views from STEP — {comp.name}", "",
                                              "STEP models (*.stp *.step *.STP *.STEP)")
        if not path:
            return
        dlg = StepImportDialog(comp.name, comp.component_type, path, self)
        if dlg.exec() != StepImportDialog.DialogCode.Accepted:
            return
        self._store_views(comp, dlg.result_data(), dlg.choices())

    @named("Import Views")
    def _store_views(self, comp, result: dict, choices: dict) -> None:
        from app.database import part_views as pv
        try:
            names = pv.import_step(comp.id, result, choices)
        except pv.ViewError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        self._views_changed()
        self.statusBar().showMessage(f"{comp.name}: {len(names)} view{'s' if len(names) != 1 else ''} "
                                     "and its 3D model imported.", 6000)

    def _edit_view(self, comp) -> None:
        """Correct a view's lines in the editor (§163 part 2b); a top view: where its segment ends."""
        from app.cad import view_geometry as vg
        from app.canvas.symbol_drawing import flattened
        from app.database import part_views as pv
        from app.database.undo import undo
        from app.windows.symbol_editor import SymbolEditor
        name = self._detail.current_view()
        stored = pv.view(comp.id, name) if name else None
        if stored is None:
            return
        editor = SymbolEditor(pv.view_as_drawing(stored), f"{comp.name} — {vg.NAMES[name]}", parent=self, view=True)
        if editor.exec() != SymbolEditor.DialogCode.Accepted:
            return
        data = editor.result_data()
        seg = next((p for p in data["pins"] if p["name"] == pv.SEGMENT_PIN), None)
        try:
            with undo.step("Edit View"):
                pv.save_view_drawing(comp.id, name, flattened(data["shapes"]),
                                     (seg["x"], seg["y"], seg["dir"]) if seg else None)
        except pv.ViewError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        self._views_changed()

    @named("Rename View")
    def _rename_view(self, comp) -> None:
        from app.cad import view_geometry as vg
        from app.database import part_views as pv
        old = self._detail.current_view()
        if not old:
            return
        taken = set(pv.view_names(comp.id)) - {old}
        free = [n for n in vg.ORDER if n not in taken]
        labels = [vg.NAMES[n] for n in free]
        label, ok = QInputDialog.getItem(self, APP_NAME, f"Call the {vg.NAMES[old].lower()} view:", labels,
                                         labels.index(vg.NAMES[old]) if vg.NAMES[old] in labels else 0, False)
        if not ok:
            return
        try:
            pv.rename_view(comp.id, old, free[labels.index(label)])
        except pv.ViewError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        self._views_changed()

    @named("Delete View")
    def _delete_view(self, comp) -> None:
        from app.cad import view_geometry as vg
        from app.database import part_views as pv
        name = self._detail.current_view()
        if not name:
            return
        if QMessageBox.question(self, APP_NAME, f"Delete the {vg.NAMES[name].lower()} view of {comp.name}?"
                                ) != QMessageBox.StandardButton.Yes:
            return
        pv.delete_view(comp.id, name)
        self._views_changed()

    @named("Copy Views")
    def _copy_views(self, comp) -> None:
        from app.database import component_queries as cq
        from app.database import part_views as pv
        sources = [c for c in cq.get_all_components(comp.component_type)
                   if c.id != comp.id and pv.has_views(c.id)]
        if not sources:
            QMessageBox.information(self, APP_NAME, f"No other {comp.label.lower()} has views to copy yet.")
            return
        names = [c.name for c in sources]
        name, ok = QInputDialog.getItem(self, APP_NAME, f"Copy the views and 3D model of (to {comp.name}):",
                                        names, 0, False)
        if not ok:
            return
        if pv.has_views(comp.id) and QMessageBox.question(
                self, APP_NAME, f"{comp.name}'s own views are replaced. Go on?") != QMessageBox.StandardButton.Yes:
            return
        src = sources[names.index(name)]
        try:
            copied = pv.copy_views(src.id, comp.id)
        except pv.ViewError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
            return
        self._views_changed()
        self.statusBar().showMessage(f"{comp.name}: {len(copied)} views copied from {src.name}.", 6000)

    # ── Window state ──────────────────────────────────────────────────────────

    def _restore_state(self) -> None:
        settings = app_settings("DatabaseEditor")
        geo = settings.value("geometry")
        if geo:
            self.restoreGeometry(geo)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None and getattr(self, "_watching", False):
            app.removeEventFilter(self)
            self._watching = False
        settings = app_settings("DatabaseEditor")
        settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)
