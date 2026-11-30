# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — make the Phase 8c-3 demo from the Phase 8c-2 demo.

Usage:
    venv/bin/python scripts/add_phase8c3_demo.py [source.dhelms] [output.dhelms] [--overwrite]

Defaults: source "Phase 8/testProject/Phase8c2Demo.dhelms" (the tester's 8c-2
demo, with everything in it), output "Phase 8/testProject/Phase8c3Demo.dhelms"
(the second build, with §142's device layout: Phase8c3bDemo.dhelms, given).
The source is only copied, never changed; an existing output is NOT replaced
unless --overwrite is given.

Everything in the source stays as it is. Added (design log §141):
  Library — PUMP-HDR-4 (the pump's built-in 4-way header) and PUMP-PLUG-4
  (its harness counterpart, listed under Mates with); the device PUMP-CTRL:
  built-in X1 (PUMP-HDR-4), attached cable W1 (CABLE-2C-0.5mm², 500 mm,
  ending in DT06-2S as X2), attached cable W2 (300 mm, flying leads) —
  configuration 4 and 5; the device assembly PUMP-KIT (internal part number
  DH-0100): PUMP-CTRL with TE-MCP-2P fitted to W2 as X3; the cable assembly
  CA-DT-1500 (DT04-2P ↔ DT06-2S, 1500 mm, internal part number DH-0200).
  Harness "Pump Harness 8c-3" with its harness sheet.
  Sheet "Devices 8c-3":
    A10 placed as PUMP-KIT in Engine Bay: A10-X1 built-in, A10-X2 at the end
    of its 500 mm cable, A10-X3 fitted to the open-end cable — all pre-wired.
    X60 (PUMP-PLUG-4) snapped onto A10-X1 and X61 (DT04-2P) onto A10-X2, in
    the pump harness, with wires: nets pass through to the pump's pins.
    X62 / X63 at the harness's far ends of those wires.
    A11, a plain PUMP-CTRL (configuration 4 and 5: its supply cable ends in
    flying leads). On purpose: a wire drawn straight to A11-X1 pin 1, as
    an older drawing could have it (DEVICE_PIN_WIRED, §146).
    W20 (CA-DT-1500) in the pump harness; on its harness sheet its route is
    1720 mm for a 1500 mm assembly (ASSEMBLY_LENGTH), and A10's cable shows
    as a locked line to X61.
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

DEFAULT_SOURCE = ROOT / "Phase 8" / "testProject" / "Phase8c2Demo.dhelms"
DEFAULT_OUT = ROOT / "Phase 8" / "testProject" / "Phase8c3Demo.dhelms"


def main(source: Path, out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    from app.canvas import parts_placing as parts
    from app.database import component_queries as cq
    from app.database import harness_queries as hq
    from app.database import instance_queries as iq
    from app.database import matings as mq
    from app.database import net_queries as nq
    from app.database.connection import db
    from app.models import device_parts as dp
    from app.models.component import Component, ComponentPin
    from app.models.instance import HarnessData, InstanceData, PlacementData
    from app.models.net import Point
    from app.models.project import project
    from app.windows.main_window import MainWindow

    for stale in (out, Path(f"{out}-wal"), Path(f"{out}-shm"), out.with_suffix(".json")):
        stale.unlink(missing_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):     # the upgrade's backup of the copy
        bak.unlink()
    project.name = "Phase 8c-3 Demo"

    comp = {c.name: c.id for c in cq.get_all_components()}
    need = ("DT04-2P", "DT04-4P", "DT06-2S", "TE-MCP-2P", "CABLE-2C-0.5mm²")
    taken = [n for n in ("PUMP-HDR-4", "PUMP-PLUG-4", "PUMP-CTRL", "PUMP-KIT", "CA-DT-1500") if n in comp] + [
        r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")
        if r["designation"] in ("A10", "A11", "X60", "X61", "X62", "X63", "W20")]
    missing = [n for n in need if n not in comp]
    if missing or taken:
        raise SystemExit(f"Not the 8c-2 demo: missing {missing}, already there {taken}: nothing added.")
    section = db.fetchone("SELECT id FROM vehicle_sections WHERE name = 'Engine Bay'")
    if section is None:
        raise SystemExit("Not the 8c-2 demo: no section Engine Bay.")

    # ── Library ──────────────────────────────────────────────────────────────
    def connector(name: str, n: int, gender: str, desc: str) -> int:
        return cq.create_component(Component(
            name=name, component_type="connector", manufacturer="Demo", part_number=name, description=desc,
            attributes={"num_cavities": n, "gender": gender},
            pins=[ComponentPin(pin_number=str(i), pin_name=f"Pin {i}", gender=gender) for i in range(1, n + 1)]))
    hdr = connector("PUMP-HDR-4", 4, "male", "Pump controller header, 4-way (built in)")
    plug = connector("PUMP-PLUG-4", 4, "female", "Plug for the pump controller header")
    mq.add_mate(hdr, plug)
    cable = comp["CABLE-2C-0.5mm²"]
    attrs = {"designation_prefix": "A", "voltage_rating_v": 12, "current_rating_a": 8.0,
             # the library's pin layout (§142): its own pins left, the built-in header on the right edge
             "pin_sides": {str(i): "left" for i in range(1, 7)}, **dp.device_parts_attrs(
        dp.DeviceParts(builtin=[dp.BuiltinConnector("X1", hdr)],
                       cables=[dp.AttachedCable("W1", cable, 500, comp["DT06-2S"], "X2",
                                                [dp.Lead(1, "5", "1"), dp.Lead(2, "6", "2")]),
                               dp.AttachedCable("W2", cable, 300, None, "",
                                                [dp.Lead(1, "1"), dp.Lead(2, "2")])]))}
    device = cq.create_component(Component(
        name="PUMP-CTRL", component_type="device", manufacturer="Demo", part_number="PC-12-500",
        description="Coolant pump controller: header, a sensor cable with plug, a supply cable with leads",
        attributes=attrs, pins=[ComponentPin(pin_number=str(i), pin_name=n) for i, n in
                                ((1, "SUPPLY+"), (2, "SUPPLY-"), (3, "-"), (4, "-"), (5, "SENS"), (6, "GND"))]))
    kit = cq.create_component(Component(
        name="PUMP-KIT", component_type="device_assembly", description="PUMP-CTRL with the supply plug fitted",
        internal_part_number="DH-0100", attributes={"designation_prefix": "A", **dp.device_assembly_attrs(
            dp.DeviceAssembly(device, [dp.Fitted("W2", comp["TE-MCP-2P"], "X3", {1: "1", 2: "2"})]))}))
    cq.create_component(Component(
        name="CA-DT-1500", component_type="cable_assembly", manufacturer="Demo", part_number="CA-DT2-1500",
        description="Moulded DT cable assembly, 2-way, 1500 mm", internal_part_number="DH-0200",
        attributes={"designation_prefix": "W", **dp.cable_assembly_attrs(dp.CableAssembly(
            cable, 1500, comp["DT04-2P"], comp["DT06-2S"], [dp.Lead(1, "1", "1"), dp.Lead(2, "2", "2")]))}))
    assembly = next(c.id for c in cq.get_all_components() if c.name == "CA-DT-1500")

    # ── Harness, sheet, items ────────────────────────────────────────────────
    harness = iq.create_harness(HarnessData(name="Pump Harness 8c-3"))
    sheet = project.create_sheet("Devices 8c-3", "logical", "A3", 420.0, 297.0)
    a10 = iq.create_instance(InstanceData(component_id=device, designation="A10", vehicle_section_id=section["id"],
                                          assembly_component_id=kit))
    iq.create_placement(PlacementData(instance_id=a10, sheet_id=sheet, x_mm=60, y_mm=60, is_main=True))
    parts.place_parts(a10, sheet)
    a11 = iq.create_instance(InstanceData(component_id=device, designation="A11", vehicle_section_id=section["id"]))
    iq.create_placement(PlacementData(instance_id=a11, sheet_id=sheet, x_mm=60, y_mm=170, is_main=True))
    parts.place_parts(a11, sheet)
    w20 = iq.create_instance(InstanceData(component_id=assembly, designation="W20", harness_id=harness))
    parts.place_parts(w20, sheet, 120, 260)

    child = {r["designation"]: r["id"] for r in db.fetchall(
        "SELECT id, designation FROM component_instances WHERE parent_instance_id = ?", (a10,))}
    pos = {p.instance_id: p for p in iq.get_placements_for_sheet(sheet)}

    def mate(desig: str, cid: int, onto: int) -> int:
        """A harness connector drawn snapped onto a device connector (mirrored, faces meeting)."""
        target = pos[onto]
        inst = iq.create_instance(InstanceData(component_id=cid, designation=desig, harness_id=harness))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=target.x_mm + 6.0,
                                          y_mm=target.y_mm, mirror_x=True, is_main=True))
        return inst
    x60 = mate("X60", plug, child["A10-X1"])
    x61 = mate("X61", comp["DT04-2P"], child["A10-X2"])
    far = {}                                                # the harness's far ends of X60's / X61's wires
    for desig, cid, near in (("X62", comp["DT04-4P"], x60), ("X63", comp["DT04-2P"], x61)):
        far[near] = iq.create_instance(InstanceData(component_id=cid, designation=desig, harness_id=harness))
        iq.create_placement(PlacementData(instance_id=far[near], sheet_id=sheet,
                                          x_mm=pos[child["A10-X1" if near == x60 else "A10-X2"]].x_mm + 80,
                                          y_mm=pos[child["A10-X1" if near == x60 else "A10-X2"]].y_mm, is_main=True))

    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)

    def scene():
        assert win._scene is not None
        return win._scene

    at = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in scene().pin_hits()}
    for inst, pins_ in ((x60, "1234"), (x61, "12")):
        for num in pins_:
            scene().wire_drawn.emit([at[(inst, num)], at[(far[inst], num)]])
    a11_x1 = next(r["id"] for r in db.fetchall("SELECT id FROM component_instances WHERE designation = 'A11-X1'"))
    p = at[(a11_x1, "1")]                                   # on purpose: straight to the pin, nothing mated
    scene().wire_drawn.emit([p, Point(p.x + 16, p.y), Point(p.x + 16, p.y - 12)])   # outward: X1 is on the border
    win._sync_wires()
    for inst, num, net in ((x60, "1", "PUMP_CAN_H"), (x60, "2", "PUMP_CAN_L"), (x61, "1", "PUMP_SENS")):
        pin = at[(inst, num)]
        seg = next(s for s in nq.get_wire_segments_for_sheet(sheet)
                   if abs(s.points[0].x - pin.x) < 0.01 and abs(s.points[0].y - pin.y) < 0.01)
        nq.rename_net(seg.net_id, net, join=True)
    win._sync_wires()

    # ── Harness sheet ────────────────────────────────────────────────────────
    hsheet = project.create_sheet("Pump Harness 8c-3", "harness", "A3", 420.0, 297.0, harness_id=harness)
    ends = {r["designation"]: r["id"] for r in db.fetchall(
        "SELECT id, designation FROM component_instances WHERE parent_instance_id = ?", (w20,))}
    n_dev = hq.add_reference_node(hsheet, a10, 60, 80)
    n60 = hq.add_connector_node(hsheet, x60, 200, 60)
    n61 = hq.add_connector_node(hsheet, x61, 200, 120)
    bp = hq.add_breakout(hsheet, 280, 90)
    n62 = hq.add_connector_node(hsheet, far[x60], 370, 60)
    n63 = hq.add_connector_node(hsheet, far[x61], 370, 120)
    for a, b, length in ((n60, bp, 300), (n61, bp, 250), (bp, n62, 400), (bp, n63, 350)):
        hq.set_segment_length(hq.add_segment(a.id, b.id).id, length)
    e1 = hq.add_connector_node(hsheet, ends["W20-X1"], 60, 220)
    e2 = hq.add_connector_node(hsheet, ends["W20-X2"], 340, 220)
    hq.set_segment_length(hq.add_segment(e1.id, e2.id).id, 1720)      # on purpose: 1500 mm assembly
    del n_dev
    project.save_project()
    print(f"Phase 8c-3 demo written to: {out}\n  (from {source}, which is unchanged)")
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
