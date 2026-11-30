# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 10/testProject/Phase10aDemo.dhelms for the hand test of AI
access (design log §149, §150): Claude Code reading the open project and
showing items on the canvas.

Made from Phase 9/testProject/Phase145Demo.dhelms (the Lead Fitting demo,
left unchanged — copied first) with only the project name changed, so the
answers Claude Code gives can be checked against a known project: 19 sheets,
A10 (PUMP-CTRL as PUMP-KIT), X16 on "Devices 8c-3", CAN_H on "HV_01" and
"Mating 8c-2", one DEVICE_PIN_WIRED error on "Devices 8c-3".

    python scripts/add_phase10a_demo.py [source] [out]
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEFAULT_SOURCE = ROOT / "Phase 9" / "testProject" / "Phase145Demo.dhelms"
DEFAULT_OUT = ROOT / "Phase 10" / "testProject" / "Phase10aDemo.dhelms"


def main(source: Path, out: Path, name: str = "Phase 10a AI Access Demo") -> None:
    from app.models.project import project

    if out.exists():
        raise SystemExit(f"{out} exists already — the demo files are the tester's; not overwritten.")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)                          # upgrades the copy to the current schema
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()
    project.name = name
    project.save_project()
    project.close_project(save=False)
    print(f"Written: {out}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
