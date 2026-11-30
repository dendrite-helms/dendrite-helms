# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11pDemo.dhelms for the hand test of design
log §181 (wiring tables for splices; Claude Code placing wiring tables): a
copy of Phase 7/testProject/Phase7cDemo.dhelms brought to the current file
version. Its harness sheet "Lighting Harness" has the splice SP1 (three
ports) on a segment, and connectors X10, X11, X12; X10 already has a wiring
table, SP1 has none. Refuses to overwrite.

    python scripts/add_phase11p_demo.py [source] [out]
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "Phase 7" / "testProject" / "Phase7cDemo.dhelms"
DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11pDemo.dhelms"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if out.exists():
        raise SystemExit(f"{out} exists — not overwritten.")
    shutil.copyfile(source, out)

    from PySide6.QtWidgets import QApplication

    from app.database.connection import db
    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Phase 11p Splice Wiring Tables Demo"
    project.save_project()
    sp1 = len(db.fetchall("SELECT id FROM pins WHERE instance_id = "
                          "(SELECT id FROM component_instances WHERE designation = 'SP1')"))
    tables = [r["designation"] for r in db.fetchall(
        "SELECT ci.designation FROM wiring_tables wt JOIN harness_nodes hn ON hn.id = wt.node_id "
        "JOIN component_instances ci ON ci.id = hn.instance_id ORDER BY ci.designation")]
    print(f"{out.name}: SP1 with {sp1} ports, no table; wiring tables on {', '.join(tables)}")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
