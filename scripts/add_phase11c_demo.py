# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11cDemo.dhelms for the hand test of PDF and
printing (design log §162): the known project of the Phase 10 demos (Phase 9's
Phase145Demo, left unchanged — copied first), with

* the title block switched on for every sheet where nothing drawn lies under it,
  company and project fields filled;
* "Power & Signals" released as A (nothing marked), "Lighting" released as A
  and then given a new title (CHANGED SINCE A); every other sheet a draft;
* a new harness sheet "Dashboard Harness" of 8000 × 1500 mm at 1:1 for the
  Dashboard Harness (longer than 5.08 m: the UserUnit / real-size test);
* "Test Harness V02" (2000 × 800 mm, 1:1) for tiles.

Refuses to overwrite.

    python scripts/add_phase11c_demo.py [source] [out]
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11cDemo.dhelms"


def main(source: Path, out: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from app.database import revisions
    from app.database import title_block as tb
    from app.database.connection import db
    from app.models.project import project

    _app = QApplication.instance() or QApplication([])
    if out.exists():
        raise SystemExit(f"{out} exists already — the demo files are the tester's; not overwritten.")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)                          # upgrades the copy to the current schema
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()
    project.name = "Phase 11c PDF Demo"
    tb.set_project_fields(company="Dendrite Test GmbH", project_number="P-11C", customer="Test Customer",
                          vehicle_type="Utility Van", standard="ISO 7200")
    harness = db.fetchone("SELECT id FROM harnesses WHERE name = 'Dashboard Harness'")
    long_id = project.create_sheet("Dashboard Harness", "harness", "Custom", 8000, 1500,
                                   harness_id=harness["id"] if harness else None, true_scale=True)
    for s in project.get_sheets():                 # on, where nothing drawn lies under it
        tb.set_shown(s["id"], title_block=True, frame=True)
        if tb.under_block(s["id"]):
            tb.set_shown(s["id"], title_block=False)
    by_name = {s["name"]: s["id"] for s in project.get_sheets()}
    revisions.release(by_name["Power & Signals"], "First issue", "Demo")
    revisions.release(by_name["Lighting"], "First issue", "Demo")
    tb.set_sheet_fields(by_name["Lighting"], title="Lighting — front and rear")
    project.save_project()
    shown = {name: revisions.status(by_name[name]).shown for name in ("Power & Signals", "Lighting")}
    blocks = [s["name"] for s in project.get_sheets() if tb.shown(s["id"])[0]]
    project.close_project(save=False)
    print(f"Written: {out} (long sheet id {long_id}; revisions {shown}; title block on {len(blocks)}: {blocks})")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
