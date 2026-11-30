# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — project file schema migrations.

The schema script (schema.py) only creates tables that are missing; it never
changes a table that already exists. Columns added to existing tables after a
project file was created therefore have to be added here, as numbered steps.

The file's schema version is stored in SQLite's ``PRAGMA user_version``
(mirrored into ``project_info.schema_version`` for display). Version 0 means
the file predates versioning.

Adding a migration:
  1. Change the table definition in schema.py (that is what new files get).
  2. Write ``_migrate_to_N`` below, bringing a version N-1 file to the same
     shape, and add it to MIGRATIONS.
  3. Bump SCHEMA_VERSION to N.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Callable

SCHEMA_VERSION = 41


class SchemaVersionError(RuntimeError):
    """The project file was written by a newer version of Dendrite HELMS."""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def _add_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    """ALTER TABLE ... ADD COLUMN, skipped if the column is already there."""
    if _table_exists(conn, table) and column not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


# ── Migrations ────────────────────────────────────────────────────────────────
# Each step runs inside one transaction with foreign keys off. Unversioned
# (version 0) files are treated as version 1: they differ from each other only
# in which Phase 4–5 columns they already have, so every step is idempotent.

def _migrate_to_2(conn: sqlite3.Connection) -> None:
    """Phase 4–5 columns on placements, pins and wire_connections."""
    _add_column(conn, "placements", "mirror_y", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "placements", "width_override_mm", "REAL")
    _add_column(conn, "placements", "height_override_mm", "REAL")
    _add_column(
        conn, "pins", "terminal_group_id",
        "INTEGER REFERENCES terminal_groups(id) ON DELETE SET NULL",
    )

    if not _table_exists(conn, "wire_connections"):
        return
    old_cols = _columns(conn, "wire_connections")
    if "terminal_override" not in old_cols and "from_terminal_id" in old_cols:
        return  # already current

    # The early single terminal_override/assignment_source pair is replaced
    # by per-end terminal columns. SQLite cannot drop a foreign-key column, so
    # the table is rebuilt. A legacy override is kept as a manual override on
    # the "from" end (the old schema did not record which end it applied to).
    # The new table is built under a temporary name and renamed last: renaming
    # the *old* table would also repoint other tables' foreign keys at it.
    conn.execute(
        """
        CREATE TABLE _wire_connections_new (
            id                    INTEGER PRIMARY KEY AUTOINCREMENT,
            net_id                INTEGER NOT NULL REFERENCES nets(id) ON DELETE CASCADE,
            sheet_id              INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
            from_instance_id      INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
            from_pin_id           INTEGER REFERENCES pins(id) ON DELETE SET NULL,
            to_instance_id        INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
            to_pin_id             INTEGER REFERENCES pins(id) ON DELETE SET NULL,
            wire_type_id          INTEGER REFERENCES components(id) ON DELETE SET NULL,
            expected_current_a    REAL,
            from_terminal_id      INTEGER REFERENCES components(id) ON DELETE SET NULL,
            from_terminal_source  TEXT    NOT NULL DEFAULT 'none'
                                          CHECK (from_terminal_source IN ('auto','manual','none')),
            to_terminal_id        INTEGER REFERENCES components(id) ON DELETE SET NULL,
            to_terminal_source    TEXT    NOT NULL DEFAULT 'none'
                                          CHECK (to_terminal_source IN ('auto','manual','none'))
        )
        """
    )
    has_override = "terminal_override" in old_cols
    conn.execute(
        f"""
        INSERT INTO _wire_connections_new
            (id, net_id, sheet_id, from_instance_id, from_pin_id,
             to_instance_id, to_pin_id, wire_type_id,
             from_terminal_id, from_terminal_source)
        SELECT id, net_id, sheet_id, from_instance_id, from_pin_id,
               to_instance_id, to_pin_id, wire_type_id,
               {"terminal_override" if has_override else "NULL"},
               {"CASE WHEN terminal_override IS NULL THEN 'none' ELSE 'manual' END"
                if has_override else "'none'"}
        FROM wire_connections
        """
    )
    conn.execute("DROP TABLE wire_connections")
    conn.execute("ALTER TABLE _wire_connections_new RENAME TO wire_connections")


def _migrate_to_3(conn: sqlite3.Connection) -> None:
    """nets.name_source, so names typed in Wire Properties survive re-derivation."""
    if not _table_exists(conn, "nets") or "name_source" in _columns(conn, "nets"):
        return
    conn.execute(
        "ALTER TABLE nets ADD COLUMN name_source TEXT NOT NULL DEFAULT 'auto' "
        "CHECK (name_source IN ('auto','label','user'))"
    )
    # Nets named like a label on their sheet came from labels. Any other
    # non-"NetN" name can only have been set deliberately, so keep it.
    conn.execute(
        """
        UPDATE nets SET name_source = 'label'
        WHERE EXISTS (SELECT 1 FROM net_labels nl
                      WHERE nl.sheet_id = nets.sheet_id AND nl.net_name = nets.name)
        """
    )
    conn.execute(
        """
        UPDATE nets SET name_source = 'user'
        WHERE name_source = 'auto' AND name NOT GLOB 'Net[0-9]*'
        """
    )


def _migrate_to_4(conn: sqlite3.Connection) -> None:
    """wire_connections.harness_id / harness_source (wires belong to harnesses)."""
    _add_column(conn, "wire_connections", "harness_id",
                "INTEGER REFERENCES harnesses(id) ON DELETE SET NULL")
    _add_column(conn, "wire_connections", "harness_source",
                "TEXT NOT NULL DEFAULT 'auto' CHECK (harness_source IN ('auto','manual'))")


def _migrate_to_5(conn: sqlite3.Connection) -> None:
    """Harness sheets (Phase 6): sheet → harness link, 1:1 scale, segment designators."""
    _add_column(conn, "sheets", "harness_id",
                "INTEGER REFERENCES harnesses(id) ON DELETE SET NULL")
    _add_column(conn, "sheets", "true_scale", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "sheets", "scale_check", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "harness_segments", "label", "TEXT")


def _migrate_to_6(conn: sqlite3.Connection) -> None:
    """Splices (Phase 6b): per-instance splice ports, splice positions on segments."""
    _add_column(conn, "pins", "instance_id",
                "INTEGER REFERENCES component_instances(id) ON DELETE CASCADE")
    _add_column(conn, "harness_nodes", "position", "REAL")
    if _table_exists(conn, "project_settings"):
        conn.execute("INSERT OR IGNORE INTO project_settings VALUES ('subsegment_lengths', 'enforce')")


def _migrate_to_7(conn: sqlite3.Connection) -> None:
    """Separate snap grid for wire points (per-sheet override)."""
    _add_column(conn, "sheets", "wire_snap_grid_mm", "REAL")


def _migrate_to_8(conn: sqlite3.Connection) -> None:
    """Explicit T-junctions (the schema script creates the table; nothing to convert)."""


def _migrate_to_9(conn: sqlite3.Connection) -> None:
    """Wire ID numbers (W001…); assigned when first needed."""
    _add_column(conn, "wire_connections", "wire_number", "INTEGER")


def _migrate_to_10(conn: sqlite3.Connection) -> None:
    """Jumper lengths typed by hand (Phase 6c); wiring_tables comes from the schema script."""
    _add_column(conn, "wire_connections", "length_mm", "REAL")


def _migrate_to_11(conn: sqlite3.Connection) -> None:
    """Per-sheet toggles for jumper loops and wiring table leader lines."""
    _add_column(conn, "sheets", "show_jumper_loops", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "sheets", "show_table_leaders", "INTEGER NOT NULL DEFAULT 1")


def _migrate_to_12(conn: sqlite3.Connection) -> None:
    """Text size per sheet and per label / port."""
    _add_column(conn, "sheets", "text_scale", "REAL")
    _add_column(conn, "net_labels", "text_scale", "REAL")


def _migrate_to_13(conn: sqlite3.Connection) -> None:
    """Net labels: show / hide the wire info beside the net name."""
    _add_column(conn, "net_labels", "show_info", "INTEGER NOT NULL DEFAULT 1")


def _migrate_to_14(conn: sqlite3.Connection) -> None:
    """Harness accessories (the schema script creates accessory_placements; nothing to convert)."""


def _migrate_to_15(conn: sqlite3.Connection) -> None:
    """Multi-core / HV cables (the schema script creates cables, cable_conductors, cable_markers)."""


def _migrate_to_16(conn: sqlite3.Connection) -> None:
    """Wire IDs given by hand (the schema script creates wire_names; nothing to convert)."""


def _migrate_to_17(conn: sqlite3.Connection) -> None:
    """
    IDs unique per harness, not in the project (design log §111): wire_names
    loses its UNIQUE name (rebuilt), cables get a name of their own.
    """
    if _table_exists(conn, "wire_names"):
        conn.execute("CREATE TABLE wire_names_new (wire_number INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.execute("INSERT INTO wire_names_new (wire_number, name) SELECT wire_number, name FROM wire_names")
        conn.execute("DROP TABLE wire_names")
        conn.execute("ALTER TABLE wire_names_new RENAME TO wire_names")
    if _table_exists(conn, "cables"):
        _add_column(conn, "cables", "name", "TEXT")


def _migrate_to_18(conn: sqlite3.Connection) -> None:
    """
    A sheet port's port name no longer stands in for its net (design log
    §118): ports with no net of their own get their port name as net, the
    net they named before, so nothing changes in an existing project.
    """
    if not _table_exists(conn, "net_labels"):
        return
    for row_id, encoded in conn.execute(
            "SELECT id, net_name FROM net_labels WHERE net_name LIKE 'PORT:%'").fetchall():
        parts = encoded[len("PORT:"):].split(":", 2)
        if len(parts) == 3 and not parts[2].strip() and parts[1].strip():
            conn.execute("UPDATE net_labels SET net_name = ? WHERE id = ?",
                         (f"PORT:{parts[0]}:{parts[1]}:{parts[1]}", row_id))


def _migrate_to_19(conn: sqlite3.Connection) -> None:
    """Sheet numbers (design log §120): existing sheets get 1, 2, 3 … in the Sheet tree's order."""
    if not _table_exists(conn, "sheets"):
        return
    _add_column(conn, "sheets", "number", "TEXT")
    ids = [r[0] for r in conn.execute("SELECT id FROM sheets ORDER BY order_index, id")]
    for k, sid in enumerate(ids, start=1):
        conn.execute("UPDATE sheets SET number = ? WHERE id = ? AND number IS NULL", (str(k), sid))


def _migrate_to_20(conn: sqlite3.Connection) -> None:
    """Sheet ports show the matching ports' zones or their name (§121); existing ones: the name."""
    _add_column(conn, "net_labels", "port_shows", "TEXT NOT NULL DEFAULT 'name'")


def _migrate_to_21(conn: sqlite3.Connection) -> None:
    """
    Net labels only show their net (design log §126). A label with a name of
    its own becomes a showing label, and the net it named keeps that name as
    a given one ('user'), so nets joined by labels stay joined and keep their
    names. Nets named only by sheet ports stay 'label'.
    """
    if not (_table_exists(conn, "net_labels") and _table_exists(conn, "nets")):
        return
    conn.execute(
        """
        UPDATE nets SET name_source = 'user'
        WHERE name_source = 'label'
        AND EXISTS (SELECT 1 FROM net_labels nl
                    WHERE nl.sheet_id = nets.sheet_id AND nl.net_name = nets.name)
        """
    )
    conn.execute("UPDATE net_labels SET net_name = '' WHERE net_name NOT LIKE 'PORT:%'")


def _migrate_to_22(conn: sqlite3.Connection) -> None:
    """
    Symbol layouts (design log §129): a component's choice of layout. The
    symbol_layouts table comes with the schema, and every type then gets a
    "Standard" layout drawing exactly the look before, so nothing changes.
    """
    if _table_exists(conn, "components"):
        _add_column(conn, "components", "symbol_layout_id",
                    "INTEGER REFERENCES symbol_layouts(id) ON DELETE SET NULL")


def _migrate_to_23(conn: sqlite3.Connection) -> None:
    """
    HV connectors (Phase 8b, design log §131): a connector's base connector.
    The Parts Assembly Table's tables come with the schema; existing HV
    connectors start without rows.
    """
    if _table_exists(conn, "components"):
        _add_column(conn, "components", "base_component_id",
                    "INTEGER REFERENCES components(id) ON DELETE SET NULL")


def _migrate_to_24(conn: sqlite3.Connection) -> None:
    """
    Busbars (Phase 8c-1, design log §136): a hole's stud size on its pin, and
    a busbar's "also in harness BOM" choice. Nothing changes for existing items.
    """
    _add_column(conn, "pins", "stud_size", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "component_instances", "bom_harness_id",
                "INTEGER REFERENCES harnesses(id) ON DELETE SET NULL")


def _migrate_to_25(conn: sqlite3.Connection) -> None:
    """
    Busbar holes' position and purpose; mating (Phase 8c-2, design log §137).
    The mating tables come with the schema. Connectors already drawn snapped
    together are found when the project is opened (they need the drawing):
    'matings_from_sheets' asks for that once, and adds those pairs to their
    components' Mates with lists so they stay mated.
    """
    _add_column(conn, "pins", "position_mm", "REAL")
    _add_column(conn, "pins", "purpose", "TEXT NOT NULL DEFAULT ''")
    if _table_exists(conn, "project_settings"):
        conn.execute("INSERT OR REPLACE INTO project_settings (key, value) VALUES ('matings_from_sheets', '1')")


def _migrate_to_26(conn: sqlite3.Connection) -> None:
    """Every library component can have an internal part number (design log §140); none yet."""
    _add_column(conn, "components", "internal_part_number", "TEXT NOT NULL DEFAULT ''")


def _migrate_to_27(conn: sqlite3.Connection) -> None:
    """
    Devices, cable assemblies and device assemblies (Phase 8c-3, design log
    §141): an item's parts (parent, slot, role), a device placed as a device
    assembly, pre-wired conductors and their cables. Nothing changes for
    existing items.
    """
    _add_column(conn, "component_instances", "parent_instance_id",
                "INTEGER REFERENCES component_instances(id) ON DELETE CASCADE")
    _add_column(conn, "component_instances", "part_slot", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "component_instances", "part_role", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "component_instances", "assembly_component_id",
                "INTEGER REFERENCES components(id) ON DELETE SET NULL")
    _add_column(conn, "wire_connections", "owner_instance_id",
                "INTEGER REFERENCES component_instances(id) ON DELETE CASCADE")
    _add_column(conn, "cables", "owner_instance_id",
                "INTEGER REFERENCES component_instances(id) ON DELETE CASCADE")


def _migrate_to_28(conn: sqlite3.Connection) -> None:
    """A device's pin layout per drawing (design log §142); none yet: the library's applies."""
    _add_column(conn, "placements", "pin_layout_json", "TEXT")


def _migrate_to_29(conn: sqlite3.Connection) -> None:
    """Extension wires of a device's flying leads (design log §145, §148); none yet."""
    _add_column(conn, "wire_connections", "extension", "INTEGER NOT NULL DEFAULT 0")


def _migrate_to_30(conn: sqlite3.Connection) -> None:
    """
    The title block (Phase 11a, design log §159): per sheet whether it and the
    frame are shown, and the dates beside drawn / checked / approved by. Sheets
    made before this show no title block until it is switched on.
    """
    _add_column(conn, "sheets", "show_title_block", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "sheets", "show_frame", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "sheets", "drawn_date", "TEXT")
    _add_column(conn, "sheets", "checked_date", "TEXT")
    _add_column(conn, "sheets", "approved_date", "TEXT")


def _migrate_to_31(conn: sqlite3.Connection) -> None:
    """
    Revisions (Phase 11b, design log §160): a sheet's releases with what it
    showed at each. No sheet has been released yet — every sheet said "A"
    from the day it was made — so all become drafts (revision '').
    """
    conn.execute("""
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
        )""")
    _add_column(conn, "sheets", "revision_open", "INTEGER NOT NULL DEFAULT 0")
    conn.execute("UPDATE sheets SET revision = ''")


def _migrate_to_32(conn: sqlite3.Connection) -> None:
    """Project versions (Phase 11c part 3, design log §162 point 8b): each with its baseline of sheet revisions."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_versions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            version       TEXT    NOT NULL,
            released_on   TEXT,
            released_by   TEXT,
            description   TEXT,
            counters_json TEXT,
            baseline_json TEXT
        )""")


def _migrate_to_33(conn: sqlite3.Connection) -> None:
    """
    Views and 3D models from STEP files (Phase 11e, design log §163): a part's
    views and its display model, a node's Flip, a connector's other views on
    its harness sheet. No part has any yet: everything looks as before.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS component_views (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            component_id  INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
            view          TEXT    NOT NULL,
            lines         BLOB    NOT NULL,
            width_mm      REAL    NOT NULL,
            height_mm     REAL    NOT NULL,
            look_json     TEXT,
            up_json       TEXT,
            attach_json   TEXT,
            source        TEXT,
            UNIQUE (component_id, view)
        )""")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS component_models (
            component_id  INTEGER PRIMARY KEY REFERENCES components(id) ON DELETE CASCADE,
            vertices      BLOB    NOT NULL,
            triangles     BLOB    NOT NULL,
            size_json     TEXT,
            source        TEXT
        )""")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS harness_view_items (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            sheet_id  INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
            node_id   INTEGER NOT NULL REFERENCES harness_nodes(id) ON DELETE CASCADE,
            view      TEXT    NOT NULL,
            x_mm      REAL    NOT NULL DEFAULT 0,
            y_mm      REAL    NOT NULL DEFAULT 0,
            scale     REAL    NOT NULL DEFAULT 1.0,
            UNIQUE (node_id, view)
        )""")
    _add_column(conn, "harness_nodes", "view_flip", "INTEGER NOT NULL DEFAULT 0")


def _migrate_to_34(conn: sqlite3.Connection) -> None:
    """Drawn symbols (Phase 11e part 2, design log §163); no device uses one yet: all keep their box."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS drawn_symbols (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT    NOT NULL UNIQUE,
            description  TEXT,
            data_json    TEXT    NOT NULL,
            modified_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        )""")
    _add_column(conn, "components", "drawn_symbol_id", "INTEGER REFERENCES drawn_symbols(id) ON DELETE SET NULL")


def _migrate_to_35(conn: sqlite3.Connection) -> None:
    """Company frames (Phase 11d, design log §164); none yet: every project keeps its title block layout."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS company_frames (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL UNIQUE,
            data_json  TEXT    NOT NULL
        )""")


def _migrate_to_36(conn: sqlite3.Connection) -> None:
    """Custom title block fields (design log §164): a sheet's own values; none yet."""
    _add_column(conn, "sheets", "custom_fields_json", "TEXT")


def _migrate_to_37(conn: sqlite3.Connection) -> None:
    """Test contacts (design log §169): which pin each one sits on; none yet."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS test_contact_links (
            sheet_id            INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
            contact_placement   INTEGER NOT NULL PRIMARY KEY REFERENCES placements(id) ON DELETE CASCADE,
            target_placement    INTEGER NOT NULL REFERENCES placements(id) ON DELETE CASCADE,
            target_pin          INTEGER NOT NULL REFERENCES pins(id) ON DELETE CASCADE
        )""")


def _migrate_to_38(conn: sqlite3.Connection) -> None:
    """Component values (design log §175): an item's own value / rating (NULL = its part's) and its show tick."""
    _add_column(conn, "component_instances", "value", "TEXT")
    _add_column(conn, "component_instances", "rating", "TEXT")
    _add_column(conn, "component_instances", "show_value", "INTEGER NOT NULL DEFAULT 1")


def _migrate_to_39(conn: sqlite3.Connection) -> None:
    """Test contacts (design log §176): a pin chosen per contact (none yet) and its show tick (off)."""
    _add_column(conn, "component_instances", "pin_terminal_id",
                "INTEGER REFERENCES components(id) ON DELETE SET NULL")
    _add_column(conn, "component_instances", "show_pin", "INTEGER NOT NULL DEFAULT 0")


def _migrate_to_40(conn: sqlite3.Connection) -> None:
    """Harness sheets turned by hand (design log §177): the sheet's switch (off) and each node's angle (none)."""
    _add_column(conn, "sheets", "orient_by_hand", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "harness_nodes", "hand_angle", "REAL")


def _migrate_to_41(conn: sqlite3.Connection) -> None:
    """Markups (design log §182): shapes and text on sheets (none yet), and the sheet's View switch (shown)."""
    _add_column(conn, "sheets", "show_markups", "INTEGER NOT NULL DEFAULT 1")
    conn.execute("""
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
        )""")


MIGRATIONS: dict[int, Callable[[sqlite3.Connection], None]] = {
    2: _migrate_to_2,
    3: _migrate_to_3,
    4: _migrate_to_4,
    5: _migrate_to_5,
    6: _migrate_to_6,
    7: _migrate_to_7,
    8: _migrate_to_8,
    9: _migrate_to_9,
    10: _migrate_to_10,
    11: _migrate_to_11,
    12: _migrate_to_12,
    13: _migrate_to_13,
    14: _migrate_to_14,
    15: _migrate_to_15,
    16: _migrate_to_16,
    17: _migrate_to_17,
    18: _migrate_to_18,
    19: _migrate_to_19,
    20: _migrate_to_20,
    21: _migrate_to_21,
    22: _migrate_to_22,
    23: _migrate_to_23,
    24: _migrate_to_24,
    25: _migrate_to_25,
    26: _migrate_to_26,
    27: _migrate_to_27,
    28: _migrate_to_28,
    29: _migrate_to_29,
    30: _migrate_to_30,
    31: _migrate_to_31,
    32: _migrate_to_32,
    33: _migrate_to_33,
    34: _migrate_to_34,
    35: _migrate_to_35,
    36: _migrate_to_36,
    37: _migrate_to_37,
    38: _migrate_to_38,
    39: _migrate_to_39,
    40: _migrate_to_40,
    41: _migrate_to_41,
}


# ── Runner ────────────────────────────────────────────────────────────────────

def get_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def is_new_database(conn: sqlite3.Connection) -> bool:
    return not _table_exists(conn, "project_info")


def migrate(conn: sqlite3.Connection, path: Path | None = None) -> int:
    """
    Bring an existing project file up to SCHEMA_VERSION.

    Must run before the schema script, on a connection with no open
    transaction. Before changing anything, a copy of the file is written next
    to it as ``<name>.v<old version>.bak``. Returns the version the file had.
    """
    version = get_version(conn)
    if version > SCHEMA_VERSION:
        raise SchemaVersionError(
            f"This project was saved by a newer version of Dendrite HELMS "
            f"(schema version {version}; this version supports up to "
            f"{SCHEMA_VERSION}). Update the application to open it."
        )
    start = max(version, 1)
    if start >= SCHEMA_VERSION:
        return version

    if path is not None:
        backup = sqlite3.connect(str(path.with_name(f"{path.name}.v{version}.bak")))
        try:
            conn.backup(backup)
        finally:
            backup.close()

    old_isolation = conn.isolation_level
    conn.isolation_level = None  # manage the transaction explicitly
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("BEGIN")
        try:
            # Only references broken *by the migration* abort it; anything
            # already dangling in the file is left as it was.
            before = len(conn.execute("PRAGMA foreign_key_check").fetchall())
            for target in range(start + 1, SCHEMA_VERSION + 1):
                MIGRATIONS[target](conn)
            problems = conn.execute("PRAGMA foreign_key_check").fetchall()
            if len(problems) > before:
                raise sqlite3.IntegrityError(
                    f"Migration broke {len(problems) - before} foreign key "
                    f"reference(s), first in table {problems[0][0]!r}."
                )
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            conn.execute(
                "UPDATE project_info SET schema_version = ? WHERE id = 1",
                (SCHEMA_VERSION,),
            )
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.isolation_level = old_isolation
    return version


def stamp_new(conn: sqlite3.Connection) -> None:
    """Mark a freshly created project file as current."""
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.execute(
        "UPDATE project_info SET schema_version = ? WHERE id = 1", (SCHEMA_VERSION,)
    )
    conn.commit()
