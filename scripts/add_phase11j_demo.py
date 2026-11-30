# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11jDemo.dhelms for the hand test of design log
§172 (11j, built-in connector pin names inside the device): the 11g-2 demo
(scripts/add_phase11g2_demo.py) with names on CL-AUX-4's pins (A20-C2: GND,
IO23 TACH OUT, +12V KL15 SWITCHED SUPPLY, and pin 4 left as "Pin 4"). The
device CLUSTER-DEMO is not ticked yet — the tester ticks "Show built-in
connector pin names". Refuses to overwrite.

    python scripts/add_phase11j_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import add_phase11g2_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11jDemo.dhelms"
NAMES = ["GND", "IO23 TACH OUT", "+12V KL15 SWITCHED SUPPLY", "Pin 4"]


def main(source: Path, out: Path) -> None:
    add_phase11g2_demo.main(source, out)            # refuses when `out` exists
    from app.database import component_queries as cq
    from app.database.connection import db
    from app.models.project import project
    project.open_project(out)
    project.name = "Phase 11j Pin Names Demo"
    aux = db.fetchone("SELECT id FROM components WHERE name = 'CL-AUX-4'")
    assert aux is not None
    for pin, name in zip(cq.get_pins(aux["id"]), NAMES):
        db.execute("UPDATE pins SET pin_name = ? WHERE id = ?", (name, pin.id))
    db.commit()
    project.save_project()
    print(f"{out.name}: CL-AUX-4 (A20-C2) pins named " + ", ".join(NAMES))
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
