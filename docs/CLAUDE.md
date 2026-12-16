# Dendrite HELMS

Wire harness design tool — schematic capture, harness topology, and BOM/report
generation for electrical harnesses. Full name: *Dendrite HELMS — Harness,
Electrical Logic Manager and Simulations*. Short form: **Dendrite**. Project
files use the `.dhelms` extension.

The complete design rationale for every feature lives in `docs/design-log.md`.
Read it when you need the *why* behind a rule below; this file is the short,
always-loaded summary.

## Current status

- **Done:** Phases 1–5, plus the seed component library and import/export
  system; Phase 6a (harness sheets, segments, wire lengths; design log §54–62)
  and Phase 6b (splices; §63).
- **Also done:** gaps before Phase 7 (§75–79), the Device Tree layout (§80)
  and Phase 6c (jumper lengths and loops, connector wiring tables; §83).
- **Phase 7a done** (harness accessories; §94–95). **Phase 7b done** (BOMs,
  wire list, segment report as Project Navigator tabs; §98).
- **Sheet tabs and split view done** (§101 decisions, §102 built): one
  `SheetView` per open sheet; `MainWindow._scene` / `_canvas` /
  `_harness_editor` / `_current_sheet_id` are the active view's.
- **Phase 7c done** (exports; decisions §105, built §106): `app/exports/`
  (tables, build, writers, run, logo), `manufacturing_queries.py`, Export
  Reports dialog. **Phase 7 complete.**
- **Phase 8a done** (multi-core and HV cables; decisions §107, built §109;
  schema version 15): `models/cable.py`, `cable_queries.py`, cable markers.
- **Wire / cable IDs** (§110–111; schema version 17): renameable, unique per
  harness (hidden internal wire numbers stay project-wide); Rename / Renumber
  dialog; WIRE_ID_DUPLICATE; drag wires into looms in the Device Tree.
- **Sheet ports carry nets, never name them** (§118; schema version 18): a
  port name only pairs ports; an empty port takes its wire's net. Decided for
  later (§119): sheet frame zones and automatic cross-references beside ports.
- **Sheet frame with zones, sheet numbers** (§120; schema version 19):
  `utils/sheet_zones.py`, `database/sheet_numbers.py`, Renumber Sheets (the
  rename dialog's SHEETS kind).
- **Port look** (§121; schema version 20): fixed symbol, net above the wire,
  far side the matching ports' zones ("3.F8") or the port name, per port.
- **Symbol Layouts** (§125 decided, §129 built; schema version 22):
  `database/symbol_layouts.py` (layouts, cache, `layout_for`),
  `canvas/text_layout.py` (`styled_rect`), Library → Symbol Layouts…
  (`symbol_layouts_dialog.py`), the "Symbol layout" drop-down on a
  component's page. Symbol items take their texts from `_standard_texts` /
  `_far_rect` / `_refined_rects` and apply the style; `layout_override` is
  for the preview. A symbol drawing editor (DXF) comes in Phase 11 (was 9).
- **Net labels only show their net** (§126 decided, §128 built; glossary D6;
  schema version 21): no label naming, "connect?" before joining by name,
  Cut Net Here and Separate from Net on the wire's right-click menu.
- **Glossary decisions in the UI** (§127; glossary D1, D2, D11, D16, D17):
  item / instance / component / sub-segment wording, Pin Table Type and
  Gender drop-downs (+ Gender for selected pins), Label accessory shown as
  **ID Tag** (stored type still `label`), orphaned items grey italic
  (orange = HV only). Open: D8, D9.
- **Phase 8b done** (HV connectors; decisions §131, built §132; schema
  version 23): `database/hv_assembly.py` (rows, `table()` with base chain,
  replace / hide, `copy_rows_from`, `hv_drc`, `harness_steps`), the
  Assembly tab on an HV connector's page, HV attributes in the component
  dialog, BOM category "HV assembly parts", the HV Assembly export sheet,
  pin type `hvil`, orange node outline / tree icon.
- **Moving items between harnesses** (§134 decided, §135 built):
  `database/harness_moves.py` (`check_move` → `MovePlan`, `apply_move`,
  rename / delete harness), `MainWindow.move_items` (refusal / confirm), the
  Properties panel for several items (`show_instances`, `assign_requested`),
  Device Tree Move to Harness ▸ / drop on a harness / harness menu,
  `net_queries.split_wire_gap` / `split_wires_along` (Split Wire Here, the
  knife `SceneMode.KNIFE`, key K).
- **Phase 8c-1 done** (busbars, Infrastructure = glossary D8; §136; schema
  version 24): `database/busbars.py` (BOM-harness choice, `busbar_drc`),
  `pins.stud_size`, `component_instances.bom_harness_id`, busbar symbol in
  `PlacementItem`, Infrastructure group in the Device Tree, Busbars /
  Devices BOM categories. Demos are made from the previous phase's demo
  (`scripts/add_phase8b_demo.py`, `add_phase8c_demo.py`, `add_phase8c2_demo.py`,
  `add_phase8c3_demo.py` — also Phase8c3bDemo; `add_lead_fitting_demo.py` → Phase 9's
  Phase145Demo; `add_phase10a_demo.py` → `Phase 10/testProject/Phase10aDemo`;
  `add_sheet_move_demo.py` → `Phase 11/testProject/SheetMoveDemo`;
  `add_phase11a_demo.py` / `add_phase11b_demo.py` / `add_phase11c_demo.py` / `add_phase11c2_demo.py` / `add_phase11c3_demo.py` → `Phase 11/testProject/Phase11aDemo`, `Phase11bDemo`, `Phase11cDemo`, `Phase11c2Demo`, `Phase11c3Demo`; `add_phase11e1_demo.py` / `add_phase11e2_demo.py` → `Phase11e1Demo`, `Phase11e2Demo`).
- **Phase 8c-2 done** (§137; schema version 25): `database/matings.py`
  (Mates with lists `component_mates`, snapped pairs `connector_matings`,
  `pin_aliases` for nets, `mating_drc`), `canvas/matings.py`
  (`refresh_matings` in every wire sync, `scan_project_matings` once after
  the upgrade), the Mating tab, strict snap, "connect?"
  (`MainWindow._new_mating_ok`, `MoveSession.cancel`), Unmate. Busbars:
  `pins.position_mm` / `purpose`, `busbars.rating_of` (calculated rating),
  BUSBAR_RING_SIZE. Open (user decides later): showing pairs elsewhere.
- **Nets in the Properties panel** (§138): `database/net_editing.py`,
  `windows/panels/net_tables.py` (Pins and Nets box, Wires page with Same
  Net for All and properties for several wires).
- **Internal part numbers** (§140; schema version 26):
  `components.internal_part_number` (unique ignoring case when given,
  `InternalPartNumberTaken`), Internal P/N column in BOMs and exports.
  Numbering is left to an external ERP later.
- **Phase 8c-3 done** (§139 decided, §141 built; schema version 27):
  `models/device_parts.py` (definitions in component attributes,
  configuration number, ids↔names for library files), the Parts tab /
  `dialogs/parts_dialog.py`, child items (`parent_instance_id`, `part_slot`,
  `part_role`, `assembly_component_id`), `canvas/parts_placing.py`
  (`place_parts`), pre-wired locked conductors (`owner_instance_id` on
  wire_connections and cables), tied parts in `MoveSession`,
  `harness_queries.device_cables` / ASSEMBLY_LENGTH,
  `matings.device_pin_wired_drc` (§146: no wire into a part
  connector — refused when drawn, replaces DEVICE_UNMATED), BOM categories Cable assemblies / Device
  assemblies / Device assembly parts, the Device Assemblies export sheet.
  **Phase 8 complete.**
- **A device's box** (§142; schema version 28): `placements.pin_layout_json`
  (pins and built-in connector spots per drawing), library `pin_sides`
  (Pin Table Side column), eight grips, `canvas/parts_layout.py` (built-in
  connectors on the border), cables with conductors in the Device Tree.
  Hand-test fixes (§144): wires on a box's pins leave it outward and go
  round it (`wire_geometry.route_to_box_pin`, `PlacementItem.box_exits`,
  in `follow_pins`); a grip resize keeps the spots on the other edges in
  place (`_freeze_layout`), so the drawing gets its own pin layout.
- **Roadmap changed (§143, 2026-11-08):** AI will do most of the work on
  complex projects, so the new order is **Phase 9 — Operations and Undo**
  (9a: every edit a named, reversible operation that checks its inputs;
  dialog questions become parameters / refusals; 9b: undo / redo, grouped
  steps), then **Phase 10 — AI Integration (MCP)** (10a read + show, 10b
  write tools = the operations, change sets; 10c placing AI-made items, user
  decides A/B/C; 10d library from datasheets). Old Phases 9–12 are now 11–14:
  11 title block / print / DXF / symbol editor (D10), 12 multi-user,
  13 modules, 14 shortcuts / performance. Earlier design-log sections keep
  the old numbers (table in §143).
- **Connectors fitted on flying leads (§145 decided, §148 built; schema
  version 29):** `database/lead_fitting.py` (fit_refusal, free_slot,
  fit_connector, actual_assembly, reconcile_assembly — matched by what is
  fitted where, not slot names — ASSEMBLY_NOT_IN_LIBRARY / EXTENSION_LENGTH,
  save_as_assembly, joint_of_lead); `wire_links.lead_fit_plan` /
  `mark_extensions`; `move_session.EndDrag` (a selected wire's loose end
  dragged). Extensions: `wire_connections.extension` = 1, owned by the
  device but not locked (`WireSegmentData.locked` excludes them).
- **Undo / redo built (§147, Phase 9):** `app/database/undo.py` — temporary
  triggers on the working copy log the reversing SQL of every row change
  (file and schema untouched); a step = one user action, closed when its
  event is over (`db.on_write` → `undo.mark()`); `@named("…")` /
  `undo.step()` name steps, unnamed writes become "Edit";
  `undo.background()` for upkeep (view builds, save). After undo the window
  redraws via `MainWindow._redraw_from_project`. **New edit handlers: add
  `@named`; new upkeep writes: wrap in `undo.background()`.** Nothing needs
  a hand-written reverse. History panel (`history_panel.py`) under
  Properties; step texts ("Move — A10") come from `undo._LABELS` /
  `_KIND_WORDS` — a new table with named rows: add it there.
- **Phase 10a built (§149 decided, §150 built):** `app/ai_access/`
  (`server.py` AiAccessServer — official `mcp` 2.3.0 pinned, Streamable
  HTTP on 127.0.0.1:47321, key in preferences `AIAccess`, Origin refused;
  `gui_call.py` hands calls to the GUI thread; `tools.py` the read tools,
  `ToolRefusal` for readable refusals), `MainWindow.ai_show` /
  `SheetScene.busy()`, Tools → Connect Claude Code… (`ai_access_dialog.py`),
  status bar label. Started only from `app/main.py` (never in tests). **A
  new read tool: a function in `tools.py` (UI words, paged lists) plus its
  `@srv.tool` in `server.py`.** The undo history's own writes are counted
  apart (`undo.own_changes`), so upkeep is not an unsaved change.
  Hand-test fixes (§151): `show(names, sheet)` — a named sheet or
  "harness", else the user's sheet if drawn there; **File → Open Project
  in New Window…** starts another Dendrite program (`app/main.py
  --new-window <file>`, `project_from_args`, `open_at_start`) — one project
  per program (`db`, `project`, `undo` are singletons), so never a second
  project in the same process.
- **Phase 10b built (§152):** `app/database/operations.py` — the AI's
  edits as Qt-free operations (`OPERATIONS`, `apply`, `OperationRefused`,
  `Change`), calling the window's own functions; questions become
  parameters (join, confirm). **A new edit kind for the AI: a function there
  (UI words in its refusals, a one-line docstring — it goes into the `edit`
  tool's description) plus its entry in `OPERATIONS`.** Shared with the
  window: `check_designation` (Properties panel), `net_editing.
  separate_from_net`. `MainWindow.ai_edit` runs one change set in
  `undo.step("Claude Code #n: …")`, all or nothing via
  `undo.discard_pending()`; `panels/ai_changes_panel.py` (tab beside
  History). Setting `write_enabled`. Placing / drawing = 10c.
- **Phase 10c built (§153 decided, §154 built):** `app/windows/ai_drawing.py`
  — `place_item` (placed off the page through `MainWindow._put_on_sheet`,
  measured, moved into free space beside `near`), `connect` (stub out of
  the pin's side, L / Z candidates, `_obstacle` / own bodies, `_cost`, the
  wire tool's `new_wire_refusal`, drawn through `_on_wire_drawn`),
  `connect_across_sheets` (port pair), `create_sheet`; `$n` = the item
  change n placed. `WINDOW_OPERATIONS` beside `operations.OPERATIONS`;
  `Change.show` → double-click in the Changes panel. Logical sheets only.
- **Phase 10d built (§155):** `app/database/library_operations.py`
  (create / set / delete components, pins, terminal groups, Mates with;
  fields checked against each type's Database Editor page; `not_given`;
  `reach()`), `app/database/op_base.py` (`OperationRefused`, `Change`,
  `LIBRARY` policy: add / change, what the set created). Settings
  `library_add_enabled` (on) / `library_change_enabled` (off). Datasheet link
  = `attributes["datasheet"]`. `component_queries.delete_refusal` (shared;
  refuses components items are made from). **Phase 10 complete.**
- **Moving items between logical sheets built (§157 decided, §158 built):**
  `app/database/sheet_moves.py` (Qt-free: `plan_move` → `SheetMovePlan` —
  units, wires moving whole, `Bridge`s, notes, stays; `target_refusal`;
  `apply_move`: a bridged wire keeps its drawn path and gets a sheet port
  where the pin was, a stub + matching port on the new sheet as a second
  connection of the same physical wire — the part with the From pin keeps the
  record; nets are remapped by name, since a net row belongs to a sheet),
  `app/windows/sheet_carry.py` (`SheetCarry`: outlines on the cursor through
  an application event filter, `collision`, `move_now` = one undo step, both
  sheets redrawn), `MainWindow._watch_drag` / `_start_drag_carry` /
  `move_selection_to_sheet`, `SheetScene.move_to_sheet_menu`, Edit → Move
  Selection to Sheet, `ai_drawing.move_to_sheet`. Logical sheets only.
- **Phase 11a built (§159; schema version 30):** the standard title block.
  `app/database/title_block.py` (Qt-free: `cells` / `block_rect` — 180 × 40
  mm, bottom right of the drawing area; `values(sheet)`; `set_sheet_fields` /
  `set_project_fields`; `shown` / `set_shown`; `under_block`;
  `make_landscape`), `SheetScene.set_title_block` / `title_block_rect` /
  `_draw_title_block`, `MainWindow._show_title_block` /
  `_refresh_title_blocks` / `_edit_title_block` / `_make_landscape`,
  `dialogs/title_block_dialog.py` (also Preferences: `settings.user_name`).
  `sheets.show_title_block` is 0 on sheets from before 11a, 1 on new ones;
  `show_frame`. Nothing is placed on the block (AI placing, Move to Sheet;
  DRC TITLE_BLOCK). New sheets are landscape. Operations `set_title_block`,
  `set_project_fields`. "Drawn by" stays the creator (§160). **11c / 11d draw the title block from the same cells.**
- **Phase 11b built (§160; schema version 31):** revisions per sheet.
  `app/database/revision_scheme.py` (pure: stages, patterns `{L}` `{LL}`
  `{N}` `{NN}` `{NNN}`, lists, `step` / `match` / `preview`),
  `app/database/revisions.py` (Qt-free: `snapshot(sheet)` = what it shows,
  `differences`, `status` → "–" / "B" / "B ●" with the list of changes,
  `release`, `propose`, `history`, `count_settings`, `locking`,
  `lock_refusal`, `start_next`), table `sheet_revisions`,
  `sheets.revision` ('' = draft) / `revision_open`,
  `SheetScene.set_revisions` / `lock_reason` (a locked sheet is view-only),
  `MainWindow._follow_revisions` (timer) / `_release_revision` /
  `_start_next_revision` / `_locked`, `dialogs/revision_dialogs.py`.
  **A new thing drawn on sheets must be added to `revisions.snapshot`, or
  changing it will not mark a released sheet changed. New edit paths on a
  sheet must respect `revisions.lock_refusal`.** Saving never releases;
  Claude Code never releases.
- **Title block layouts (§161):** `title_block.layout()` = "standard" | "strip"
  (project setting); `layout_on` (strip needs a 250 mm drawing area),
  `block_rect(w, h, layout)`, `sheet_cells(sheet, rows)`; the strip's
  revision rows are its own cells. `DatabaseManager.generation`: key caches
  on it with `total_changes`, never on `id(db.conn)`.
- **Phase 11c part 1 built (§162):** `app/exports/sheet_pages.py` (Qt-free
  page plans: SIZE / FIT / TILES + map, `user_unit`), `app/exports/sheet_pdf.py`
  (`SheetJob`, `draw_page`, check bar / margin notes, `MonoPainter` +
  `_MonoItems` for black and white, `write_pdf` with pypdf `/UserUnit`,
  `print_jobs`), `SheetScene.printed()`, `MainWindow.print_scenes` /
  `output_sheets`, `dialogs/sheet_output_dialog.py` (File → Export PDF… /
  Print…). **A new thing drawn only while editing (a highlight, a marker)
  must be hidden in `SheetScene.printed()`.**
- **Phase 11c part 2 built (§162):** `app/exports/package.py` (`Spec`,
  `write` / `print_package`: pages in Sheet tree order — `in_tree_order`;
  cover and index drawn as `sheet_pdf.ExtraPage`s by the sheets' painter;
  reports from `writers.write_pdf` joined with pypdf; `port_links` from the
  scene's `SheetPortItem`s; bookmarks), `app/exports/publications.py`
  (`Publication` = the dialog's choices; saved ones as JSON in project setting
  `publications`), `MainWindow.output_publication` / `export_publication`,
  File → Export Publication. `output_sheets` goes through `package.write`
  for more than one sheet or a `spec`. Part 3 uses `Spec.version` for the
  cover.
- **Phase 11c part 3 built (§162 point 8; schema version 32):**
  `app/exports/release_outbox.py` (`outbox`: a release's files are drawn at
  release into a temp folder and moved to Exports/Released by
  `ProjectModel.save_project`; entries of undone releases are not written;
  cleared on close), `app/database/project_versions.py` (table
  `project_versions`, pattern `V{N}` in project setting `version_scheme`,
  `release` → baseline), `app/exports/fileset.py` (`FileSet`, `write`),
  `dialogs/project_version_dialogs.py`, `dialogs/file_set_dialog.py`;
  `MainWindow.draw_release_pdfs` / `draw_version_outputs` /
  `export_file_sets`; Project menu (Release Project Version…, Project
  History…), File → Export Harness File Sets…, Revision Settings → Release
  Outputs. **Anything a release writes goes through the outbox, never
  straight to Exports/Released.** Tests that open these dialogs' `_accept`
  must patch `QMessageBox.warning` (a modal box hangs the run).
- **Phase 11e part 1 built (§163; schema version 33):** `app/cad/` (step_reader — OCP only, cadquery-ocp-novtk pinned; step_worker — own process; step_run — cache; view_geometry — pure), `database/part_views.py` (component_views, component_models, harness_view_items, harness_nodes.view_flip), Views tab + `dialogs/step_import_dialog.py`, `HarnessNodeItem.set_top_view` / `view_transform`, `canvas/items/view_item.py`, `panels/model_panel.py` + `model_view.qml` (Qt Quick 3D, under Properties), Claude Code `step_views` + ops import_views / copy_views / set_device_parts. Demo `scripts/add_phase11e1_demo.py` → Phase11e1Demo (uses `STEP samples/c-dt04-4p-a-3d.stp`).
- **Phase 11e part 2a built (§163; schema version 34):** drawn symbols for devices. `models/symbol.py` (pure: clean, check, resolved, allowed_scales), `database/drawn_symbols.py` (drawn_symbols table, components.drawn_symbol_id, `use`, `for_component`, `box_like`), `database/starter_symbols.py` (15), `canvas/symbol_drawing.py`, `PlacementItem.is_drawn` / `set_symbol_scale` (scale in `pin_layout["scale"]`; no grips, pins fixed), `parts_layout.drawn_pose`, `windows/symbol_editor.py`, `dialogs/symbols_dialog.py`, Library → Symbols…, the device page's Symbol row, Claude Code `get_symbol` + ops create_symbol / set_symbol / use_symbol. A part that does not fit its symbol is drawn as the box. Demo `scripts/add_phase11e2_demo.py` → Phase11e2Demo.
- **Phase 11e part 2b built (§163):** `SymbolEditor(view=True)` + `part_views.view_as_drawing` / `save_view_drawing` (Views tab → Edit…; the top view's "segment" point), `cad/dxf_import.py` (Import DXF… in the editor), `dialogs/new_device_dialog.py` (Library → New Device…, one undo step), `Change.picture` + `ai_changes_panel.change_icon`. **Phase 11e complete.**
- **Phase 11d part 1 built (§164; schema version 35):** company frames. `database/company_frames.py` (table company_frames; block + borders per paper size; `chosen` / `use`; **`frame_of(w, h)` is the sheet frame to use everywhere** — a company border's zones; `block_rect`, `field_values`, `standard_block` / `standard_border`, default for new projects), `title_block.COMPANY` + `layout_choices()` ("company:<id>"), `SheetScene.company_frame` / `_draw_company`, `SymbolEditor(frame=True)`, text `mw` + rect `logo` in `models/symbol.py`, `dialogs/company_frames_dialog.py` (Project → Company Frames…). Demo `scripts/add_phase11d1_demo.py` → Phase11d1Demo. Schema 36: **custom fields** (`custom_fields`, `custom_values`, `sheets.custom_fields_json`; Title Block dialog → Define Fields…) and **borders for any page size** (`border_sizes()`). **11d part 2 (DXF export) is not decided — do not build it unasked.**
- **Phase 11e decided (§163), built before 11d:** 11e-1 views from STEP (Top / Pin side …; the harness block shows the top view, the pin side view a second instance), 3D Model panel, Claude Code view + device-parts tools; 11e-2 Dendrite's own symbol editor for every device (pins, built-in connector spots, cable pins; steps on the grid), starter set, New Device flow. Nothing changes until a part has views / a drawn symbol. No multi-part devices (D10 dropped).
- **Phase 11f — the Mac app (§168):** `scripts/build_mac_app.sh` (PyInstaller, recipe `packaging/DendriteHELMS.spec`, pinned in `requirements-build.txt`) → `dist/Dendrite-HELMS-<version>.dmg`; `app/utils/installed.py` (`is_installed`, `program_command`, `step_worker_command`, `save_folder`) — **a helper process is started through these, never as `sys.executable` + a script path**, because the installed app has no separate Python (`--step-worker` is handled at the top of `app/main.py`); `FinderFiles` in `app/main.py` + `MainWindow.open_from_finder` (a double-clicked .dhelms); icon from `scripts/make_app_icon.py`. A new non-Python file the app reads must be added to the spec's `datas`.
- **Phase 11g — Claude Code rearranges sheets (11g-1), mates, test contacts (11g-2) (§169):** `app/windows/ai_layout.py` — `move_items`, `reroute_wires`, `remove_from_sheet`, `place_again` (added to `ai_drawing.WINDOW_OPERATIONS` when the module loads; `ai_drawing` imports it at its end), `offset_for` (places in the user's terms), `_move_refusal`, `_reroute` (only a wire's points change), `reroute_after_symbol_change`, `layout_of` / `layout_on`, `sheet_picture`; `place_item(to?, leave_out?)`; read tool `get_sheet_image`, `layout` in `get_item` / `list_items` (`server._with_layout`). **Never call `parentItem()` on items from `scene.items()`** — with PySide6 6.10 it deletes top-level items. **Part 2 built (schema version 37):** `mate_items`, `unmate_items`, `renumber_wires`, `delete_sheet`, `put_contact` in `ai_layout.py`; `ai_drawing._blockers`, `_no_room`; test contacts — `component_type "test_contact"`, `database/contacts.py` (sets TP1 → TP1.1…, part_role "contact"; table test_contact_links; `where_on`, `loose_contact_drc`, `test_material`), `canvas/contact_links.py` (links from the drawing, with the matings), `PlacementItem.is_test_contact` / `contact_tip` / `_snap_contact`, `matings.pin_aliases` joins contact pins, `report_queries._test_contacts` / `test_material_bom`, `HarnessNodeItem.is_test_contact`. **A module under app/ must not be named test_*.py** (pytest collects it).
- **Phase 11h — wire colours, devices without terminals (§170):** `canvas/wire_colours.py` (View → Wire Colours, `WireItem.set_colour`), device attribute `no_terminals` (`wire_type_queries._no_terminals`). **The component dialog merges attributes** — never replace a component's attributes wholesale (a device's parts live there).
- **Phase 11i — test contacts drawn with connector pin ends (§171):** `PlacementItem.contact_gender` / `_paint_contact` (female half-circle, male bar, open diamond at the wire end, violet `_TEST_VIOLET`; unspecified: arrow tip), the same in `HarnessNodeItem`; part attribute "gender" (Test Contact page).
- **Phase 11j — built-in connector pin names inside the device (§172):** device attribute `show_builtin_pin_names`; `PlacementItem.set_inner_names` / `_inner_name_rects` / `_paint_inner_names`; `parts_layout.apply_inner_names(scene)`; Database Editor edits redraw the open sheet.
- **Phase 11k — Claude Code label tools; pins without a gender (§173):** `app/windows/ai_labels.py` (`label_wires` moved here from ai_layout, with `relabel`; `move_label`, `align_labels`, `delete_labels`; `place_freely` — free spots scored by `_spots`; `line_up` — the column rule; `_text_box` — a label's text only, so stacked labels form a column), `net_queries.labels_only_on` (delete_wire / delete_item take the labels left on no wire). `PlacementItem._pin_gender` → "unspecified" when neither pin nor connector has one: a plain line end, `faces_meet` lets it mate with any; the Connector page shows "unspecified" for a connector without a gender.
- **Phase 11l — the Data menu; Symbol Layouts as a tab (§174):** `MainWindow._build_menus` adds the last menu "Data" (Database Editor Ctrl+D, Project Navigator Ctrl+Shift+P; both left View). `app/windows/dialogs/symbol_layouts_dialog.py` became `app/windows/panels/symbol_layouts_panel.py` (`SymbolLayoutsPanel(QWidget)`, `reload()`, `loaded`; each write is its own undo step `STEP = "Symbol Layout"`). `DatabaseEditorWindow`: fourth tab Symbol Layouts (read when shown, `_on_tab_changed`, and again in `reload_all` after undo / redo), and a corner widget `_corner_buttons` (New Device…, Symbols…, Import…, Export…); Library → Symbol Layouts… switches to the tab. Afterwards: several texts chosen in the preview move together (`_chosen`, `move_texts`, `nudge`, rubber band), and the corner buttons are an `ActionTabBar(QTabBar)` drawn as unchosen tabs. Tests `tests/test_data_menu.py`. Planned, not built: an icon strip under the title bar.
- **Phase 11m — component values (§175; schema version 38):** a device part's attributes `value` / `rating` (kept as typed); `component_instances.value` / `rating` (NULL = the part's) / `show_value`; `app/database/item_values.py` (`of_item`, `by_item`, `set_item`, `resolve`, `NotADevice`). Drawn: `PlacementData.value` / `rating`, `PlacementItem.set_value` / `_drawn_shown`, `models.symbol.with_value` (under the `{DESIGNATION}` text; a designation above the drawing moves up a line), FIELDS Value / Rating; the box's text `value` (device layout text "value"; a small box puts the name under itself). Properties: Value, Rating, Show value. BOM: `BomLine.value` / `rating` in the line key, `Bom.has_values` → `build.bom_columns` / `line_cells` (columns only with values). `revisions.snapshot` adds "value" only when there is one. Claude Code: `set_item(value, rating, show_value)`, values in get_item / list_items / get_component / bom. Demo `scripts/add_phase11m_demo.py` → Phase11mDemo. Left for later: `Dendrite_MCP_fixes.md` §12 (devices out of a harness), a per-sheet hide switch.
- **Phase 11n-1 — test points on device pins; Claude Code fixes (§176):** `PlacementItem.takes_contacts` / `contact_faces` (devices too); `contact_links.take_wires` (in `sync_wire_links`: a device pin holds wires or a test contact — the wires move onto the contact, same records); `wire_links.contact_pin_refusal`; `net_editing.pin_nets` through a contact; `ai_layout.put_contact` on device pins, `check_turn` / `turn` (rotate / mirror on place_item, place_again, move_items), `_label_words` (14d); `net_queries._label_on` any direction (14c); NOT_IN_HARNESS skips parts (14e); `assign_items(harness: "none")`, Device Tree "(no harness)" (12a). Demo `scripts/add_phase11n1_demo.py` → Phase11n1Demo. **Test contacts as a special kind of connector (§176 points 13–20; schema 39):** `component_instances.pin_terminal_id` / `show_pin`, `contacts.pin_of` / `set_pin` / `pin_words` / `shown_pin` / `pin_fit`, `PlacementData.pin_text`, `symbol_type_of("test_contact")` = "test_contact" (a layout kind of its own: Designation, Pin), `harness_moves._MOVING_TYPES` incl. test_contact, `manufacturing_queries` pin table (`PinRow.contact`), wire-size check, BOM Terminals, Properties Pin / Show pin (several at once), `set_item(pin, show_pin)`; demo `scripts/add_phase11n1b_demo.py` → Phase11n1bDemo. **11n-2 (devices that can be part of a harness, §176 points 9–12) is decided, not built** — after the 11n-1 hand test.
- **§180 (2026-11-24):** test contacts keep the name "test contact"; new parts and sets get the letters **TC** (`instance._DEFAULT_PREFIXES`, `library_operations._FIELDS`, the Test Contact page); parts that store "TP" keep it until changed; on-screen texts say "test contact" (never "test point").
- **Phase 11p — wiring tables for splices; Claude Code places wiring tables (§181):** `wiring_table_queries.place_table` takes connector and splice nodes; `wiring_rows` for a splice reads `splice_queries.get_ports` (port number in Cavity, Pin Name and Terminal empty, by port number); the splice's right-click menu offers Place / Remove Wiring Table (`HarnessEditor` node menu), and its leader follows when the splice slides (`_on_node_moved`). Claude Code: `operations.place_wiring_table(item, x_mm?, y_mm?)` / `remove_wiring_table(item)` (`_table_node`). Tests `tests/test_splice_wiring_tables.py`; demo `scripts/add_phase11p_demo.py` → Phase11pDemo (a copy of Phase7cDemo). No schema change.
- **Phase 11q — markups (§182 part 1; schema version 41):** table `sheet_markups`, `sheets.show_markups`; `app/database/markup_queries.py` (`COLOURS`, `WIDTHS`, `TEXT_SIZES`, add / update / move / delete / to_front / to_back / shown / set_shown); `app/canvas/items/markup_item.py` (`MarkupItem`: outline-only clicks, grips, `reshape`, `constrained`); `app/canvas/markups.py` (`MarkupLayer` = `scene.markups`: the tool `SceneMode.MARKUP` + `kind`, `_TextEditor`, `store_moved` after each release, `menu`, `colour_listeners`); loaded in `MainWindow._build_view`; Draw → Markup ▸, View → Markups (`_start_markup`, `_toggle_markups`, `_markup_colour_menu`); tool strip block `@markup` + colour button (`ToolStrip(markup=…)`, `show_colour`); `revisions.COUNTS["markups"]`; Claude Code `get_project` sheets `markups`, `get_view`. Tests `tests/test_markups.py`; demo `scripts/add_phase11q_demo.py` → Phase11qDemo. **Part 2 (Claude Code adds and removes markups) after part 1's hand test.**
- **§183 — published under the AGPLv3:** `LICENSE`, the SPDX line in every source file, `app/windows/dialogs/about_dialog.py` (Help → About Dendrite HELMS, AboutRole: in the Mac app menu; Licence… shows `LICENSE`, bundled by `packaging/DendriteHELMS.spec`), Help → Source Code on GitHub; tests `tests/test_about.py`. The TE STEP model and the early code copies are ignored by git.
- **§184 — the logo (L3: a line-icon dendrite — trunk up, split left and right, then orange inner and blue outer wires to outlined connectors):** `scripts/make_logo.py` → `resources/logo/` (symbol, one-colour symbols, logo light / dark with the name as Roboto outlines, GitHub avatar and social preview); `scripts/make_app_icon.py` makes `AppIcon.icns` from `dendrite-symbol.svg`; README header; tests `tests/test_logo.py`.
- **§185 — downloads and automatic builds:** `.github/workflows/release-builds.yml` (tag `v*` → macOS / Windows / Linux builds named `…-AUTOMATIC-BUILD`, with `packaging/AUTOMATIC-BUILD.txt`, into a draft release with `packaging/RELEASE-NOTES.md`; the maintainer adds the hand-built Mac .dmg); the spec makes the .app only on macOS, `resources/AppIcon.ico` for Windows; README Downloads and "Beyond vehicles". A sponsor button and a contributor agreement (for dual licensing) are open decisions.
- **§186 part 1 — the guide:** `docs/guide/` (README start page, getting-started, generated glossary / shortcuts — `scripts/make_guide_pages.py`, checked by `tests/test_guide.py`; pictures by `scripts/make_guide_pictures.py`), `app/windows/help_window.py` (`GuideWindow`, `PAGES`, `search`, `guide_dir`), the Help menu (`MainWindow.open_guide` / `open_example` / `_report_problem`, `EXAMPLES`, `problem_report_url`), `resources/examples/` (Trailer Lighting by `scripts/make_example_project.py` — clears "Drawn by" — and Full Demo). **Every build part updates its guide page** (CLAUDE.md). Part 2: the User Guide chapters (add them to `PAGES`, indented, and to `docs/guide/user-guide.md`; each ends with "## Try it"; pictures `ug-*.png` by `make_guide_pictures.py`, which runs on fresh preferences) — all nine chapters (Projects and Sheets, The Library, Drawing and Wiring, Nets and Labels, Harness Sheets, Outputs, Revisions, Claude Code, Preferences) built 2026-12-03, each with "Try it"; part 2 complete; part 3 built 2026-12-03: `CONTEXT`, `place_of`, `GuideWindow.go_to_heading`, Help → Help Here (F1 / Cmd+?, application shortcut), `MainWindow.help_here`.
- **Built 2026-11-23 (hand tests open):** §177 — Sheet → Orient Items by Hand per harness sheet (`sheets.orient_by_hand`, `harness_nodes.hand_angle`, schema 40; `HarnessEditor.set_by_hand` / `turn_selected` / `_auto_direction`); §178 — the tool strip (`app/windows/tool_strip.py`: `ToolStrip`, `CustomizeDialog`, `commands` — never `QAction.menu()`, it deletes submenus in PySide6 6.10; View → Show / Customize Tool Strip; a Database Editor strip decided for later, not built); §179 — `app/utils/settings_file.py` (Export / Import Settings, `make_template` / `new_from_template`; File menu).
- **§187 — Split Wire Here beside the line; the crosshair (11t, passed by hand 2026-12-16):** `net_queries.split_wire_gap` splits at the point nearest the click (`SPLIT_REACH_MM`); `app/canvas/crosshair.py` (`Crosshair`, one per `SheetCanvas`, drawn by the view, never the scene), View → Crosshair / C / the strip's `CROSSHAIR` button, `MainWindow._toggle_crosshair`; its colour and thickness (§188): View → Crosshair Look, `crosshair.save_look`, `MainWindow.set_crosshair_look`; tests `tests/test_crosshair.py`.
- **Next up:** the hand tests of 11f–11s — Phase 11s Guide list (the guide is complete, §186 parts 1–3), Phase 11r About and Licence list, Phase 11q Markups list (then build §182 part 2), Phase 11p Splice Wiring Tables list, Phase 11o Harness Turning, Tool Strip, Settings list; Phase 11n-1 Test Contacts on Device Pins list, then build 11n-2; Phase 11m Component Values list, Phase 11l Data Menu and Symbol Layouts Tab list, Phase 11f Mac App list, Phase 11g-1 Rearranging with Claude Code list, Phase 11g-2 Test Contacts and Mating list (with 11h, 11i), Phase 11j Built-in Pin Names list, Phase 11k Labels and Pins Without a Gender list; hand tests 11e-1, 11e-2a, 11e-2b, 11d-1; 11d-2 (DXF export) only if the user decides for it (DXF export + company frame, as in `MD files claude/Phase 11d Proposal - DXF Export and Company Frame.txt`); open Phase 10 items for later are in §155. Open hand tests: Phase 11d-1 Company Frame list; Phase 11e-2b Views, DXF and New Device list; Phase 11e-2a Drawn Symbols list; Phase 11e-1 Views from STEP list; Phase 11c-3 Release Outputs list; Phase 11c-1 PDF and Printing list (tested 2026-11-16; E7 passed; T4, L4, P3 — the paper and plotter tests — skipped; §167); Phase 11a Title Block list (passed by hand 2026-11-16; only A1–A2, the Claude Code tests, skipped); Move to Sheet list (passed by hand 2026-11-12, not marked); Phase 10d AI Library list; Phase 10c AI Drawing list; Phase 10b AI Editing list;
  Phase 10a AI Access list (S4–S7, W1–W3, O3); Lead Fitting list; Phase 9 Undo list (S2, N1–N5); 8c-3 D3, H1–H5, R1. Open: glossary D9; 8c-2 point 7; the ERP
  plugin idea.
- **Hand testing:** checklists in `Test Lists/`; demo files in
  `Phase N/testProject/` are the user's test files — never overwrite them.
- **Phase 13 (Module System) is built before Phase 12 (Multi-User)** — the user, 2026-11-16; not designed in detail yet (§13, §14, glossary D12 are the outline).
- Roadmap runs to Phase 14. See `docs/design-log.md` §28 for the phase list.

## Tech stack

- **Python 3.12** — *not* 3.13 (PySide6 compatibility). Always work inside the
  project venv (`source venv/bin/activate`).
- **PySide6 (Qt6)** for the UI; **QGraphicsScene** for the schematic/harness canvas.
- **SQLite** for local single-user mode; **PostgreSQL** for network multi-user mode.
- **ezdxf** for DXF symbol import/export/render.
- **openpyxl** (Excel) and **ReportLab** (PDF) for report/BOM export;
  **pypdf** for joining / post-processing PDFs (UserUnit; package in 11c part 2).
- **pytest** for tests.

## Running and checking

- Run the app: `python app/main.py` (venv active).
- Lint with **Ruff** (`ruff check app tests scripts`, config `ruff.toml`) and
  type-check with **Pyright** (`pyright`, config `pyrightconfig.json`); both
  are installed in the venv and must stay at zero issues.
- Run tests with `pytest` before considering a change done.

## Project layout

```
app/
├── main.py          # entry point; window title set here
├── windows/         # top-level windows (Project, Database Editor, Navigator)
├── canvas/          # QGraphicsScene canvas, items, drawing tools
├── database/        # SQLite / PostgreSQL access
├── models/          # data models (components, pins, sheets, nets, instances)
└── utils/
resources/           # DXF frames, icons, seed data
tests/
docs/                # design-log.md lives here
```

## Architecture

Three windows share one database:

- **Project Window** — schematic canvas, sheet list/navigator, device tree,
  properties panel.
- **Database Editor** — component/connector library, DXF symbol manager, pin
  tables, symbol-to-component linking.
- **Project Navigator / Report Viewer** — net list, BOM preview, unconnected-pin
  warnings, exports.

## Domain rules that the code alone won't make obvious

These are load-bearing conventions. Preserve them when editing.

- **Logical sheets vs Harness sheets.** Logical sheets hold electrical
  connectivity and are the *source of truth*. Harness sheets describe physical
  topology and segment lengths — they must **never** create new electrical
  connections, only route existing ones.
- **Splices:** ports are per instance (`pins.instance_id`), one per wire drawn
  onto the splice; all ports are one net. On harness sheets a splice splits a
  segment into sub-segments (`parent_id`); only leaves are drawn/routed.
- **Splice BOM threshold: 10 mm².** A splice on wire *strictly greater than*
  10 mm² is a BOM item; at or below 10 mm² it's a consumable. The threshold is a
  configurable project setting.
- **Wire-type enforcement** has three modes: Off / Warn / Strict (default Warn).
  Changing a wire's type must trigger re-evaluation of terminal assignment.
- **IEC 81346** reference designations, with `.` as the module designation
  separator.
- **Harness sheets:** one sheet per harness. Drawn at 1:1 on custom sizes or
  not to scale on A1–A4. Segment lengths are always typed (NULL = not set,
  drawn dashed amber); wire length = sum of the segments on its route.
- **Saving:** a project is edited in a temporary working copy; the `.dhelms`
  file changes only on Save (`ProjectModel.save_project`). Close without
  saving discards. `db.path` is the working copy, `project.path` the file.
- **Wires on top of each other** (logical sheets, `utils/wire_rules.py`):
  allowed only if they share an end on one side and end on different pins on
  the other (the line visibly splits). Refused while drawing; after a move,
  marked red + DRC `WIRE_OVERLAP`. Same two pins on separate routes: DRC
  `WIRE_DUPLICATE`. Moving a selection: wires with both ends moving move
  whole, one end moving stretches (`canvas/move_session.py`).
- **Harness accessories** (`accessory_placements`): spans follow *top-level*
  segments (a splice does not cut them) and may cross breakout points;
  distances are measured along typed lengths (mm, or the clicked fraction
  until a length exists). Tape quantity = length × (1 + overlap/100) × layers.
- **Jumper wires** (both ends on one connector) get the project default
  length (200 mm), flagged "Default — verify" until a length is typed
  (`wire_connections.length_mm`, NULL = default). Only jumpers take a typed
  length; every other wire's length is the sum of its segments.
- **Multi-part components:** one master instance in the device tree, multiple
  graphical placements across sheets. Each placement showing only a subset of
  pins (its symbol slot) waits for the Phase 11 symbol editor (glossary D10);
  until then every placement draws all pins.
- **Nets** are formed by wires, shared pins, splices and **junctions** —
  explicit objects (`junctions` table) made when a wire is deliberately ended
  on another wire's middle; wires that merely touch, overlap or cross are not
  joined. A junction can be replaced by a real splice. A net is identified by
  its **name on any sheet** (and on one sheet: separate pieces with one name
  are one net). **Net labels only show** their wire's net (§126, §128); nets
  are named in Wire Properties or by typing into a label, and a name another
  net has asks "connect?" first (`net_naming.rename_net_asking`,
  `NetNameTaken`). Sheet ports carry nets and join by name silently. A wire
  cut in two stays one net; **Cut Net Here** / **Separate from Net** split one
  on purpose (`net_pieces`, `give_new_automatic_net`). Automatic names
  (Net1…) are unique project-wide and never join across sheets. Wires joined
  through matching ports are one physical wire (`app/database/wires.py`): one
  wire type, one wire ID (W001…, never reused), one route and length.
- **Preferences** go through `app/utils/settings.app_settings()`; tests keep
  them in a temporary folder (`tests/conftest.py`), never the user's.
- **Appearance** (View → Appearance, `app/utils/theme.py`): Refined (default)
  and Classic. New canvas items take neutral colours from `theme.PAL` at paint
  time, tree rows use `theme.tree_text()` / `theme.tree_icon()`, buttons
  `theme.plus()`. Colours with a meaning (amber, green/red, magenta, HV
  orange) stay fixed in both styles.

## Default project settings (for reference)

Grid display 2 mm, grid snap 0.5 mm, default ambient temperature 85 °C (for
current-capacity calcs), harness BOM length units in mm.

## Working preferences

- **Git:** the project is a git repository, published (§183, 2026-11-30) as
  `dendrite-helms/dendrite-helms` under the AGPL-3.0-or-later, starting from a
  fresh first commit; the history before it is kept in the private
  `dendrite-helms/dendrite-helms-private`. Commits carry the name "Dendrite
  HELMS contributors" (set for this repository only) and no claude.ai session
  links; nothing personal goes into files, commits or demo projects. The local
  folder is called "Dendrite-HELMS 2". Commit and push only when the user asks
  or agrees, at the points in the README's commit routine: a finished step
  with tests, Ruff and Pyright clean, before a risky change, and after
  hand-test fixes. Every new source file starts with
  `# SPDX-License-Identifier: AGPL-3.0-or-later` (tests/test_about.py checks it).
- When adding a feature, check `docs/design-log.md` for whether it was already
  specced, and follow the spec rather than inventing new behavior.
- **`docs/Terminology.md`** is the glossary for the future How-to guide. When a
  change adds, renames or redefines a user-facing term (or settles one of its
  open decisions D1…), update it in the same step. Mark anything that can't be
  explained without a design decision **[DECISION]** and add it to the list at
  its end; mark decided-but-unbuilt terms **[PLANNED]**. New user-facing text
  uses its words, which differ from the code's: code *instance* = UI **item**
  (X1), code *placement* = UI **instance** (a drawing of X1); library entries
  are **components**, never "parts" (only "part number").
