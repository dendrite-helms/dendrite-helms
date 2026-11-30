# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — make the Phase 8c-2 demo from the Phase 8c demo.

Usage:
    venv/bin/python scripts/add_phase8c2_demo.py [source.dhelms] [output.dhelms] [--overwrite]

Defaults: source "Phase 8/testProject/Phase8cDemo.dhelms" (the tester's 8c
demo, with everything in it), output "Phase 8/testProject/Phase8c2Demo.dhelms".
The source is only copied, never changed; an existing output is NOT replaced
unless --overwrite is given.

Everything in the source stays as it is. Added (design log §137):
  Mating — Mates with lists: DT04-2P ↔ DT06-2S, DT04-4P ↔ DT06-4S (new),
  HVC-280-2P-F ↔ HVC-280-2P-M. TE-MCP-2P lists nothing.
  Sheet "Mating 8c-2":
    X50 (DT04-4P, Engine Harness) and X51 (DT06-4S, Body Harness), apart,
    with wires: X50 pins 1 / 2 on CAN_H / CAN_L, X51 pin 1 on CAN_HIGH,
    pin 2 on CAN_L — snapping X51 onto X50 asks "connect?" (CAN_HIGH →
    CAN_H); CAN_L is already the same name.
    X52 (DT04-2P) and X53 (DT06-2S), drawn snapped together, with wires:
    mated, their nets pass through (one net per pin).
    X55 (DT04-2P) and X54 (TE-MCP-2P), apart: X54 does not snap onto X55
    (TE-MCP-2P has no Mates with list).
  Busbars — BB-CU-6H's holes get positions (15, 45, 75, 105, 135, 200 mm)
  and purposes, so BB1 is drawn with its holes where they are; hole 4 is
  M10 now, and a new wire there gets an M8 ring terminal from the Terminal
  Group (BUSBAR_RING_SIZE). BB-CU-2H-M6 has no datasheet rating: it uses the
  calculated one (enclosed).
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

DEFAULT_SOURCE = ROOT / "Phase 8" / "testProject" / "Phase8cDemo.dhelms"
DEFAULT_OUT = ROOT / "Phase 8" / "testProject" / "Phase8c2Demo.dhelms"


def main(source: Path, out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    from app.canvas.items.wire_item import WireItem
    from app.database import component_queries as cq
    from app.database import instance_queries as iq
    from app.database import matings as mq
    from app.database import net_queries as nq
    from app.database import wire_type_queries as wtq
    from app.database.connection import db
    from app.models.component import Component, ComponentPin
    from app.models.instance import InstanceData, PlacementData
    from app.models.net import Point
    from app.models.project import project
    from app.windows.main_window import MainWindow

    for stale in (out, Path(f"{out}-wal"), Path(f"{out}-shm"), out.with_suffix(".json")):
        stale.unlink(missing_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):     # the upgrade's backup of the copy
        bak.unlink()
    project.name = "Phase 8c-2 Demo"

    comp = {c.name: c.id for c in cq.get_all_components()}
    need = ("DT04-2P", "DT06-2S", "DT04-4P", "TE-MCP-2P", "HVC-280-2P-F", "HVC-280-2P-M", "BB-CU-6H",
            "BB-CU-2H-M6", "WIRE-25mm²-RD")
    missing = [n for n in need if n not in comp]
    taken = [n for n in ("DT06-4S",) if n in comp] + [
        r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")
        if r["designation"] in ("X50", "X51", "X52", "X53", "X54", "X55")]
    if missing or taken:
        raise SystemExit(f"Not the 8c demo: missing {missing}, already there {taken}: nothing added.")
    harness = {r["name"]: r["id"] for r in db.fetchall("SELECT id, name FROM harnesses")}

    # ── Library: Mates with ──────────────────────────────────────────────────
    dt06_4s = cq.create_component(Component(
        name="DT06-4S", component_type="connector", manufacturer="Deutsch", part_number="DT06-4S",
        description="4-way DT plug, socket contacts",
        attributes={"num_cavities": 4, "pitch_mm": 5.0, "ip_rating": "IP69K", "gender": "female",
                    "mating_system": "DT"},
        pins=[ComponentPin(pin_number=str(i), pin_name=f"Pin {i}", gender="female") for i in range(1, 5)]))
    for a, b in (("DT04-2P", "DT06-2S"), ("HVC-280-2P-F", "HVC-280-2P-M")):
        mq.add_mate(comp[a], comp[b])
    mq.add_mate(comp["DT04-4P"], dt06_4s)

    # ── Busbars: hole positions and purposes, M10 hole 4, calculated rating ──
    holes = cq.get_pins(comp["BB-CU-6H"])
    for pin, pos, purpose in zip(holes, (15, 45, 75, 105, 135, 200),
                                 ("Main +", "Inverter", "DC/DC", "", "", "Fuse box")):
        pin.position_mm, pin.purpose = float(pos), purpose
    holes[3].stud_size = "M10"                 # its Terminal Group still gives M8 rings: too small
    cq.save_pins(comp["BB-CU-6H"], holes)
    small = cq.get_component(comp["BB-CU-2H-M6"])
    assert small is not None
    small.attributes.update({"current_rating_a": 0.0, "mounting": "enclosed", "enclosed_factor": 0.8,
                             "max_temperature_c": 105.0})
    cq.update_component(small)

    # ── Sheet "Mating 8c-2" ──────────────────────────────────────────────────
    sheet = project.create_sheet("Mating 8c-2", "logical", "A3", 420.0, 297.0)

    def place(cid: int, desig: str, x: float, y: float, har: str, mirror: bool = False) -> int:
        inst = iq.create_instance(InstanceData(component_id=cid, designation=desig, harness_id=harness[har]))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=x, y_mm=y,
                                          mirror_x=mirror, is_main=True))
        return inst

    x50 = place(comp["DT04-4P"], "X50", 120, 60, "Engine Harness")
    x51 = place(dt06_4s, "X51", 200, 60, "Body Harness", mirror=True)
    x52 = place(comp["DT04-2P"], "X52", 120, 150, "Engine Harness")
    x53 = place(comp["DT06-2S"], "X53", 126, 150, "Body Harness", mirror=True)    # faces meet: mated
    x55 = place(comp["DT04-2P"], "X55", 120, 220, "Engine Harness")
    x54 = place(comp["TE-MCP-2P"], "X54", 200, 220, "Body Harness", mirror=True)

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

    at = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in scene().pin_hits()}
    wires: dict[tuple[int, str], int] = {}
    for inst, pins, dx in ((x50, "1234", -40), (x51, "1234", 40), (x52, "12", -40), (x53, "12", 40),
                           (x55, "12", -40), (x54, "12", 40)):
        for num in pins:
            p = at[(inst, num)]
            wires[(inst, num)] = draw([p, Point(p.x + dx, p.y)])
    win._sync_wires()

    def name(inst: int, num: str, net: str) -> None:
        seg = next(s for s in nq.get_wire_segments_for_sheet(sheet) if s.id == wires[(inst, num)])
        nq.rename_net(seg.net_id, net, join=True)
    for inst, num, net in ((x50, "1", "CAN_H"), (x50, "2", "CAN_L"), (x51, "1", "CAN_HIGH"), (x51, "2", "CAN_L")):
        name(inst, num, net)
    win._sync_wires()

    # Busbars 8c: a wire on BB1 hole 4 (M10 now) — the ring from its group is M8.
    bsheet_row = db.fetchone("SELECT id FROM sheets WHERE name = 'Busbars 8c'")
    bb1_row = db.fetchone("SELECT id FROM component_instances WHERE designation = 'BB1'")
    if bsheet_row is None or bb1_row is None:
        raise SystemExit("Not the 8c demo: no sheet 'Busbars 8c' or no BB1.")
    win._open_sheet(bsheet_row["id"])
    bb1 = bb1_row["id"]
    hole4 = next(Point(h.x, h.y) for h in scene().pin_hits() if h.instance_id == bb1 and h.pin_number == "4")
    seg = draw([hole4, Point(hole4.x, hole4.y + 60), Point(hole4.x + 18, hole4.y + 60)])
    wtq.apply_wire_properties(wtq.ensure_segment_connection(seg).id, comp["WIRE-25mm²-RD"], 40.0, None, None,
                              note="demo project")
    win._sync_wires()

    project.save_project()
    print(f"Phase 8c-2 demo written to: {out}\n  (from {source}, which is unchanged)")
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
