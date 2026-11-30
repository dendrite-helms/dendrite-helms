# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11e1Demo.dhelms for the hand test of views
from STEP models (design log §163, Phase 11e part 1): the project of
scripts/add_phase11c3_demo.py (built afresh — the earlier demos are left as
they are), named "Phase 11e Views Demo".

The library's DT04-4P gets its views from the manufacturer's STEP model in
"STEP samples/c-dt04-4p-a-3d.stp" (the user's file): Top (picture 3, turned
once), Pin side (picture 5, the mating face) and Cable side (picture 6, the
numbered seal holes), with its 3D model. So X7 (Engine Harness), X8
(Sheet 9) and X62 (Pump Harness 8c-3) show the top view on their blocks;
X7 also shows its pin side view beside it. Every other part has no views
and looks as before.

Refuses to overwrite.

    python scripts/add_phase11e1_demo.py [source] [out] [step file]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import add_phase11c3_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11e1Demo.dhelms"
DEFAULT_STEP = ROOT / "STEP samples" / "c-dt04-4p-a-3d.stp"
CHOICES = {"+X": ("", 0, False), "-X": ("", 0, False), "+Y": ("top", 1, False),
           "-Y": ("", 0, False), "+Z": ("pin_side", 0, False), "-Z": ("cable_side", 0, False)}


def main(source: Path, out: Path, step: Path) -> None:
    if not step.is_file():
        raise SystemExit(f"No STEP file {step}")
    add_phase11c3_demo.main(source, out)            # refuses when `out` exists

    from app.cad import step_run
    from app.database import part_views as pv
    from app.database.connection import db
    from app.models.project import project

    result = step_run.run(step)
    project.open_project(out)
    project.name = "Phase 11e Views Demo"
    comp = db.fetchone("SELECT id FROM components WHERE name = 'DT04-4P'")
    assert comp is not None
    names = pv.import_step(comp["id"], result, CHOICES)
    x7 = db.fetchone("""
        SELECT hn.id, hn.x_mm, hn.y_mm FROM harness_nodes hn JOIN component_instances ci ON ci.id = hn.instance_id
        WHERE ci.designation = 'X7' AND hn.node_type = 'connector'""")
    assert x7 is not None
    pv.place_view_item(x7["id"], "pin_side", x7["x_mm"] - 50, x7["y_mm"] + 40)
    project.save_project()
    shown = db.fetchall("""
        SELECT ci.designation FROM harness_nodes hn JOIN component_instances ci ON ci.id = hn.instance_id
        WHERE ci.component_id = ? ORDER BY ci.designation""", (comp["id"],))
    model = pv.model(comp["id"])
    print(f"{out.name}: DT04-4P views {', '.join(names)} and its 3D model "
          f"({model.triangle_count if model else 0:,} triangles); top view on "
          f"{', '.join(r['designation'] for r in shown)}; X7's pin side view shown")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT,
         Path(args[2]) if len(args) > 2 else DEFAULT_STEP)
