# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Schema migrations: project files created by earlier phases must open, gain
the columns added since, and keep their data.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.database import instance_queries as iq
from app.database import migrations
from app.database.connection import db
from app.database.schema import get_schema_sql
from app.models.project import ProjectModel

TESTS_DIR = Path(__file__).resolve().parent

# Table definitions as they were in Phase 1–3 project files, before the
# Phase 4–5 columns existed.
LEGACY_DDL = """
CREATE TABLE pins (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id      INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    pin_number        TEXT    NOT NULL,
    pin_name          TEXT,
    gender            TEXT    CHECK (gender IN ('male','female','unspecified')),
    pin_type          TEXT,
    x_offset_mm       REAL    NOT NULL DEFAULT 0,
    y_offset_mm       REAL    NOT NULL DEFAULT 0
);
CREATE TABLE placements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    instance_id     INTEGER NOT NULL REFERENCES component_instances(id) ON DELETE CASCADE,
    sheet_id        INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    x_mm            REAL    NOT NULL DEFAULT 0,
    y_mm            REAL    NOT NULL DEFAULT 0,
    rotation_deg    REAL    NOT NULL DEFAULT 0,
    mirror_x        INTEGER NOT NULL DEFAULT 0,
    is_main         INTEGER NOT NULL DEFAULT 0,
    symbol_slot     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE wire_connections (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    net_id            INTEGER NOT NULL REFERENCES nets(id) ON DELETE CASCADE,
    sheet_id          INTEGER NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,
    from_instance_id  INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
    from_pin_id       INTEGER REFERENCES pins(id) ON DELETE SET NULL,
    to_instance_id    INTEGER REFERENCES component_instances(id) ON DELETE SET NULL,
    to_pin_id         INTEGER REFERENCES pins(id) ON DELETE SET NULL,
    wire_type_id      INTEGER REFERENCES components(id) ON DELETE SET NULL,
    terminal_override INTEGER REFERENCES components(id) ON DELETE SET NULL,
    assignment_source TEXT    DEFAULT 'auto'
                              CHECK (assignment_source IN ('auto','manual'))
);
"""


def _columns(conn, table):
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def _make_legacy_file(path: Path) -> None:
    """An unversioned project file with Phase 1–3 tables and some data."""
    conn = sqlite3.connect(str(path))
    conn.executescript(LEGACY_DDL)
    conn.executescript(get_schema_sql())  # creates every other table
    conn.executescript(
        """
        INSERT INTO sheets (id, name) VALUES (1, 'Sheet 1');
        INSERT INTO components (id, name, component_type) VALUES
            (1, 'DT04-2P', 'connector'),
            (2, 'TERM-1', 'terminal'),
            (3, 'WIRE-1.5', 'wire');
        INSERT INTO pins (id, component_id, pin_number) VALUES (1, 1, '1'), (2, 1, '2');
        INSERT INTO component_instances (id, component_id, designation) VALUES (1, 1, 'X1');
        INSERT INTO placements (instance_id, sheet_id, x_mm, y_mm, mirror_x, is_main)
            VALUES (1, 1, 40, 60, 1, 1);
        INSERT INTO nets (id, name, sheet_id) VALUES (1, 'N1', 1);
        INSERT INTO wire_connections
            (id, net_id, sheet_id, from_instance_id, from_pin_id, to_instance_id,
             to_pin_id, wire_type_id, terminal_override, assignment_source)
            VALUES (7, 1, 1, 1, 1, 1, 2, 3, 2, 'manual'),
                   (8, 1, 1, 1, 2, NULL, NULL, 3, NULL, 'auto');
        INSERT INTO wire_segments (sheet_id, connection_id, points_json)
            VALUES (1, 7, '[]');
        INSERT INTO harnesses (id, name) VALUES (1, 'H1');
        INSERT INTO looms (id, harness_id, name) VALUES (1, 1, 'L1');
        INSERT INTO loom_members (loom_id, connection_id) VALUES (1, 7);
        PRAGMA user_version = 0;
        """
    )
    conn.execute("UPDATE project_info SET schema_version = 1")
    conn.commit()
    conn.close()


@pytest.fixture
def pm():
    model = ProjectModel()
    yield model
    if model.is_open:
        model.close_project()


def test_new_project_is_stamped_current(tmp_path, pm):
    path = tmp_path / "new.dhelms"
    pm.new_project(path, "New")
    assert migrations.get_version(db.conn) == migrations.SCHEMA_VERSION
    row = db.fetchone("SELECT schema_version FROM project_info")
    assert row["schema_version"] == migrations.SCHEMA_VERSION
    assert not list(tmp_path.glob("*.bak"))


def test_legacy_file_gains_new_columns(tmp_path, pm):
    path = tmp_path / "legacy.dhelms"
    _make_legacy_file(path)
    pm.open_project(path)

    conn = db.conn
    assert migrations.get_version(conn) == migrations.SCHEMA_VERSION
    assert {"mirror_y", "width_override_mm", "height_override_mm"} <= _columns(conn, "placements")
    assert "terminal_group_id" in _columns(conn, "pins")
    wc = _columns(conn, "wire_connections")
    assert {"expected_current_a", "from_terminal_id", "from_terminal_source",
            "to_terminal_id", "to_terminal_source"} <= wc
    assert not {"terminal_override", "assignment_source"} & wc
    assert "terminal_assignment_log" in {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }


def test_legacy_data_is_kept(tmp_path, pm):
    path = tmp_path / "legacy.dhelms"
    _make_legacy_file(path)
    pm.open_project(path)

    placements = iq.get_placements_for_sheet(1)
    assert len(placements) == 1
    pl = placements[0]
    assert (pl.x_mm, pl.y_mm, pl.mirror_x, pl.mirror_y) == (40, 60, True, False)

    rows = {r["id"]: r for r in db.fetchall("SELECT * FROM wire_connections")}
    assert rows[7]["from_pin_id"] == 1 and rows[7]["to_pin_id"] == 2
    assert rows[7]["wire_type_id"] == 3
    # The old single override becomes a manual override on the "from" end.
    assert (rows[7]["from_terminal_id"], rows[7]["from_terminal_source"]) == (2, "manual")
    assert (rows[7]["to_terminal_id"], rows[7]["to_terminal_source"]) == (None, "none")
    assert (rows[8]["from_terminal_id"], rows[8]["from_terminal_source"]) == (None, "none")


def test_rebuilt_table_keeps_foreign_keys_from_other_tables(tmp_path, pm):
    path = tmp_path / "legacy.dhelms"
    _make_legacy_file(path)
    pm.open_project(path)

    for table in ("wire_segments", "loom_members", "terminal_assignment_log"):
        targets = {r[2] for r in db.conn.execute(f"PRAGMA foreign_key_list({table})")}
        assert "wire_connections" in targets, table
        assert not any(t.startswith("_wire_connections") for t in targets), table

    # Cascades still work through the rebuilt table.
    db.execute("DELETE FROM wire_connections WHERE id = 7")
    db.commit()
    assert db.fetchone("SELECT COUNT(*) AS c FROM loom_members")["c"] == 0
    seg = db.fetchone("SELECT connection_id FROM wire_segments")
    assert seg["connection_id"] is None


def test_backup_written_once(tmp_path, pm):
    path = tmp_path / "legacy.dhelms"
    _make_legacy_file(path)
    pm.open_project(path)
    pm.close_project()

    backup = tmp_path / "legacy.dhelms.v0.bak"
    assert backup.exists()
    old = sqlite3.connect(str(backup))
    assert "terminal_override" in _columns(old, "wire_connections")
    old.close()

    backup.unlink()
    pm.open_project(path)  # already current: nothing to migrate or back up
    assert not backup.exists()


def test_partially_migrated_file(tmp_path, pm):
    """Some legacy files already have a subset of the new columns."""
    path = tmp_path / "partial.dhelms"
    conn = sqlite3.connect(str(path))
    conn.executescript(get_schema_sql().replace(
        "    mirror_y        INTEGER NOT NULL DEFAULT 0,\n", ""
    ))
    conn.execute("PRAGMA user_version = 0")
    conn.commit()
    conn.close()

    pm.open_project(path)
    assert "mirror_y" in _columns(db.conn, "placements")
    assert migrations.get_version(db.conn) == migrations.SCHEMA_VERSION


def test_newer_file_is_refused(tmp_path, pm):
    path = tmp_path / "future.dhelms"
    pm.new_project(path, "Future")
    pm.close_project()
    conn = sqlite3.connect(str(path))
    conn.execute(f"PRAGMA user_version = {migrations.SCHEMA_VERSION + 1}")
    conn.commit()
    conn.close()

    with pytest.raises(migrations.SchemaVersionError):
        pm.open_project(path)
    assert not db.is_open


def test_failed_migration_rolls_back(tmp_path, pm, monkeypatch):
    path = tmp_path / "legacy.dhelms"
    _make_legacy_file(path)

    def boom(conn):
        migrations._migrate_to_2(conn)
        raise RuntimeError("simulated failure")

    monkeypatch.setitem(migrations.MIGRATIONS, 2, boom)
    with pytest.raises(RuntimeError):
        pm.open_project(path)
    assert not db.is_open

    conn = sqlite3.connect(str(path))
    assert migrations.get_version(conn) == 0
    assert "terminal_override" in _columns(conn, "wire_connections")
    assert "mirror_y" not in _columns(conn, "placements")
    conn.close()


@pytest.mark.parametrize("name", ["TestByHuman.dhelms", "TestByHuman2.dhelms", "TestByHuman3.dhelms"])
def test_real_project_files_open(tmp_path, pm, name):
    src = TESTS_DIR / name
    if not src.exists():
        pytest.skip(f"{name} not present")
    for suffix in ("", "-wal", "-shm"):
        if Path(f"{src}{suffix}").exists():
            shutil.copy(f"{src}{suffix}", tmp_path / f"{name}{suffix}")
    pm.open_project(tmp_path / name)
    for sheet in pm.get_sheets():
        iq.get_placements_for_sheet(sheet["id"])
    assert migrations.get_version(db.conn) == migrations.SCHEMA_VERSION


def test_migration_3_records_net_name_sources(tmp_path, pm):
    path = tmp_path / "v2.dhelms"
    conn = sqlite3.connect(str(path))
    conn.executescript(get_schema_sql().replace(
        """    name_source TEXT    NOT NULL DEFAULT 'auto'
                        CHECK (name_source IN ('auto','label','user')),
""", ""))
    conn.executescript(
        """
        INSERT INTO sheets (id, name) VALUES (1, 'S');
        INSERT INTO nets (name, sheet_id) VALUES ('Net1', 1), ('GND', 1), ('MAIN', 1);
        INSERT INTO net_labels (sheet_id, net_name) VALUES (1, 'GND');
        PRAGMA user_version = 2;
        """
    )
    conn.commit()
    conn.close()
    pm.open_project(path)
    got = {r["name"]: r["name_source"] for r in db.fetchall("SELECT name, name_source FROM nets")}
    # Migration 3 made GND 'label'; migration 21 (labels only show, §126) makes it a given name.
    assert got == {"Net1": "auto", "GND": "user", "MAIN": "user"}


def test_migration_21_labels_only_show_their_net(tmp_path, pm):
    """§126: a label's own name becomes the net's given name; the label then only shows it."""
    path = tmp_path / "v20.dhelms"
    conn = sqlite3.connect(str(path))
    conn.executescript(get_schema_sql())
    conn.executescript(
        """
        INSERT INTO sheets (id, name) VALUES (1, 'S'), (2, 'T');
        INSERT INTO nets (name, sheet_id, name_source) VALUES
            ('GND', 1, 'label'), ('CAN_H', 1, 'label'), ('Net1', 1, 'auto'), ('GND', 2, 'label');
        INSERT INTO net_labels (sheet_id, net_name) VALUES (1, 'GND'), (1, ''), (2, 'GND'),
            (1, 'PORT:bidir:P1:CAN_H');
        PRAGMA user_version = 20;
        """
    )
    conn.commit()
    conn.close()
    pm.open_project(path)
    got = {(r["name"], r["sheet_id"]): r["name_source"] for r in db.fetchall("SELECT * FROM nets")}
    assert got == {("GND", 1): "user", ("CAN_H", 1): "label", ("Net1", 1): "auto", ("GND", 2): "user"}
    names = sorted(r["net_name"] for r in db.fetchall("SELECT net_name FROM net_labels"))
    assert names == ["", "", "", "PORT:bidir:P1:CAN_H"], "labels show; the port keeps its net"


def _without_internal_pn_index(sql: str) -> str:
    """The schema without §140's index (for files from before its column)."""
    start = sql.index("CREATE UNIQUE INDEX IF NOT EXISTS idx_components_internal_pn")
    return sql[:start] + sql[sql.index(";", start) + 1:]


def _components_up_to_modified_at(sql: str) -> str:
    """The schema with the components table ending at modified_at (before §129's, §131's and §140's columns)."""
    start = sql.index("    modified_at     TEXT    NOT NULL DEFAULT (datetime('now')),\n    -- The symbol layout")
    end = sql.index("\n);", start)
    return _without_internal_pn_index(sql[:start] + "    modified_at     TEXT    NOT NULL DEFAULT (datetime('now'))"
                                      + sql[end:])


def test_migration_22_symbol_layouts(tmp_path, pm):
    """§129: a component's layout choice (none yet) and a Standard default layout per symbol type."""
    path = tmp_path / "v21.dhelms"
    conn = sqlite3.connect(str(path))
    conn.executescript(_components_up_to_modified_at(get_schema_sql()))
    conn.executescript(
        """
        DROP TABLE symbol_layouts;
        INSERT INTO components (name, component_type) VALUES ('DT04-2P', 'connector');
        PRAGMA user_version = 21;
        """
    )
    conn.commit()
    conn.close()
    pm.open_project(path)
    assert db.fetchone("SELECT symbol_layout_id FROM components")["symbol_layout_id"] is None
    rows = db.fetchall("SELECT symbol_type, name, is_default, texts FROM symbol_layouts ORDER BY id")
    assert [(r["symbol_type"], r["name"], r["is_default"], r["texts"]) for r in rows] == [
        (t, "Standard", 1, "{}") for t in ("connector", "test_contact", "device", "splice", "sheet_port",
                                           "net_label")]          # test contacts' own kind since §176


def test_migration_23_base_connector(tmp_path, pm):
    """§131: HV connectors get a base connector column; the assembly tables come with the schema."""
    path = tmp_path / "v22.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    start = sql.index(",\n    -- HV connectors: the connector of the same series")
    end = sql.index("\n);", start)
    conn.executescript(_without_internal_pn_index(sql[:start] + sql[end:]))
    conn.executescript(
        """
        DROP TABLE hv_assembly_hidden;
        DROP TABLE hv_assembly_rows;
        INSERT INTO components (name, component_type, sub_type) VALUES ('HVC-2P', 'connector', 'hv_connector');
        PRAGMA user_version = 22;
        """
    )
    conn.commit()
    conn.close()
    pm.open_project(path)
    assert db.fetchone("SELECT base_component_id FROM components")["base_component_id"] is None
    assert db.fetchall("SELECT * FROM hv_assembly_rows") == []


def test_migration_24_busbar_columns(tmp_path, pm):
    """§136: a hole's stud size on pins, a busbar's harness BOM choice on instances."""
    path = tmp_path / "v23.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    for cut in (",\n    -- Busbars (§136): a hole's stud size", ",\n    -- Busbars (§136): also listed in this harness's BOM"):
        start = sql.index(cut)
        sql = sql[:start] + sql[sql.index("\n);", start):]
    conn.executescript(sql)
    conn.executescript("INSERT INTO components (name, component_type) VALUES ('X', 'connector');"
                       "INSERT INTO pins (component_id, pin_number) VALUES (1, '1');"
                       "PRAGMA user_version = 23;")
    conn.commit()
    conn.close()
    pm.open_project(path)
    assert db.fetchone("SELECT stud_size FROM pins")["stud_size"] == ""
    assert "bom_harness_id" in [r[1] for r in db.conn.execute("PRAGMA table_info(component_instances)")]


def test_migration_25_hole_positions_and_mating(tmp_path, pm):
    """§137: a busbar hole's position and purpose; the mating tables; the one-time scan is asked for."""
    path = tmp_path / "v24.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    cut = ",\n    -- Busbars (§137): a hole's position"
    start = sql.index(cut)
    sql = sql[:start] + sql[sql.index("\n);", start):]
    for table in ("component_mates", "connector_matings"):
        start = sql.index(f"CREATE TABLE IF NOT EXISTS {table}")
        sql = sql[:start] + sql[sql.index("\n);", start) + 3:]
    conn.executescript(sql)
    conn.executescript("INSERT INTO components (name, component_type) VALUES ('BB', 'busbar');"
                       "INSERT INTO pins (component_id, pin_number) VALUES (1, '1');"
                       "PRAGMA user_version = 24;")
    conn.commit()
    conn.close()
    pm.open_project(path)
    row = db.fetchone("SELECT position_mm, purpose FROM pins")
    assert row["position_mm"] is None and row["purpose"] == ""
    assert db.fetchone("SELECT COUNT(*) AS n FROM component_mates")["n"] == 0
    assert db.fetchone("SELECT COUNT(*) AS n FROM connector_matings")["n"] == 0
    assert db.get_project_setting("matings_from_sheets") == "1"


def test_migration_26_internal_part_number(tmp_path, pm):
    """§140: every component can have an internal part number, unique ignoring case; none yet."""
    path = tmp_path / "v25.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    start = sql.index(",\n    -- The company's own part number (§140)")
    conn.executescript(_without_internal_pn_index(sql[:start] + sql[sql.index("\n);", start):]))
    conn.executescript("INSERT INTO components (name, component_type) VALUES ('A', 'device'), ('B', 'device');"
                       "PRAGMA user_version = 25;")
    conn.commit()
    conn.close()
    pm.open_project(path)
    assert [r["internal_part_number"] for r in db.fetchall("SELECT internal_part_number FROM components")] == ["", ""]
    db.execute("UPDATE components SET internal_part_number = 'IP-1' WHERE name = 'A'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE components SET internal_part_number = 'ip-1' WHERE name = 'B'")


def test_migration_27_parts_and_pre_wired(tmp_path, pm):
    """§141: an item's parts (parent, slot, role), a device assembly, pre-wired conductors and their cables."""
    path = tmp_path / "v26.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    for cut in (",\n    -- Parts (§141): a device's built-in connector",
                ",\n    -- Pre-wired (§141): a conductor of a device's attached cable"):
        start = sql.index(cut)
        sql = sql[:start] + sql[sql.index("\n);", start):]
    start = sql.index("    -- A device's attached cable or a cable assembly's cable (§141)")
    sql = sql[:start].rstrip().replace("TEXT,   -- an ID given by hand", "TEXT    -- an ID given by hand") + \
        sql[sql.index("\n);", start):]
    conn.executescript(sql)
    conn.executescript("INSERT INTO components (name, component_type) VALUES ('ECU', 'device');"
                       "INSERT INTO component_instances (component_id, designation) VALUES (1, 'A1');"
                       "PRAGMA user_version = 26;")
    conn.commit()
    conn.close()
    pm.open_project(path)
    row = db.fetchone("SELECT parent_instance_id, part_slot, part_role, assembly_component_id FROM component_instances")
    assert (row["parent_instance_id"], row["part_slot"], row["part_role"], row["assembly_component_id"]) == \
        (None, "", "", None)
    assert "owner_instance_id" in [r[1] for r in db.conn.execute("PRAGMA table_info(wire_connections)")]
    assert "owner_instance_id" in [r[1] for r in db.conn.execute("PRAGMA table_info(cables)")]


def test_migration_28_pin_layout(tmp_path, pm):
    """§142: a device's pin layout per drawing; none yet (the library's applies)."""
    path = tmp_path / "v27.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    start = sql.index(",\n    -- A device's pin layout in this drawing (§142)")
    conn.executescript(sql[:start] + sql[sql.index("\n);", start):])
    conn.executescript("INSERT INTO components (name, component_type) VALUES ('ECU', 'device');"
                       "INSERT INTO component_instances (component_id, designation) VALUES (1, 'A1');"
                       "INSERT INTO sheets (name, sheet_type) VALUES ('S', 'logical');"
                       "INSERT INTO placements (instance_id, sheet_id) VALUES (1, 1);"
                       "PRAGMA user_version = 27;")
    conn.commit()
    conn.close()
    pm.open_project(path)
    assert db.fetchone("SELECT pin_layout_json FROM placements")["pin_layout_json"] is None


def test_migration_29_extensions(tmp_path, pm):
    """§145: wires extending a device's flying leads; none yet."""
    path = tmp_path / "v28.dhelms"
    conn = sqlite3.connect(str(path))
    sql = get_schema_sql()
    start = sql.index(",\n    -- An extension (§145)")
    conn.executescript(sql[:start] + sql[sql.index("\n);", start):])
    conn.executescript("INSERT INTO sheets (name, sheet_type) VALUES ('S', 'logical');"
                       "INSERT INTO nets (name, sheet_id) VALUES ('Net1', 1);"
                       "INSERT INTO wire_connections (net_id, sheet_id) VALUES (1, 1);"
                       "PRAGMA user_version = 28;")
    conn.commit()
    conn.close()
    pm.open_project(path)
    assert db.fetchone("SELECT extension FROM wire_connections")["extension"] == 0
