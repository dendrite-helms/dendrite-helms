# SPDX-License-Identifier: AGPL-3.0-or-later
"""
End-to-end test for Phase 5's wire type / terminal assignment system:
cavity -> Terminal Group assignment, wire type -> automatic terminal pick,
manual override with logging, re-evaluation on wire type change, and
Off/Warn/Strict enforcement against expected load current.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.models.project import ProjectModel
from app.models.component import Component, ComponentPin, TerminalGroup, TerminalGroupEntry
from app.models.net import WireConnectionData
from app.database import component_queries as cq
from app.database import net_queries as nq
from app.database import wire_type_queries as wtq
from app.database.connection import db


@pytest.fixture
def project(tmp_path):
    pm = ProjectModel()
    pm.new_project(tmp_path / "phase5.dhelms", "Phase 5 Test")
    yield pm
    pm.close_project()


@pytest.fixture
def wired_connection(project):
    """
    A 2-pin connector with pin 1 assigned to a Terminal Group covering
    0.5-1.5mm^2, pin 2 left unassigned; a 1.5mm^2 wire component; a net
    connecting the two pins.
    """
    sheet_id = project.create_sheet("Sheet 1", "logical", "A4", 210, 297)

    connector = Component(
        id=None, name="Deutsch DT04-2P", component_type="connector",
        sub_type=None, manufacturer="Deutsch", part_number="DT04-2P",
        description="", attributes={"cavities": 2}, pins=[], symbols=[],
    )
    connector_id = cq.create_component(connector)

    pin1 = ComponentPin(id=None, component_id=connector_id, pin_number="1",
                         pin_name="A", gender="female")
    pin2 = ComponentPin(id=None, component_id=connector_id, pin_number="2",
                         pin_name="B", gender="female")
    pin1_id = cq.create_pin(pin1)
    pin2_id = cq.create_pin(pin2)

    terminal = Component(
        id=None, name="Ferrule 1.0mm2", component_type="terminal",
        sub_type="ferrule", manufacturer="", part_number="",
        description="", attributes={}, pins=[], symbols=[],
    )
    terminal_id = cq.create_component(terminal)

    group = TerminalGroup(
        id=None, name="Standard Ferrules", description=None,
        connector_family_ref=None, cavity_plug_part_num=None,
        entries=[TerminalGroupEntry(
            id=None, group_id=None, terminal_component_id=terminal_id,
            terminal_name="", min_cross_section_mm2=0.5, max_cross_section_mm2=1.5,
        )],
        seals=[],
    )
    group_id = cq.create_terminal_group(group)

    cq.set_pins_terminal_group([pin1_id], group_id)

    wire = Component(
        id=None, name="1.5mm2 Red", component_type="wire", sub_type=None,
        manufacturer="", part_number="", description="",
        attributes={"cross_section_mm2": 1.5, "temperature_rating_c": 105.0},
        pins=[], symbols=[],
    )
    wire_id = cq.create_component(wire)

    net_id = nq.get_or_create_net("SIG1", sheet_id)
    conn = WireConnectionData(
        net_id=net_id, sheet_id=sheet_id,
        from_pin_id=pin1_id, to_pin_id=pin2_id,
    )
    conn_id = wtq.create_wire_connection(conn)

    return {
        "connection_id": conn_id, "wire_id": wire_id, "terminal_id": terminal_id,
        "pin1_id": pin1_id, "pin2_id": pin2_id, "group_id": group_id,
    }


def test_setting_wire_type_auto_assigns_terminal_where_group_exists(wired_connection):
    conn = wtq.set_wire_type(wired_connection["connection_id"], wired_connection["wire_id"])
    assert conn.from_terminal_id == wired_connection["terminal_id"]
    assert conn.from_terminal_source == "auto"
    # pin 2 has no Terminal Group assigned -> nothing to auto-pick
    assert conn.to_terminal_id is None
    assert conn.to_terminal_source == "none"


def test_manual_override_is_logged_and_survives_reevaluation(wired_connection):
    cid = wired_connection["connection_id"]
    wtq.set_wire_type(cid, wired_connection["wire_id"])

    other_terminal = Component(
        id=None, name="Ring Terminal Special", component_type="terminal",
        sub_type="ring", manufacturer="", part_number="", description="",
        attributes={}, pins=[], symbols=[],
    )
    other_terminal_id = cq.create_component(other_terminal)

    conn = wtq.set_terminal_override(cid, "from", other_terminal_id, note="engineer choice")
    assert conn.from_terminal_id == other_terminal_id
    assert conn.from_terminal_source == "manual"

    log = wtq.get_terminal_assignment_log(cid)
    assert len(log) == 1
    assert log[0]["source"] == "manual"
    assert log[0]["new_terminal_id"] == other_terminal_id
    assert log[0]["note"] == "engineer choice"

    # Re-evaluating (e.g. from a wire type change) must not clobber the manual pick
    conn = wtq.evaluate_connection(conn)
    assert conn.from_terminal_id == other_terminal_id
    assert conn.from_terminal_source == "manual"


def test_clear_override_reverts_to_auto_and_logs(wired_connection):
    cid = wired_connection["connection_id"]
    wtq.set_wire_type(cid, wired_connection["wire_id"])

    temp_terminal = Component(
        id=None, name="Temp Override Terminal", component_type="terminal",
        sub_type="fork", manufacturer="", part_number="", description="",
        attributes={}, pins=[], symbols=[],
    )
    temp_terminal_id = cq.create_component(temp_terminal)
    wtq.set_terminal_override(cid, "from", temp_terminal_id, note="temp override")

    conn = wtq.clear_terminal_override(cid, "from", note="reverted")
    assert conn.from_terminal_source == "auto"
    assert conn.from_terminal_id == wired_connection["terminal_id"]

    log = wtq.get_terminal_assignment_log(cid)
    assert len(log) == 2
    assert log[-1]["source"] == "auto"


def test_changing_wire_type_reevaluates_auto_assigned_end(wired_connection):
    cid = wired_connection["connection_id"]
    wtq.set_wire_type(cid, wired_connection["wire_id"])

    # A thicker wire that no longer fits the 0.5-1.5mm^2 terminal group entry
    thick_wire = Component(
        id=None, name="4.0mm2 Red", component_type="wire", sub_type=None,
        manufacturer="", part_number="", description="",
        attributes={"cross_section_mm2": 4.0, "temperature_rating_c": 105.0},
        pins=[], symbols=[],
    )
    thick_wire_id = cq.create_component(thick_wire)

    conn = wtq.set_wire_type(cid, thick_wire_id)
    assert conn.from_terminal_id is None
    assert conn.from_terminal_source == "none"


def test_violations_flag_missing_terminal_group_and_over_capacity(wired_connection):
    cid = wired_connection["connection_id"]
    conn = wtq.set_wire_type(cid, wired_connection["wire_id"])

    violations = wtq.get_connection_violations(conn)
    assert any("Terminal Group" in v for v in violations)  # pin 2 has none

    conn.expected_current_a = 999.0
    violations = wtq.get_connection_violations(conn)
    assert any("exceeds derated capacity" in v for v in violations)


def test_enforcement_strict_blocks_warn_does_not(wired_connection):
    cid = wired_connection["connection_id"]
    conn = wtq.get_wire_connection(cid)

    db.set_project_setting("wire_enforcement", "warn")
    violations, blocked = wtq.check_wire_type_change(conn, wired_connection["wire_id"])
    assert violations  # pin 2 has no group -> violation
    assert blocked is False

    db.set_project_setting("wire_enforcement", "strict")
    violations, blocked = wtq.check_wire_type_change(conn, wired_connection["wire_id"])
    assert violations
    assert blocked is True

    db.set_project_setting("wire_enforcement", "off")
    violations, blocked = wtq.check_wire_type_change(conn, wired_connection["wire_id"])
    assert blocked is False
