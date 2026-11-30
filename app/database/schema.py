# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — complete SQLite schema.
All tables are created upfront even if unused in early phases,
to avoid painful migrations later.
"""

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ═══════════════════════════════════════════════════════════════════
-- PROJECT INFO
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS project_info (
    id                  INTEGER PRIMARY KEY CHECK (id = 1),
    name                TEXT    NOT NULL DEFAULT 'New Project',
    project_number      TEXT,
    customer            TEXT,
    vehicle_type        TEXT,
    company_name        TEXT,
    applicable_standard TEXT,
    schema_version      INTEGER NOT NULL DEFAULT 1,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    modified_at         TEXT    NOT NULL DEFAULT (datetime('now'))
);

INSERT OR IGNORE INTO project_info (id) VALUES (1);

-- ═══════════════════════════════════════════════════════════════════
-- PROJECT SETTINGS  (key/value store)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS project_settings (
    key     TEXT PRIMARY KEY,
    value   TEXT NOT NULL
);

INSERT OR IGNORE INTO project_settings VALUES
    ('display_grid_mm',         '2.0'),
    ('snap_grid_mm',            '0.5'),
    ('wire_enforcement',        'warn'),
    ('default_jumper_length_mm','200'),
    ('splice_bom_threshold_mm2','10.0'),
    ('subsegment_lengths',      'enforce'),
    ('ambient_temp_c',          '85'),
    ('text_scale',              '1.0'),
    ('module_prefix_separator', '.'),
    ('bom_length_unit',         'mm');

-- ═══════════════════════════════════════════════════════════════════
-- APPLICATION SETTINGS  (window positions, preferences)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS app_settings (
    key     TEXT PRIMARY KEY,
    value   TEXT NOT NULL
);

-- ═══════════════════════════════════════════════════════════════════
-- VEHICLE SECTIONS
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS vehicle_sections (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    parent_id     INTEGER REFERENCES vehicle_sections(id) ON DELETE SET NULL,
    location_code TEXT,
    order_index   INTEGER NOT NULL DEFAULT 0
);

-- ═══════════════════════════════════════════════════════════════════
-- HARNESSES
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS harnesses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    description TEXT,
    order_index INTEGER NOT NULL DEFAULT 0
);

-- ═══════════════════════════════════════════════════════════════════
-- SHEET FOLDERS (for hierarchy / module grouping)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS sheet_folders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    parent_id   INTEGER REFERENCES sheet_folders(id) ON DELETE CASCADE,
    order_index INTEGER NOT NULL DEFAULT 0
);

-- ═══════════════════════════════════════════════════════════════════
-- SHEETS
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS sheets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    sheet_type      TEXT    NOT NULL DEFAULT 'logical'
                            CHECK (sheet_type IN ('logical','harness')),
    page_size_name  TEXT    NOT NULL DEFAULT 'A4',
    page_width_mm   REAL    NOT NULL DEFAULT 210.0,
    page_height_mm  REAL    NOT NULL DEFAULT 297.0,
    order_index     INTEGER NOT NULL DEFAULT 0,
    folder_id       INTEGER REFERENCES sheet_folders(id) ON DELETE SET NULL,
    -- The sheet's released revision; '' = a draft, never released (§160).
    revision        TEXT    NOT NULL DEFAULT '',
    number          TEXT,   -- the sheet number the user sets (1, A_01, 01_A1 …; design log §120)
    display_grid_mm REAL,   -- NULL = inherit from project
    snap_grid_mm    REAL,   -- NULL = inherit from project
    wire_snap_grid_mm REAL, -- with an own grid: wire points' grid, NULL = same as snap_grid_mm
    title           TEXT,
    drawn_by        TEXT,
    checked_by      TEXT,
    approved_by     TEXT,
    change_note     TEXT,
    -- The title block (Phase 11a, §159): whether it and the frame with its
    -- zones are shown (project.create_sheet switches the title block on; sheets
    -- from before 11a keep it off), and the dates beside drawn / checked /
    -- approved by (free text; drawn_date NULL = the day the sheet was made).
    show_title_block INTEGER NOT NULL DEFAULT 0,
    show_frame      INTEGER NOT NULL DEFAULT 1,
    drawn_date      TEXT,
    checked_date    TEXT,
    approved_date   TEXT,
    -- This sheet's values of the project's custom title block fields (§164): {KEY: text}.
    custom_fields_json TEXT,
    -- Locking on (§160): Start Next Revision opened this released sheet for editing.
    revision_open   INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    modified_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    -- Harness sheets only: the one harness drawn on this sheet, whether the
    -- sheet is drawn at 1:1 (custom page sizes) or not to scale (A1–A4),
    -- and whether 1:1 segments are coloured by drawn-vs-typed length.
    harness_id      INTEGER REFERENCES harnesses(id) ON DELETE SET NULL,
    true_scale      INTEGER NOT NULL DEFAULT 0,
    scale_check     INTEGER NOT NULL DEFAULT 0,
    -- Harness sheets: show jumper loops on connectors, and the leader lines
    -- from wiring tables to their connectors (View menu, per sheet).
    show_jumper_loops  INTEGER NOT NULL DEFAULT 1,
    show_table_leaders INTEGER NOT NULL DEFAULT 1,
    -- A harness sheet's items turned by hand (R / X / Y) instead of facing their segments (§177).
    orient_by_hand  INTEGER NOT NULL DEFAULT 0,
    -- Markups shown on this sheet (View → Markups, §182); hidden ones are not printed.
    show_markups    INTEGER NOT NULL DEFAULT 1,
    -- Size of the text written on the sheet (labels, ports, harness names and
    -- lengths) as a factor: NULL = the project default (setting 'text_scale').
    text_scale      REAL
);

-- One harness sheet per harness.
CREATE UNIQUE INDEX IF NOT EXISTS idx_sheets_harness
    ON sheets(harness_id) WHERE harness_id IS NOT NULL;

-- A sheet's releases (Phase 11b, design log §160): the revision, when, who,
-- what changed; where the sheet then is in the numbering scheme (stage,
-- counters); and what the sheet showed (snapshot_json) — a released sheet is
-- "changed" when what it shows now differs from its last release.
CREATE TABLE IF NOT EXISTS sheet_revisions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id      INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    revision      TEXT    NOT NULL,
    released_on   TEXT,
    released_by   TEXT,
    description   TEXT,
    stage         TEXT,
    counters_json TEXT,
    snapshot_json TEXT
);

-- Project versions (Phase 11c part 3, design log §162 point 8b): the project's
-- own version (V1, V2 …), when, who, why, where it is in its numbering, and
-- the baseline — every sheet's revision at that moment (baseline_json).
CREATE TABLE IF NOT EXISTS project_versions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    version       TEXT    NOT NULL,
    released_on   TEXT,
    released_by   TEXT,
    description   TEXT,
    counters_json TEXT,
    baseline_json TEXT
);

-- ═══════════════════════════════════════════════════════════════════
-- SHEET VERSION HISTORY
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS sheet_versions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id     INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    version_num  INTEGER NOT NULL DEFAULT 1,
    author       TEXT,
    change_note  TEXT,
    data_json    TEXT,   -- JSON snapshot of the sheet at this version
    created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ═══════════════════════════════════════════════════════════════════
-- COMPONENT LIBRARY
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS components (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    component_type  TEXT    NOT NULL,  -- device, connector, wire, cable, splice, etc.
    sub_type        TEXT,              -- hv_connector, hv_cable, busbar, ferrule, etc.
    manufacturer    TEXT,
    part_number     TEXT,
    description     TEXT,
    attributes_json TEXT,              -- type-specific attributes as JSON
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    modified_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    -- The symbol layout it is drawn with; NULL = its symbol type's default (§129).
    symbol_layout_id INTEGER REFERENCES symbol_layouts(id) ON DELETE SET NULL,
    -- HV connectors: the connector of the same series whose Parts Assembly
    -- Table rows it shows as well (§131); not deletable while used.
    base_component_id INTEGER REFERENCES components(id) ON DELETE SET NULL,
    -- The company's own part number (§140), beside the manufacturer's; '' =
    -- none. Unique (ignoring case) when given; numbering is left to an ERP.
    internal_part_number TEXT NOT NULL DEFAULT '',
    -- A device's drawn symbol on logical sheets (§163); NULL = the generated box.
    -- Symbol pins that are named differently: attributes "symbol_pin_map".
    drawn_symbol_id INTEGER REFERENCES drawn_symbols(id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_components_internal_pn
    ON components(internal_part_number COLLATE NOCASE) WHERE internal_part_number <> '';

-- HV connectors' Parts Assembly Table (Phase 8b, design log §131): the parts
-- a connector is made of. Not library components; each is a BOM line.
CREATE TABLE IF NOT EXISTS hv_assembly_rows (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id    INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    role            TEXT    NOT NULL,                 -- housing, hv_terminal, shield_ring …
    part_number     TEXT    NOT NULL DEFAULT '',
    description     TEXT    NOT NULL DEFAULT '',
    quantity        REAL    NOT NULL DEFAULT 1,
    per             TEXT    NOT NULL DEFAULT 'connector' CHECK (per IN ('connector', 'cavity')),
    step            INTEGER NOT NULL DEFAULT 1,       -- assembly step
    note            TEXT    NOT NULL DEFAULT '',      -- torque, tool …
    -- An own row in place of a row of the base connector.
    replaces_row_id INTEGER REFERENCES hv_assembly_rows(id) ON DELETE SET NULL
);

-- Base rows a connector hides from its table.
-- Mating (Phase 8c-2, design log §137). component_mates: which connectors
-- may mate, decided in the library (stored once per pair, component_a <
-- component_b). connector_matings: the connectors drawn snapped together on
-- a logical sheet — worked out from the drawing whenever it changes, never
-- set by hand; nets pass through these pairs, pin by pin.
CREATE TABLE IF NOT EXISTS component_mates (
    component_a     INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    component_b     INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    PRIMARY KEY (component_a, component_b)
);

CREATE TABLE IF NOT EXISTS connector_matings (
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    placement_a     INTEGER NOT NULL REFERENCES placements(id) ON DELETE CASCADE,
    placement_b     INTEGER NOT NULL REFERENCES placements(id) ON DELETE CASCADE,
    PRIMARY KEY (placement_a, placement_b)
);

-- A test contact snapped onto a connector's pin on a logical sheet (§169): worked out from the drawing,
-- as connector_matings is; net derivation joins the contact's pin to that pin (matings.pin_aliases).
CREATE TABLE IF NOT EXISTS test_contact_links (
    sheet_id            INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    contact_placement   INTEGER NOT NULL PRIMARY KEY REFERENCES placements(id) ON DELETE CASCADE,
    target_placement    INTEGER NOT NULL REFERENCES placements(id) ON DELETE CASCADE,
    target_pin          INTEGER NOT NULL REFERENCES pins(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hv_assembly_hidden (
    component_id    INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    row_id          INTEGER NOT NULL REFERENCES hv_assembly_rows(id) ON DELETE CASCADE,
    PRIMARY KEY (component_id, row_id)
);

-- Symbol layouts (design log §125, §129): where a symbol's texts go. One per
-- type is its default; "Standard" (no changes) is every project's start.
CREATE TABLE IF NOT EXISTS symbol_layouts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol_type TEXT    NOT NULL,   -- connector, device, splice, sheet_port, net_label
    name        TEXT    NOT NULL,
    is_default  INTEGER NOT NULL DEFAULT 0,
    -- {text key: {shown, dx, dy, size, align}}; texts left out are unchanged
    texts       TEXT    NOT NULL DEFAULT '{}',
    UNIQUE(symbol_type, name)
);

CREATE TABLE IF NOT EXISTS pins (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id      INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    pin_number        TEXT    NOT NULL,
    pin_name          TEXT,
    gender            TEXT    CHECK (gender IN ('male','female','unspecified')),
    pin_type          TEXT,   -- signal, power, shield, ground
    x_offset_mm       REAL    NOT NULL DEFAULT 0,
    y_offset_mm       REAL    NOT NULL DEFAULT 0,
    terminal_group_id INTEGER REFERENCES terminal_groups(id) ON DELETE SET NULL,
    -- NULL: a library pin of the component. Set: a splice port belonging to
    -- that one instance (splices get ports as wires are drawn onto them).
    instance_id       INTEGER REFERENCES component_instances(id) ON DELETE CASCADE,
    -- Busbars (§136): a hole's stud size (M6, M8 …); '' for every other pin.
    stud_size         TEXT    NOT NULL DEFAULT '',
    -- Busbars (§137): a hole's position from the bar's end (mm, NULL = not
    -- given) and what it is for ("Main +", "Fuse feed").
    position_mm       REAL,
    purpose           TEXT    NOT NULL DEFAULT ''
);

-- Drawn symbols (Phase 11e part 2, §163): library entries of their own, shared by
-- parts (components.drawn_symbol_id); data_json as app/models/symbol.py.
CREATE TABLE IF NOT EXISTS drawn_symbols (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    description     TEXT,
    data_json       TEXT    NOT NULL,
    modified_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Company frames (Phase 11d, §164): a title block drawing and, per paper size, a
-- border with its zones — data_json as app/database/company_frames.py.
CREATE TABLE IF NOT EXISTS company_frames (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    data_json       TEXT    NOT NULL
);

-- A part's views from its manufacturer's STEP model (Phase 11e, §163):
-- fixed pictures (app/cad/view_geometry.py), one per view name.
CREATE TABLE IF NOT EXISTS component_views (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id    INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    view            TEXT    NOT NULL,   -- top | bottom | pin_side | cable_side | left | right
    lines           BLOB    NOT NULL,   -- zlib-packed JSON polylines, mm, y down, from (0, 0)
    width_mm        REAL    NOT NULL,
    height_mm       REAL    NOT NULL,
    look_json       TEXT,               -- [x, y, z] it is seen from, in the model's axes
    up_json         TEXT,               -- [x, y, z] up on the picture
    attach_json     TEXT,               -- a top view: [x, y, dx, dy] where a segment meets it
    source          TEXT,               -- the STEP file's name
    UNIQUE (component_id, view)
);

-- Its 3D display model (§163): the mesh, not the STEP file.
CREATE TABLE IF NOT EXISTS component_models (
    component_id    INTEGER PRIMARY KEY REFERENCES components(id) ON DELETE CASCADE,
    vertices        BLOB    NOT NULL,   -- zlib-packed float32 x, y, z (mm)
    triangles       BLOB    NOT NULL,   -- zlib-packed uint32 vertex indices, three per triangle
    size_json       TEXT,               -- [x, y, z] mm
    source          TEXT
);

CREATE TABLE IF NOT EXISTS symbols (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id    INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    slot_index      INTEGER NOT NULL DEFAULT 0,
    slot_name       TEXT,
    dxf_data        TEXT,   -- DXF content as text
    pin_coverage    TEXT,   -- JSON array of pin_ids covered by this slot
    width_mm        REAL    NOT NULL DEFAULT 10.0,
    height_mm       REAL    NOT NULL DEFAULT 10.0
);

-- ═══════════════════════════════════════════════════════════════════
-- TERMINAL GROUPS
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS terminal_groups (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    name                  TEXT    NOT NULL UNIQUE,
    description           TEXT,
    connector_family_ref  TEXT,
    cavity_plug_part_num  TEXT
);

CREATE TABLE IF NOT EXISTS terminal_group_entries (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id              INTEGER NOT NULL REFERENCES terminal_groups(id) ON DELETE CASCADE,
    terminal_component_id INTEGER NOT NULL REFERENCES components(id),
    min_cross_section_mm2 REAL    NOT NULL,
    max_cross_section_mm2 REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS terminal_group_seals (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id              INTEGER NOT NULL REFERENCES terminal_groups(id) ON DELETE CASCADE,
    min_wire_diameter_mm  REAL    NOT NULL,
    max_wire_diameter_mm  REAL    NOT NULL,
    seal_part_number      TEXT    NOT NULL
);

-- ═══════════════════════════════════════════════════════════════════
-- COMPONENT INSTANCES  (placed in the project)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS component_instances (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id    INTEGER NOT NULL REFERENCES components(id),
    designation     TEXT,   -- K1, X4, SP1, etc.
    level           TEXT,
    location        TEXT,
    section_id      INTEGER REFERENCES vehicle_sections(id) ON DELETE SET NULL,
    harness_id      INTEGER REFERENCES harnesses(id) ON DELETE SET NULL,
    loom_id         INTEGER,  -- FK to looms, set later
    instance_state  TEXT    NOT NULL DEFAULT 'normal'
                            CHECK (instance_state IN ('normal','orphaned','unplaced')),
    notes           TEXT,
    -- Busbars (§136): also listed in this harness's BOM (delivered with it); NULL = not.
    bom_harness_id  INTEGER REFERENCES harnesses(id) ON DELETE SET NULL,
    -- Parts (§141): a device's built-in connector, its attached cable's end
    -- connector, a device assembly's fitted connector, a cable assembly's end:
    -- the item it belongs to, its slot there (X1 → A1-X1) and what it is.
    parent_instance_id INTEGER REFERENCES component_instances(id) ON DELETE CASCADE,
    part_slot       TEXT    NOT NULL DEFAULT '',
    part_role       TEXT    NOT NULL DEFAULT '',
    -- A device placed as a device assembly (§141): the assembly component.
    assembly_component_id INTEGER REFERENCES components(id) ON DELETE SET NULL,
    -- A device's value and rating on this item (§175): NULL = its part's
    -- (attributes "value" / "rating"); show_value 0 = not drawn on the sheet.
    value           TEXT,
    rating          TEXT,
    show_value      INTEGER NOT NULL DEFAULT 1,
    -- A test contact's chosen pin (§176): a terminal from the library, drawn
    -- (its part number) under the contact when show_pin is 1.
    pin_terminal_id INTEGER REFERENCES components(id) ON DELETE SET NULL,
    show_pin        INTEGER NOT NULL DEFAULT 0
);

-- An instance belongs to a vehicle section OR a harness, never both (e.g. a
-- connector terminating a harness is part of that harness, not a section).
-- Enforced by triggers rather than a table CHECK so it also applies to
-- project files created before this rule existed. The UPDATE normalises any
-- legacy rows that had both set, keeping the harness (the more specific
-- assignment) — it must run before the triggers exist.
UPDATE component_instances SET section_id = NULL
 WHERE section_id IS NOT NULL AND harness_id IS NOT NULL;

CREATE TRIGGER IF NOT EXISTS trg_instance_assignment_insert
BEFORE INSERT ON component_instances
WHEN NEW.section_id IS NOT NULL AND NEW.harness_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'instance cannot belong to both a vehicle section and a harness');
END;

CREATE TRIGGER IF NOT EXISTS trg_instance_assignment_update
BEFORE UPDATE OF section_id, harness_id ON component_instances
WHEN NEW.section_id IS NOT NULL AND NEW.harness_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'instance cannot belong to both a vehicle section and a harness');
END;

-- ═══════════════════════════════════════════════════════════════════
-- PLACEMENTS  (graphical positions on sheets)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS placements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    instance_id     INTEGER NOT NULL REFERENCES component_instances(id) ON DELETE CASCADE,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    x_mm            REAL    NOT NULL DEFAULT 0,
    y_mm            REAL    NOT NULL DEFAULT 0,
    rotation_deg    REAL    NOT NULL DEFAULT 0,
    mirror_x        INTEGER NOT NULL DEFAULT 0,
    mirror_y        INTEGER NOT NULL DEFAULT 0,
    is_main         INTEGER NOT NULL DEFAULT 0,
    symbol_slot     INTEGER NOT NULL DEFAULT 0,
    -- Per-instance size override (NULL = use the component symbol's default
    -- width/height). Lets one placement be resized on canvas without
    -- affecting every other placement of the same component.
    width_override_mm  REAL,
    height_override_mm REAL,
    -- A device's pin layout in this drawing (§142), else the library's:
    -- {"pins": {"1": ["left", 6.0]}, "parts": {"X1": ["right", 10.0]}} —
    -- the side and the distance along it (mm from its top / left end) of each
    -- pin and of each built-in connector's middle.
    pin_layout_json    TEXT
);

-- ═══════════════════════════════════════════════════════════════════
-- NETS
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS nets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    sheet_id    INTEGER REFERENCES sheets(id) ON DELETE CASCADE,  -- NULL = project-wide
    color       TEXT,   -- optional override color
    -- Where the name came from: 'auto' (Net1, Net2…), 'label' (the sheet
    -- ports on its wires; net labels only show a net, design log §126) or
    -- 'user' (typed in Wire Properties or into a label; kept until changed).
    name_source TEXT    NOT NULL DEFAULT 'auto'
                        CHECK (name_source IN ('auto','label','user')),
    UNIQUE(name, sheet_id)
);

CREATE TABLE IF NOT EXISTS wire_connections (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    net_id                INTEGER NOT NULL REFERENCES nets(id) ON DELETE CASCADE,
    sheet_id              INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    from_instance_id      INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
    from_pin_id           INTEGER REFERENCES pins(id) ON DELETE SET NULL,
    to_instance_id        INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
    to_pin_id             INTEGER REFERENCES pins(id) ON DELETE SET NULL,
    wire_type_id          INTEGER REFERENCES components(id) ON DELETE SET NULL,
    expected_current_a    REAL,   -- design load current, used for capacity enforcement
    -- Each end of the connection can resolve to a different terminal
    -- (auto-picked from that pin's Terminal Group, or manually overridden).
    from_terminal_id      INTEGER REFERENCES components(id) ON DELETE SET NULL,
    from_terminal_source  TEXT    NOT NULL DEFAULT 'none'
                                  CHECK (from_terminal_source IN ('auto','manual','none')),
    to_terminal_id        INTEGER REFERENCES components(id) ON DELETE SET NULL,
    to_terminal_source    TEXT    NOT NULL DEFAULT 'none'
                                  CHECK (to_terminal_source IN ('auto','manual','none')),
    -- Harness the wire belongs to. 'auto': derived when read from the
    -- harness of the connectors at its ends (harness_id unused). 'manual':
    -- harness_id as chosen, NULL meaning deliberately in no harness.
    harness_id            INTEGER REFERENCES harnesses(id) ON DELETE SET NULL,
    harness_source        TEXT    NOT NULL DEFAULT 'auto'
                                  CHECK (harness_source IN ('auto','manual')),
    -- Wire ID number (shown as W001…): one per physical wire, so the parts of a
    -- wire joined through sheet ports share it. Assigned by app/database/wires.py.
    wire_number           INTEGER,
    -- Length typed by the engineer for a wire that gets none from segments
    -- (a jumper: both ends on one connector). NULL = the project default,
    -- flagged "Default — verify". Kept on every part of a port-joined wire.
    length_mm             REAL,
    -- Pre-wired (§141): a conductor of a device's attached cable or of a cable
    -- assembly, made with it and locked; NULL for a wire drawn by hand.
    owner_instance_id     INTEGER REFERENCES component_instances(id) ON DELETE CASCADE,
    -- An extension (§145): a wire the user drew from a flying lead's loose end to a
    -- connector fitted to the same device. Owned by the device (owner_instance_id)
    -- like its leads — in no harness, BOM or Wire List — but not locked: it is
    -- edited like any wire, and its length is typed (length_mm).
    extension             INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS terminal_assignment_log (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    wire_connection_id  INTEGER NOT NULL REFERENCES wire_connections(id) ON DELETE CASCADE,
    end                 TEXT    NOT NULL CHECK (end IN ('from','to')),
    old_terminal_id     INTEGER REFERENCES components(id) ON DELETE SET NULL,
    new_terminal_id     INTEGER REFERENCES components(id) ON DELETE SET NULL,
    source              TEXT    NOT NULL CHECK (source IN ('auto','manual')),
    note                TEXT,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS net_labels (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id    INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    net_name    TEXT    NOT NULL,
    x_mm        REAL    NOT NULL DEFAULT 0,
    y_mm        REAL    NOT NULL DEFAULT 0,
    rotation    REAL    NOT NULL DEFAULT 0,
    -- This label's / port's own text size factor; NULL = its sheet's.
    text_scale  REAL,
    -- Net labels: show the wire's ID and type beside the net name (refined style).
    show_info   INTEGER NOT NULL DEFAULT 1,
    -- Sheet ports: the far side shows the matching ports' zones ('zone') or the
    -- port name ('name'; design log §121).
    port_shows  TEXT    NOT NULL DEFAULT 'name'
);

-- T-junctions on logical sheets: wires whose paths pass through the point
-- are one net. Created deliberately (a wire ended on another wire's middle);
-- wires that merely touch, overlap or cross are not joined.
CREATE TABLE IF NOT EXISTS junctions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id    INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    x_mm        REAL    NOT NULL,
    y_mm        REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS wire_segments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    connection_id   INTEGER REFERENCES wire_connections(id) ON DELETE SET NULL,
    points_json     TEXT    NOT NULL  -- JSON array of {x, y} points
);

-- ═══════════════════════════════════════════════════════════════════
-- HARNESS TOPOLOGY  (harness sheet objects)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS harness_nodes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    harness_id      INTEGER NOT NULL REFERENCES harnesses(id) ON DELETE CASCADE,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    node_type       TEXT    NOT NULL
                            CHECK (node_type IN ('connector','breakout','splice','device')),
    instance_id     INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
    label           TEXT,
    x_mm            REAL    NOT NULL DEFAULT 0,
    y_mm            REAL    NOT NULL DEFAULT 0,
    -- Splice nodes: where along the top-level segment they sit (0…1 from its
    -- from-node), so they stay on it when its end nodes move.
    position        REAL,
    -- A connector or device shown by its top view (§163): 1 = seen from the other face (Flip).
    view_flip       INTEGER NOT NULL DEFAULT 0,
    -- Turned by hand (§177): the angle (degrees, y down) its cable side faces; NULL = never turned.
    hand_angle      REAL
);

CREATE TABLE IF NOT EXISTS harness_segments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    harness_id      INTEGER NOT NULL REFERENCES harnesses(id) ON DELETE CASCADE,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    from_node_id    INTEGER NOT NULL REFERENCES harness_nodes(id) ON DELETE CASCADE,
    to_node_id      INTEGER NOT NULL REFERENCES harness_nodes(id) ON DELETE CASCADE,
    label           TEXT,   -- designator: S1, S2…
    length_mm       REAL,   -- typed by the engineer; NULL = not set yet
    parent_id       INTEGER REFERENCES harness_segments(id) ON DELETE SET NULL,
    points_json     TEXT    -- JSON array of {x,y} waypoints for curved routing
);

-- A component instance appears at most once on a harness sheet.
CREATE UNIQUE INDEX IF NOT EXISTS idx_harness_nodes_instance
    ON harness_nodes(sheet_id, instance_id) WHERE instance_id IS NOT NULL;

-- Harness accessories placed on harness sheets (Phase 7a, app/models/accessory.py).
-- span: path_json = top-level segment ids in order from start_node_id, with
--       start / end offsets (mm when known, else the clicked fraction);
-- point: on segment_id, offset from node_id; splitter: at breakout node_id.
-- (The Phase 1 harness_accessories table further down is not used.)
CREATE TABLE IF NOT EXISTS accessory_placements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    harness_id      INTEGER NOT NULL REFERENCES harnesses(id) ON DELETE CASCADE,
    component_id    INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    kind            TEXT    NOT NULL CHECK (kind IN ('span','point','splitter')),
    path_json       TEXT,
    start_node_id   INTEGER REFERENCES harness_nodes(id) ON DELETE SET NULL,
    start_offset_mm REAL,
    start_frac      REAL    NOT NULL DEFAULT 0,
    end_offset_mm   REAL,
    end_frac        REAL    NOT NULL DEFAULT 0,
    segment_id      INTEGER REFERENCES harness_segments(id) ON DELETE CASCADE,
    node_id         INTEGER REFERENCES harness_nodes(id) ON DELETE CASCADE,
    offset_mm       REAL,
    offset_frac     REAL    NOT NULL DEFAULT 0,
    layers          INTEGER NOT NULL DEFAULT 1,
    text            TEXT
);

-- Wire IDs given by hand (design log §110, §111): this wire number's ID
-- instead of W001. Keyed by number, so a part split off later gets its own
-- automatic ID. Unique per harness (checked in wires.py), not in the project.
CREATE TABLE IF NOT EXISTS wire_names (
    wire_number INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL
);

-- Multi-core / HV cables (Phase 8a): a cable (shown C001 …) of a cable type;
-- wires are its conductors (cable_conductors: every part of a port-joined
-- wire); cable_markers are the ovals across its wires on a logical sheet.
CREATE TABLE IF NOT EXISTS cables (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cable_number  INTEGER NOT NULL,
    component_id  INTEGER REFERENCES components(id) ON DELETE SET NULL,
    name          TEXT,   -- an ID given by hand instead of C001 (unique per harness)
    -- A device's attached cable or a cable assembly's cable (§141): its item.
    owner_instance_id INTEGER REFERENCES component_instances(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cable_conductors (
    connection_id INTEGER PRIMARY KEY REFERENCES wire_connections(id) ON DELETE CASCADE,
    cable_id      INTEGER NOT NULL REFERENCES cables(id) ON DELETE CASCADE,
    conductor_no  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS cable_markers (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    cable_id  INTEGER NOT NULL REFERENCES cables(id) ON DELETE CASCADE,
    sheet_id  INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    x_mm      REAL    NOT NULL,
    y_mm      REAL    NOT NULL
);

-- Connector wiring tables on harness sheets (Phase 6c): one per connector
-- node, filled live from the project's connections. x/y is the table's
-- top-left corner; scale enlarges the whole table (text included); columns
-- is a comma list of the visible column keys (NULL = the default set).
CREATE TABLE IF NOT EXISTS wiring_tables (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    node_id         INTEGER NOT NULL UNIQUE REFERENCES harness_nodes(id) ON DELETE CASCADE,
    x_mm            REAL    NOT NULL DEFAULT 0,
    y_mm            REAL    NOT NULL DEFAULT 0,
    scale           REAL    NOT NULL DEFAULT 1.0,
    columns         TEXT
);

-- Markups (§182): shapes and text drawn on a sheet, not part of the electrical design.
-- line / arrow: from (x1, y1) to (x2, y2), the arrow head at (x2, y2); rect / ellipse:
-- two opposite corners; text: its top left at (x1, y1), turned by angle (degrees).
-- colour / line are names (markup_queries.COLOURS / WIDTHS); z orders them.
CREATE TABLE IF NOT EXISTS sheet_markups (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    kind            TEXT    NOT NULL CHECK (kind IN ('line','arrow','rect','ellipse','text')),
    x1_mm           REAL    NOT NULL DEFAULT 0,
    y1_mm           REAL    NOT NULL DEFAULT 0,
    x2_mm           REAL    NOT NULL DEFAULT 0,
    y2_mm           REAL    NOT NULL DEFAULT 0,
    colour          TEXT    NOT NULL DEFAULT 'red',
    line            TEXT    NOT NULL DEFAULT 'medium',
    dashed          INTEGER NOT NULL DEFAULT 0,
    fill            INTEGER NOT NULL DEFAULT 0,
    text            TEXT    NOT NULL DEFAULT '',
    text_mm         REAL    NOT NULL DEFAULT 3.5,
    bold            INTEGER NOT NULL DEFAULT 0,
    angle           REAL    NOT NULL DEFAULT 0,
    z               INTEGER NOT NULL DEFAULT 0
);

-- A connector's other views on its harness sheet (Phase 11e, §163): the pin side
-- (or cable side) view beside its node — a second instance of the connector.
CREATE TABLE IF NOT EXISTS harness_view_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    node_id         INTEGER NOT NULL REFERENCES harness_nodes(id) ON DELETE CASCADE,
    view            TEXT    NOT NULL,
    x_mm            REAL    NOT NULL DEFAULT 0,
    y_mm            REAL    NOT NULL DEFAULT 0,
    scale           REAL    NOT NULL DEFAULT 1.0,
    UNIQUE (node_id, view)
);

CREATE TABLE IF NOT EXISTS harness_accessories (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    segment_id        INTEGER NOT NULL REFERENCES harness_segments(id) ON DELETE CASCADE,
    component_id      INTEGER NOT NULL REFERENCES components(id),
    acc_type          TEXT    NOT NULL,
    start_offset_mm   REAL,  -- span accessories
    end_offset_mm     REAL,  -- span accessories
    position_offset_mm REAL, -- point accessories
    config_json       TEXT   -- accessory-specific config (e.g. splitter port sizes)
);

-- ═══════════════════════════════════════════════════════════════════
-- LOOMS  (on-the-fly wire grouping under harnesses)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS looms (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    harness_id  INTEGER NOT NULL REFERENCES harnesses(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS loom_members (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    loom_id         INTEGER NOT NULL REFERENCES looms(id) ON DELETE CASCADE,
    connection_id   INTEGER NOT NULL REFERENCES wire_connections(id) ON DELETE CASCADE,
    UNIQUE(loom_id, connection_id)
);

-- ═══════════════════════════════════════════════════════════════════
-- USERS  (stub for Phase 10 multi-user)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS users (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    username            TEXT    NOT NULL UNIQUE,
    role                TEXT    NOT NULL DEFAULT 'engineer'
                                CHECK (role IN ('viewer','engineer','admin')),
    db_restricted       INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sheet_locks (
    sheet_id    INTEGER PRIMARY KEY REFERENCES sheets(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    locked_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ═══════════════════════════════════════════════════════════════════
-- MODULES  (stub for Phase 11)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS modules (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid            TEXT    NOT NULL UNIQUE,
    name            TEXT    NOT NULL,
    version_major   INTEGER NOT NULL DEFAULT 1,
    version_minor   INTEGER NOT NULL DEFAULT 0,
    import_date     TEXT    NOT NULL DEFAULT (datetime('now')),
    prefix          TEXT,
    source_path     TEXT
);
"""


def get_schema_sql() -> str:
    """Return the complete schema SQL string."""
    return SCHEMA_SQL
