# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — build a project for hand-testing connector mating snap.

Usage:
    venv/bin/python scripts/build_mating_test_project.py [output.dhelms]

Default output: "Phase 5/testProject/MatingTest.dhelms" (overwritten).

Adds DT06-4S (the 4-way DT plug that mates with the seed library's DT04-4P)
to the seed library, then places unmated pairs facing each other, each with
wires leaving from the back, so dragging one onto the other can be tried:

  X1 DT04-4P (Engine Harness)  ←→  X2 DT06-4S (Body Harness)   should snap
  X3 DT04-2P (Engine Harness)  ←→  X4 DT06-2S (Body Harness)   should snap
  X5 DT04-4P (Engine Harness)  ←→  X6 DT06-2S (Body Harness)   should NOT snap
                                                               (4-way vs 2-way)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 5" / "testProject" / "MatingTest.dhelms"


def main(out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    from app.canvas.items.placement_item import PlacementItem
    from app.database import component_queries as cq
    from app.database import instance_queries as iq
    from app.models.component import Component, ComponentPin
    from app.models.instance import InstanceData, PlacementData
    from app.models.net import Point
    from app.models.project import project
    from app.utils.seed_importer import import_seed_file
    from app.windows.main_window import MainWindow

    out.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("-wal", "-shm"):
        Path(f"{out}{suffix}").unlink(missing_ok=True)
    project.new_project(out, "Mating Test")
    import_seed_file()

    # DT06-4S: 4-way DT plug, socket contacts — counterpart of DT04-4P.
    plug4 = cq.create_component(Component(
        name="DT06-4S", component_type="connector", manufacturer="Deutsch",
        part_number="DT06-4S", description="4-way DT plug, socket contacts",
        attributes={"num_cavities": 4, "pitch_mm": 5.0, "ip_rating": "IP69K",
                    "gender": "female", "mating_system": "DT"},
        pins=[], symbols=[],
    ))
    for i in range(1, 5):
        cq.create_pin(ComponentPin(component_id=plug4, pin_number=str(i),
                                   pin_name=f"Pin {i}", gender="female", pin_type="signal"))

    comp = {c.name: c.id for c in cq.get_all_components()}
    harness = {h.name: h.id for h in iq.get_all_harnesses()}
    sheet = project.create_sheet("Mating", "logical", "A3", 420.0, 297.0)

    def place(cname, desig, x, y, har, mirror=False) -> int:
        inst = iq.create_instance(InstanceData(component_id=comp[cname], designation=desig,
                                               harness_id=harness[har]))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=x, y_mm=y,
                                          mirror_x=mirror, is_main=True))
        return inst

    # Receptacles face right; plugs are mirrored to face left, 30 mm apart.
    pairs = [
        (place("DT04-4P", "X1", 120, 50, "Engine Harness"),
         place("DT06-4S", "X2", 150, 50, "Body Harness", mirror=True)),
        (place("DT04-2P", "X3", 120, 130, "Engine Harness"),
         place("DT06-2S", "X4", 150, 130, "Body Harness", mirror=True)),
        (place("DT04-4P", "X5", 120, 200, "Engine Harness"),
         place("DT06-2S", "X6", 150, 200, "Body Harness", mirror=True)),
    ]

    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)
    scene = win._scene
    assert scene is not None   # a sheet is open
    items = {it.instance_id: it for it in scene.items() if isinstance(it, PlacementItem)}

    # Wires from the back of every pin, 40 mm out, so moving shows them following.
    for left, right in pairs:
        for inst, side in ((left, -1.0), (right, 1.0)):
            for h in scene.pin_hits():
                if h.instance_id == inst:
                    scene.wire_drawn.emit([Point(h.x, h.y), Point(h.x + side * 40.0, h.y)])
    project.save_project()

    print(f"Mating test project written to: {out}\n")
    for left, right in pairs:
        a, b = items[left], items[right]
        print(f"  {a.placement_data.designation} {a.placement_data.component_name:<8} ←→ "
              f"{b.placement_data.designation} {b.placement_data.component_name}")
    project.close_project()
    win.close()
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_OUT)
