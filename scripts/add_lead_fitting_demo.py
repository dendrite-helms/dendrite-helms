# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 9/testProject/Phase145Demo.dhelms for the hand test of
connectors fitted to flying leads on the sheet (design log §145, §148).

Made from Phase 8/testProject/Phase8c3cDemo.dhelms, which is left unchanged
(copied first). On the sheet "Devices 8c-3" it already has A2 (a plain
PUMP-CTRL with the flying leads A2-W2) next to a free DT04-2P X16 — the
hand-test case that led to §145 — and A11 (another PUMP-CTRL). Added: two
free TE-MCP-2P connectors, X70 and X71, beside A11's flying leads.

    python scripts/add_lead_fitting_demo.py [source] [out]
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

DEFAULT_SOURCE = ROOT / "Phase 8" / "testProject" / "Phase8c3cDemo.dhelms"
DEFAULT_OUT = ROOT / "Phase 9" / "testProject" / "Phase145Demo.dhelms"


def main(source: Path, out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)     # kept alive while the window code runs
    from app.database import component_queries as cq
    from app.database import instance_queries as iq
    from app.database.connection import db
    from app.models.instance import InstanceData, PlacementData
    from app.models.project import project

    out.parent.mkdir(parents=True, exist_ok=True)
    for stale in (out, Path(f"{out}-wal"), Path(f"{out}-shm"), out.with_suffix(".json")):
        stale.unlink(missing_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)                          # upgrades the copy to the current schema
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()
    project.name = "Phase 9 Lead Fitting Demo"
    sheet = db.fetchone("SELECT id FROM sheets WHERE name = 'Devices 8c-3'")
    if sheet is None:
        raise SystemExit("The source has no sheet 'Devices 8c-3'.")
    mcp = next((c for c in cq.get_all_components("connector") if c.name == "TE-MCP-2P"), None)
    if mcp is None:
        raise SystemExit("The source library has no TE-MCP-2P.")
    for desig, y in (("X70", 200.0), ("X71", 222.0)):
        if db.fetchone("SELECT 1 FROM component_instances WHERE designation = ?", (desig,)):
            continue
        inst = InstanceData(component_id=mcp.id, designation=desig)
        iq.create_instance(inst)
        iq.create_placement(PlacementData(instance_id=inst.id, sheet_id=sheet["id"], x_mm=12.0, y_mm=y,
                                          is_main=True))
    db.commit()
    project.save_project()
    project.close_project(save=False)
    print(f"Written: {out}")
    del app


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
