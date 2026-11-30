# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11qDemo.dhelms for the hand test of design
log §182 (markups): a copy of Phase 11/testProject/Phase11pDemo.dhelms (made
by scripts/add_phase11p_demo.py) with markups on three sheets:
  - "Power & Signals": a red circle around F1, a red arrow pointing at it and
    the red text "Check fuse rating: 15 A?";
  - "Lighting": the violet bold 7 mm text "DRAFT" at the top right;
  - "Lighting Harness": a blue dashed rectangle with a light fill around X10
    and its wiring table, and the green text "Board drawing: table beside X10".
Refuses to overwrite.

    python scripts/add_phase11q_demo.py [source] [out]
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "Phase 11" / "testProject" / "Phase11pDemo.dhelms"
DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11qDemo.dhelms"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if out.exists():
        raise SystemExit(f"{out} exists — not overwritten.")
    shutil.copyfile(source, out)

    from PySide6.QtWidgets import QApplication

    from app.database import markup_queries as mq
    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Phase 11q Markups Demo"
    sheets = {s["name"]: s["id"] for s in project.get_sheets()}
    power, lighting, harness = sheets["Power & Signals"], sheets["Lighting"], sheets["Lighting Harness"]
    mq.add(power, "ellipse", 130, 180, 170, 220, colour="red")
    mq.add(power, "arrow", 215, 238, 175, 213, colour="red")
    mq.add(power, "text", 217, 236, text="Check fuse rating: 15 A?", colour="red")
    mq.add(lighting, "text", 330, 25, text="DRAFT", colour="violet", text_mm=7.0, bold=True)
    mq.add(harness, "rect", 20, 135, 172, 210, colour="blue", dashed=True, fill=True)
    mq.add(harness, "text", 20, 214, text="Board drawing: table beside X10", colour="green")
    project.save_project()
    print(f"{out.name}: markups on Power & Signals (3), Lighting (1), Lighting Harness (2)")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
