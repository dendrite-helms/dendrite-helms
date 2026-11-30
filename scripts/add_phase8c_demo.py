# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — make the Phase 8c demo from the Phase 8b demo.

Usage:
    venv/bin/python scripts/add_phase8c_demo.py [source.dhelms] [output.dhelms] [--overwrite]

Defaults: source "Phase 8/testProject/Phase8bDemo.dhelms" (the tester's 8b
demo, with everything in it), output "Phase 8/testProject/Phase8cDemo.dhelms".
The source is only copied, never changed; an existing output is NOT replaced
unless --overwrite is given.

Everything in the source stays as it is. Added (Phase 8c-1, busbars and
Infrastructure, design log §136):
  Library — busbar BB-CU-6H (6 holes, 250 A, Cu tinned, 150 mm²; holes 1–5
  M8 with the Terminal Group BUSBAR-RINGS-M8, hole 6 M10 without), busbar
  BB-CU-2H-M6, ring terminals RING-M8-16to25mm² / RING-M8-35to50mm², power
  connector TE-POWER-2P, wire type WIRE-25mm²-RD.
  Vehicle section "Battery Box": BB1 (BB-CU-6H) and BB2 (BB-CU-2H-M6) — both
  under Infrastructure in the Device Tree and in the Infrastructure BOM; BB2
  is "Also in harness BOM: Power Harness 8c".
  Sheet "Busbars 8c" — BB1 hole 1 → X40:1 and hole 2 → X40:2 (80 A each,
  ring terminals chosen automatically); on purpose: hole 3 → X41:1 and
  X41:2 at 150 A each (BUSBAR_CURRENT: 300 A on a 250 A busbar) and a wire
  on hole 6 with no ring terminal (BUSBAR_TERMINAL). X40 / X41 are in the
  new harness "Power Harness 8c"; its harness sheet shows them and BB1 as
  a reference.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_SOURCE = ROOT / "Phase 8" / "testProject" / "Phase8bDemo.dhelms"
DEFAULT_OUT = ROOT / "Phase 8" / "testProject" / "Phase8cDemo.dhelms"


def main(source: Path, out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    from app.canvas.items.wire_item import WireItem
    from app.database import busbars as bbq
    from app.database import component_queries as cq
    from app.database import harness_queries as hq
    from app.database import instance_queries as iq
    from app.database import wire_type_queries as wtq
    from app.database.connection import db
    from app.models.component import Component, ComponentPin, TerminalGroup, TerminalGroupEntry, default_attributes
    from app.models.instance import HarnessData, InstanceData, PlacementData, VehicleSection
    from app.models.net import Point
    from app.models.project import project
    from app.utils.wire_geometry import simplify
    from app.windows.main_window import MainWindow

    for stale in (out, Path(f"{out}-wal"), Path(f"{out}-shm"), out.with_suffix(".json")):
        stale.unlink(missing_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)
    project.name = "Phase 8c Demo"

    names = {c.name for c in cq.get_all_components()}
    new_names = ("BB-CU-6H", "BB-CU-2H-M6", "RING-M8-16to25mm²", "RING-M8-35to50mm²", "TE-POWER-2P",
                 "WIRE-25mm²-RD")
    taken = [n for n in new_names if n in names] + [
        r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")
        if r["designation"] in ("BB1", "BB2", "X40", "X41")]
    if taken:
        raise SystemExit(f"The project already has {', '.join(taken)}: nothing added.")

    # ── Library ──────────────────────────────────────────────────────────────
    def ring(name: str, lo: float, hi: float) -> int:
        return cq.create_component(Component(
            name=name, component_type="terminal", sub_type="ring", manufacturer="Demo",
            description=f"Ring terminal M8, {lo:g}–{hi:g} mm² (demo data)",
            attributes={"min_cross_section_mm2": lo, "max_cross_section_mm2": hi, "inner_diameter_mm": 8.4}))
    rings = cq.create_terminal_group(TerminalGroup(
        name="BUSBAR-RINGS-M8", description="ring terminals for M8 busbar studs (demo)",
        entries=[TerminalGroupEntry(terminal_component_id=ring("RING-M8-16to25mm²", 16, 25),
                                    min_cross_section_mm2=16, max_cross_section_mm2=25),
                 TerminalGroupEntry(terminal_component_id=ring("RING-M8-35to50mm²", 35, 50),
                                    min_cross_section_mm2=35, max_cross_section_mm2=50)]))

    def busbar(name: str, holes: int, stud: str, rating: float, xs: float, pn: str) -> int:
        cid = cq.create_component(Component(
            name=name, component_type="busbar", manufacturer="Demo", part_number=pn,
            description=f"Copper busbar, {holes} holes {stud}",
            attributes={**default_attributes("busbar"), "num_holes": holes, "stud_size": stud,
                        "current_rating_a": rating, "cross_section_mm2": xs}))
        cq.generate_busbar_holes(cid, holes, stud)
        return cid

    bb_big = busbar("BB-CU-6H", 6, "M8", 250.0, 150.0, "BB-6H-250")
    pins = cq.get_pins(bb_big)
    for p in pins[:5]:
        p.terminal_group_id = rings              # holes 1–5: ring terminals chosen automatically
    pins[5].stud_size = "M10"                    # hole 6: M10, no ring group (BUSBAR_TERMINAL on purpose)
    cq.save_pins(bb_big, pins)
    bb_small = busbar("BB-CU-2H-M6", 2, "M6", 80.0, 40.0, "BB-2H-80")
    power = cq.create_component(Component(
        name="TE-POWER-2P", component_type="connector", manufacturer="Demo", part_number="PWR-2P-25",
        description="Power connector 2-pole, 25 mm² (demo)",
        attributes={**default_attributes("connector"), "num_cavities": 2},
        pins=[ComponentPin(pin_number=str(i), pin_name=f"P{i}", gender="female", pin_type="power") for i in (1, 2)]))
    wire25 = cq.create_component(Component(
        name="WIRE-25mm²-RD", component_type="wire", description="Single core 25 mm², red",
        attributes={"cross_section_mm2": 25.0, "insulation_material": "PVC", "voltage_rating_v": 60,
                    "temperature_rating_c": 105, "outer_diameter_mm": 9.0, "color": "RD"}))

    # ── Section, harness, sheet ──────────────────────────────────────────────
    section = iq.create_vehicle_section(VehicleSection(name="Battery Box"))
    harness = iq.create_harness(HarnessData(name="Power Harness 8c"))
    sheet = project.create_sheet("Busbars 8c", "logical", "A3", 420.0, 297.0)

    def place(component_id: int, desig: str, x: float, y: float, *, sec=None, har=None) -> int:
        inst = iq.create_instance(InstanceData(component_id=component_id, designation=desig,
                                               vehicle_section_id=sec, harness_id=har))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=x, y_mm=y, is_main=True))
        return inst

    bb1 = place(bb_big, "BB1", 60, 100, sec=section)
    bb2 = place(bb_small, "BB2", 60, 220, sec=section)
    bbq.set_bom_harness(bb2, harness)            # delivered with Power Harness 8c
    x40 = place(power, "X40", 260, 70, har=harness)
    x41 = place(power, "X41", 260, 170, har=harness)

    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)

    def scene():
        assert win._scene is not None
        return win._scene

    def draw(points: list[Point]) -> int:
        before = {it.segment_id for it in scene().items() if isinstance(it, WireItem)}
        scene().wire_drawn.emit(points)
        (made,) = {it.segment_id for it in scene().items() if isinstance(it, WireItem)} - before
        return made

    def props(seg_id: int, amps: float) -> None:
        conn = wtq.ensure_segment_connection(seg_id)
        wtq.apply_wire_properties(conn.id, wire25, amps, None, None, note="demo project")

    at = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in scene().pin_hits()}
    for k, (hole, inst, pin, amps) in enumerate((("1", x40, "1", 80.0), ("2", x40, "2", 80.0),
                                                 ("3", x41, "1", 150.0), ("3", x41, "2", 150.0))):
        a, b = at[(bb1, hole)], at[(inst, pin)]
        y = a.y + 14 + 6 * k
        x = b.x - 12 - 5 * k
        props(draw(simplify([a, Point(a.x, y), Point(x, y), Point(x, b.y), b])), amps)
    h6 = at[(bb1, "6")]                                       # on purpose: no ring terminal
    props(draw([h6, Point(h6.x, h6.y + 40), Point(h6.x + 25, h6.y + 40)]), 20.0)
    win._sync_wires()

    hsheet = project.create_sheet("Power Harness 8c", "harness", "A3", 420.0, 297.0, harness_id=harness)
    n_bb = hq.add_reference_node(hsheet, bb1, 60, 150)
    bp = hq.add_breakout(hsheet, 200, 150)
    n40 = hq.add_connector_node(hsheet, x40, 360, 100)
    n41 = hq.add_connector_node(hsheet, x41, 360, 200)
    for a_node, b_node, length in ((n_bb, bp, 600), (bp, n40, 250), (bp, n41, 300)):
        hq.set_segment_length(hq.add_segment(a_node.id, b_node.id).id, length)
    project.save_project()
    print(f"Phase 8c demo written to: {out}\n  (from {source}, which is unchanged)")
    project.close_project()
    win.close()
    del app


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--overwrite"]
    source = Path(args[0]).resolve() if args else DEFAULT_SOURCE
    target = Path(args[1]).resolve() if len(args) > 1 else DEFAULT_OUT
    if target.exists() and "--overwrite" not in sys.argv:
        sys.exit(f"{target} already exists and may hold hand-testing changes.\n"
                 "Pass --overwrite to replace it, or give another output file.")
    if target == source:
        sys.exit("The output must not be the source.")
    main(source, target)
