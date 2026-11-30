# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11e2Demo.dhelms for the hand test of drawn
symbols (design log §163, Phase 11e part 2a): the project of
scripts/add_phase11e1_demo.py (built afresh — the earlier demos are left as
they are), named "Phase 11e Symbols Demo".

Added: the starter set of 15 symbols; three devices — RELAY-5P (pins 30, 85,
86, 87, 87a; drawn with the 5-pin relay symbol), FUSE-10A (pins 1, 2; the
fuse symbol) and RELAY-NUM (pins 1 … 5, still a box: for the Symbol Pins
test) — and a logical sheet "Symbols 11e" with K1 (RELAY-5P), F1 (FUSE-10A)
and K2 (RELAY-NUM). PUMP-CTRL (a built-in connector, two attached cables)
keeps its box: for the Draw… test.

Refuses to overwrite.

    python scripts/add_phase11e2_demo.py [source] [out] [step file]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import add_phase11e1_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11e2Demo.dhelms"


def main(source: Path, out: Path, step: Path) -> None:
    add_phase11e1_demo.main(source, out, step)        # refuses when `out` exists

    from app.database import component_queries as cq
    from app.database import drawn_symbols as ds
    from app.database import instance_queries as iq
    from app.models.component import Component, ComponentPin
    from app.models.instance import InstanceData, PlacementData
    from app.models.project import project

    project.open_project(out)
    project.name = "Phase 11e Symbols Demo"
    added = ds.add_starter_set()

    def device(name: str, prefix: str, pins: tuple[str, ...]) -> int:
        return cq.create_component(Component(
            name=name, component_type="device", attributes={"designation_prefix": prefix},
            pins=[ComponentPin(pin_number=n, pin_name=f"Pin {n}") for n in pins]))

    relay = device("RELAY-5P", "K", ("30", "85", "86", "87", "87a"))
    fuse = device("FUSE-10A", "F", ("1", "2"))
    numbered = device("RELAY-NUM", "K", ("1", "2", "3", "4", "5"))
    relay_sym, fuse_sym = ds.by_name("Relay 5-pin changeover (30, 85, 86, 87, 87a)"), ds.by_name("Fuse")
    assert relay_sym is not None and fuse_sym is not None
    ds.use(relay, relay_sym.id)
    ds.use(fuse, fuse_sym.id)
    sheet = project.create_sheet("Symbols 11e", "logical", "A3", 420, 297)
    for comp, desig, x, y in ((relay, "K1", 100.0, 80.0), (fuse, "F1", 60.0, 40.0), (numbered, "K2", 220.0, 80.0)):
        inst = iq.create_instance(InstanceData(component_id=comp, designation=desig))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=x, y_mm=y, is_main=True))
    project.save_project()
    print(f"{out.name}: {len(added)} starter symbols; RELAY-5P and FUSE-10A drawn, RELAY-NUM and PUMP-CTRL boxes; "
          f"sheet 'Symbols 11e' with K1, F1, K2")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT,
         Path(args[2]) if len(args) > 2 else add_phase11e1_demo.DEFAULT_STEP)
