# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Fill a project's Database Editor library with 3 sample components of every
component type/sub-type the UI currently supports (app.models.component's
PHASE_2_TYPES), so placement, wire drawing, and the Phase 5 wire-type /
terminal-group workflow can all be exercised by hand from a populated
library instead of starting from an empty database.

Usage:
    python scripts/seed_sample_components.py <path-to-project.dhelms>

Creates the project file if it doesn't already exist, and ensures a
"Sheet 1" logical sheet exists (created but left empty — component
placement itself is left for the user to do in the app).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.models.project import ProjectModel
from app.models.component import (
    Component, TerminalGroup, TerminalGroupEntry, TerminalGroupSeal,
    CTYPE_DEVICE, CTYPE_CONNECTOR, CTYPE_WIRE, CTYPE_SPLICE, CTYPE_TERMINAL,
    SUB_TERMINAL_SIGNAL, SUB_TERMINAL_POWER, SUB_TERMINAL_FERRULE,
    SUB_TERMINAL_RING, SUB_TERMINAL_FORK,
)
from app.database import component_queries as cq


def _make(name, ctype, sub_type, manufacturer, part_number, description, attrs):
    comp = Component(
        name=name, component_type=ctype, sub_type=sub_type,
        manufacturer=manufacturer, part_number=part_number,
        description=description, attributes=attrs, pins=[], symbols=[],
    )
    return cq.create_component(comp)


def seed(project: ProjectModel) -> None:
    ids: dict[str, int] = {}

    # ── Devices ──────────────────────────────────────────────────────────
    for name, mfr, pn, desc, attrs in [
        ("Generic ECU", "Generic", "ECU-001", "Body control module",
         {"designation_prefix": "A", "device_config": 1, "voltage_rating_v": 12,
          "current_rating_a": 5.0, "ip_rating": "IP54"}),
        ("Fuse 10A", "Littelfuse", "ATO-10", "Blade fuse, 10A",
         {"designation_prefix": "F", "device_config": 1, "voltage_rating_v": 32,
          "current_rating_a": 10.0, "ip_rating": ""}),
        ("Relay SPDT 12V", "Bosch", "0332019203", "Micro relay, SPDT, 12V coil",
         {"designation_prefix": "K", "device_config": 1, "voltage_rating_v": 12,
          "current_rating_a": 30.0, "ip_rating": ""}),
    ]:
        cid = _make(name, CTYPE_DEVICE, None, mfr, pn, desc, attrs)
        cq.generate_connector_pins(cid, 4)

    # ── Connectors (LV) ──────────────────────────────────────────────────
    connector_ids = []
    for name, mfr, pn, desc, cavities, attrs in [
        ("Deutsch DT04-2P", "Deutsch", "DT04-2P", "2-way plug", 2,
         {"num_cavities": 2, "pitch_mm": 5.0, "ip_rating": "IP69K", "gender": "male",
          "mating_system": "DT"}),
        ("Deutsch DT06-2S", "Deutsch", "DT06-2S", "2-way receptacle", 2,
         {"num_cavities": 2, "pitch_mm": 5.0, "ip_rating": "IP69K", "gender": "female",
          "mating_system": "DT"}),
        ("TE MCP 6-pin", "TE Connectivity", "1-1418477-1", "6-way MCP connector", 6,
         {"num_cavities": 6, "pitch_mm": 4.0, "ip_rating": "IP67", "gender": "female",
          "mating_system": "MCP"}),
    ]:
        cid = _make(name, CTYPE_CONNECTOR, None, mfr, pn, desc, attrs)
        cq.generate_connector_pins(cid, cavities)
        connector_ids.append(cid)
    ids["connector_dt04_2p"] = connector_ids[0]
    ids["connector_dt06_2s"] = connector_ids[1]
    ids["connector_mcp6"] = connector_ids[2]

    # ── Wires ────────────────────────────────────────────────────────────
    wire_ids = []
    for name, cross_section, color, voltage, temp in [
        ("0.5mm2 Black", 0.5, "Black", 60, 105),
        ("1.5mm2 Red", 1.5, "Red", 60, 105),
        ("2.5mm2 Red", 2.5, "Red", 60, 105),
    ]:
        cid = _make(
            name, CTYPE_WIRE, None, "Generic", f"WIRE-{cross_section}",
            f"{cross_section}mm² single-core, {color.lower()}",
            {"cross_section_mm2": cross_section, "insulation_material": "PVC",
             "voltage_rating_v": voltage, "temperature_rating_c": temp,
             "outer_diameter_mm": 0.0, "color": color},
        )
        wire_ids.append(cid)
    ids["wire_0_5"], ids["wire_1_5"], ids["wire_2_5"] = wire_ids

    # ── Splices ──────────────────────────────────────────────────────────
    for name, ports, max_cs in [
        ("Splice Point (2-port)", 2, 10.0),
        ("Splice Point (3-port)", 3, 10.0),
        ("Splice Point (4-port)", 4, 16.0),
    ]:
        _make(
            name, CTYPE_SPLICE, None, "Generic", f"SPLICE-{ports}P",
            f"{ports}-port splice",
            {"max_total_cross_section_mm2": max_cs, "max_port_count": ports,
             "waterproof": False},
        )

    # ── Terminals (one set of 3 per sub-type) ───────────────────────────
    terminal_ids: dict[str, list[int]] = {}
    terminal_specs = [
        (SUB_TERMINAL_SIGNAL, [
            ("Signal Terminal 0.5mm2", 0.35, 0.5),
            ("Signal Terminal 1.0mm2", 0.5, 1.0),
            ("Signal Terminal 1.5mm2", 1.0, 1.5),
        ]),
        (SUB_TERMINAL_POWER, [
            ("Power Terminal 2.5mm2", 1.5, 2.5),
            ("Power Terminal 4.0mm2", 2.5, 4.0),
            ("Power Terminal 6.0mm2", 4.0, 6.0),
        ]),
        (SUB_TERMINAL_FERRULE, [
            ("Ferrule 0.5mm2", 0.35, 0.5),
            ("Ferrule 1.0mm2", 0.5, 1.0),
            ("Ferrule 1.5mm2", 1.0, 1.5),
        ]),
        (SUB_TERMINAL_RING, [
            ("Ring Terminal M4", 0.5, 2.5),
            ("Ring Terminal M5", 1.5, 4.0),
            ("Ring Terminal M6", 2.5, 6.0),
        ]),
        (SUB_TERMINAL_FORK, [
            ("Fork Terminal M4", 0.5, 2.5),
            ("Fork Terminal M5", 1.5, 4.0),
            ("Fork Terminal M6", 2.5, 6.0),
        ]),
    ]
    for sub_type, specs in terminal_specs:
        ids_for_sub = []
        for name, min_cs, max_cs in specs:
            attrs = {
                "crimp_tool_ref": "", "crimp_height_mm": 0.0, "seal_required": False,
                "extraction_tool_ref": "", "min_cross_section_mm2": min_cs,
                "max_cross_section_mm2": max_cs,
            }
            if sub_type == SUB_TERMINAL_RING:
                attrs["inner_diameter_mm"] = 4.0
            cid = _make(
                name, CTYPE_TERMINAL, sub_type, "Generic", name.replace(" ", "-"),
                f"{sub_type} terminal, {min_cs}-{max_cs}mm²", attrs,
            )
            ids_for_sub.append(cid)
        terminal_ids[sub_type] = ids_for_sub

    # ── Terminal Groups (tie ferrule/signal terminals to cross-sections) ─
    signal_group = TerminalGroup(
        name="Signal Ferrules 0.35-1.5mm2", description="Signal cavities",
        connector_family_ref="DT", cavity_plug_part_num="",
        entries=[
            TerminalGroupEntry(
                                terminal_component_id=terminal_ids[SUB_TERMINAL_FERRULE][0],
                                terminal_name="", min_cross_section_mm2=0.35, max_cross_section_mm2=0.5),
            TerminalGroupEntry(
                                terminal_component_id=terminal_ids[SUB_TERMINAL_FERRULE][1],
                                terminal_name="", min_cross_section_mm2=0.5, max_cross_section_mm2=1.0),
            TerminalGroupEntry(
                                terminal_component_id=terminal_ids[SUB_TERMINAL_FERRULE][2],
                                terminal_name="", min_cross_section_mm2=1.0, max_cross_section_mm2=1.5),
        ],
        seals=[TerminalGroupSeal( min_wire_diameter_mm=1.0,
                                  max_wire_diameter_mm=2.5, seal_part_number="SEAL-STD-01")],
    )
    signal_group_id = cq.create_terminal_group(signal_group)

    power_group = TerminalGroup(
        name="Power Terminals 1.5-6.0mm2", description="Power cavities",
        connector_family_ref="DT", cavity_plug_part_num="",
        entries=[
            TerminalGroupEntry(
                                terminal_component_id=terminal_ids[SUB_TERMINAL_POWER][0],
                                terminal_name="", min_cross_section_mm2=1.5, max_cross_section_mm2=2.5),
            TerminalGroupEntry(
                                terminal_component_id=terminal_ids[SUB_TERMINAL_POWER][1],
                                terminal_name="", min_cross_section_mm2=2.5, max_cross_section_mm2=4.0),
            TerminalGroupEntry(
                                terminal_component_id=terminal_ids[SUB_TERMINAL_POWER][2],
                                terminal_name="", min_cross_section_mm2=4.0, max_cross_section_mm2=6.0),
        ],
        seals=[],
    )
    power_group_id = cq.create_terminal_group(power_group)

    # Pre-assign the DT04-2P connector's 2 cavities to the signal group,
    # so a wire-type assignment can be tested immediately without first
    # visiting the Pin Table dialog.
    dt04_pins = cq.get_pins(ids["connector_dt04_2p"])
    cq.set_pins_terminal_group([p.id for p in dt04_pins], signal_group_id)

    print(f"Seeded 27 components, 2 terminal groups "
          f"(signal_group_id={signal_group_id}, power_group_id={power_group_id}).")
    print(f"DT04-2P cavities pre-assigned to '{signal_group.name}'.")


def main() -> None:
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)

    path = Path(sys.argv[1]).resolve()
    project = ProjectModel()
    if path.exists():
        project.open_project(path)
        print(f"Opened existing project: {path}")
    else:
        project.new_project(path, path.stem)
        print(f"Created new project: {path}")

    if not project.get_sheets():
        project.create_sheet("Sheet 1", "logical", "A4", 210, 297)
        print("Created 'Sheet 1' (logical, A4).")

    seed(project)
    project.close_project()
    print("Done. Open this file from File → Open Project in the app.")


if __name__ == "__main__":
    main()
