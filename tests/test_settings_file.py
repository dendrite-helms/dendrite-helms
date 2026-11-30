# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§179: a settings file (project standards, company frame / logo / fields,
personal preferences — never the name or the Claude Code key) exported from
one project and imported into another; project templates.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from app.database import component_queries as cq
from app.database.connection import db
from app.models.component import Component, ComponentPin
from app.models.project import project
from app.utils import settings_file as sf
from app.utils.settings import app_settings
from test_device_parts import qapp  # noqa: F401  (fixture)


def test_settings_travel_between_projects(tmp_path, qapp):
    project.new_project(tmp_path / "a.dhelms", "A")
    db.set_project_setting("wire_snap_grid_mm", "2.0")
    db.set_project_setting("bom_length_unit", "m")
    db.set_project_setting("next_wire_number", "77")
    db.set_project_setting("company_name", "ACME Harness")
    db.execute("INSERT INTO company_frames (name, data_json) VALUES ('ACME A3', '{}')")
    db.commit()
    app_settings("Appearance").setValue("style", "classic")
    app_settings("User").setValue("name", "Somebody")
    app_settings("AIAccess").setValue("key", "secret-key")
    path = sf.export(tmp_path / "acme", {"standards", "company", "personal"})
    assert path.suffix == ".dhsettings"
    raw = path.read_text("utf-8")
    assert "secret-key" not in raw and "Somebody" not in raw, "never the key, never the name"
    assert "next_wire_number" not in raw, "counters are not settings"
    project.close_project(save=False)

    project.new_project(tmp_path / "b.dhelms", "B")
    content = sf.read(path)
    found = sf.changes(content)
    assert any(line.startswith("Wire grid (mm):") and line.endswith("→ 2.0") for line in found["standards"])
    assert "Company frame ACME A3: added" in found["company"]
    app_settings("Appearance").setValue("style", "refined")
    sf.apply(content, {"standards", "company"})
    assert db.get_project_setting("wire_snap_grid_mm") == "2.0" and db.get_project_setting("bom_length_unit") == "m"
    assert db.get_project_setting("company_name") == "ACME Harness"
    assert db.fetchone("SELECT 1 FROM company_frames WHERE name = 'ACME A3'")
    assert app_settings("Appearance").value("style") == "refined", "personal not ticked: untouched"
    sf.apply(content, {"personal"})
    assert app_settings("Appearance").value("style") == "classic"
    project.close_project(save=False)
    with pytest.raises(sf.SettingsFileError):
        (tmp_path / "x.dhsettings").write_text("{}", "utf-8")
        sf.read(tmp_path / "x.dhsettings")


def test_a_template_keeps_the_library_and_standards_only(tmp_path, qapp):
    from app.database import instance_queries as iq
    from app.models.instance import InstanceData
    project.new_project(tmp_path / "p.dhelms", "P")
    cid = cq.create_component(Component(name="DT04-2P", component_type="connector",
                                        pins=[ComponentPin(pin_number="1"), ComponentPin(pin_number="2")]))
    iq.create_instance(InstanceData(component_id=cid, designation="X1"))
    project.create_sheet("S", "logical", "A3", 420, 297)
    db.set_project_setting("wire_snap_grid_mm", "2.0")
    db.set_project_setting("next_wire_number", "12")
    project.save_project()
    source = project.path
    project.close_project(save=False)
    made = sf.make_template(source, tmp_path / "ACME template", "ACME template")
    conn = sqlite3.connect(made)
    try:
        assert conn.execute("SELECT COUNT(*) FROM components WHERE name = 'DT04-2P'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM component_instances").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM sheets").fetchone()[0] == 0
        keys = {r[0] for r in conn.execute("SELECT key FROM project_settings")}
        assert "wire_snap_grid_mm" in keys and "next_wire_number" not in keys
    finally:
        conn.close()
    new = sf.new_from_template(made, tmp_path / "Bench 2", "Bench 2")
    project.open_project(new)
    try:
        assert project.name == "Bench 2" and db.get_project_setting("wire_snap_grid_mm") == "2.0"
        assert cq.component_name_exists("DT04-2P")
    finally:
        project.close_project(save=False)
