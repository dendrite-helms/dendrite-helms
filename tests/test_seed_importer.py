# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Component seed library: import of the shipped seeds/components.json,
idempotent re-import, export round trip, and malformed-file rejection.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from app.database import component_queries as cq
from app.database import instance_queries as iq
from app.models.component import ComponentSymbol
from app.models.project import ProjectModel
from app.utils.seed_importer import (
    DEFAULT_SEED_PATH, SeedFormatError, export_seed_data, export_to_seed_file,
    import_seed_data, import_seed_file,
)


@pytest.fixture
def project(tmp_path):
    pm = ProjectModel()
    pm.new_project(tmp_path / "seed.dhelms", "Seed Test")
    yield pm
    if pm.is_open:
        pm.close_project()


def _by_name(name):
    return next(c for c in cq.get_all_components() if c.name == name)


def test_import_default_library(project):
    result = import_seed_file(DEFAULT_SEED_PATH)
    assert len(result.components_added) == 34
    assert len(result.sections_added) == 4
    assert len(result.harnesses_added) == 3
    assert len(cq.get_all_components()) == 34

    dt04 = _by_name("DT04-2P")
    pins = cq.get_pins(dt04.id)
    assert [p.pin_number for p in pins] == ["1", "2"]
    assert all(p.gender == "male" for p in pins)
    assert dt04.attributes["num_cavities"] == 2

    relay = _by_name("RLY-SPDT-12V")
    assert {p.pin_number for p in cq.get_pins(relay.id)} == {"30", "85", "86", "87", "87a"}


def test_reimport_is_idempotent(project):
    import_seed_file(DEFAULT_SEED_PATH)
    again = import_seed_file(DEFAULT_SEED_PATH)
    assert again.components_added == []
    assert len(again.components_skipped) == 34
    assert again.sections_added == [] and again.harnesses_added == []
    assert len(cq.get_all_components()) == 34
    assert len(iq.get_all_vehicle_sections()) == 4
    assert len(iq.get_all_harnesses()) == 3


def test_export_round_trip(project, tmp_path):
    import_seed_file(DEFAULT_SEED_PATH)
    # A symbol covering pin 2 only — exported by pin number, not project id
    dt04 = _by_name("DT04-2P")
    pin2 = next(p for p in cq.get_pins(dt04.id) if p.pin_number == "2")
    cq.create_symbol(ComponentSymbol(
        component_id=dt04.id, slot_index=0, slot_name="Main",
        pin_coverage=[pin2.id], width_mm=14.0, height_mm=9.0,
    ))

    out = tmp_path / "exported.json"
    assert export_to_seed_file(out) == 34
    exported = json.loads(out.read_text(encoding="utf-8"))
    dt04_entry = next(c for c in exported["components"] if c["name"] == "DT04-2P")
    assert dt04_entry["symbols"] == [{
        "slot_index": 0, "slot_name": "Main", "width_mm": 14.0,
        "height_mm": 9.0, "pin_coverage": ["2"],
    }]

    # Re-import into a fresh project and compare
    project.close_project()
    fresh = ProjectModel()
    fresh.new_project(tmp_path / "fresh.dhelms", "Fresh")
    try:
        import_seed_file(out)
        assert export_seed_data() == exported
        new_dt04 = _by_name("DT04-2P")
        (sym,) = cq.get_symbols(new_dt04.id)
        new_pin2 = next(p for p in cq.get_pins(new_dt04.id) if p.pin_number == "2")
        assert sym.pin_coverage == [new_pin2.id]
    finally:
        fresh.close_project()


@pytest.mark.parametrize("data", [
    {"components": []},                                             # no version
    {"_format_version": 2, "components": []},                       # wrong version
    {"_format_version": 1, "components": [{"name": "X"}]},          # no type
    {"_format_version": 1, "components": [
        {"name": "Good", "component_type": "wire"},
        {"name": "Bad", "component_type": "connector", "pins": [{"pin_name": "A"}]},
    ]},                                                             # pin w/o number
])
def test_malformed_file_imports_nothing(project, tmp_path, data):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(SeedFormatError):
        import_seed_file(path)
    assert cq.get_all_components() == []


def test_cli_create_import_export(tmp_path):
    proj = tmp_path / "cli.dhelms"
    out = tmp_path / "library.json"
    run = lambda *a: subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "seed_db.py"), *a],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "Created" in run("create", str(proj), "CLI Test")
    assert "Components: 34 imported" in run("import", str(proj))
    assert "Components: 0 imported, 34 skipped" in run("import", str(proj))
    assert "Exported 34 components" in run("export", str(proj), "--out", str(out))
    assert len(json.loads(out.read_text(encoding="utf-8"))["components"]) == 34


def test_export_refuses_project_snapshot_path(project):
    snapshot = project.path.with_suffix(".json")
    with pytest.raises(ValueError):
        export_to_seed_file(snapshot)
