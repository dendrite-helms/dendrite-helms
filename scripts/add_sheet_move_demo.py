# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/SheetMoveDemo.dhelms for the hand test of moving
items between logical sheets (design log §157, §158): the known project of
the Phase 10 demos — Phase 9's Phase145Demo, left unchanged — under its own
name, with one more logical sheet, "Moved Items" (A3 landscape, empty), to
move things onto. Refuses to overwrite.

    python scripts/add_sheet_move_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_phase10a_demo import DEFAULT_SOURCE, ROOT, main  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "SheetMoveDemo.dhelms"
NEW_SHEET = "Moved Items"


def add_sheet(out: Path) -> None:
    from app.models.project import project
    project.open_project(out)
    project.create_sheet(NEW_SHEET, "logical", "A3", 420, 297)
    project.save_project()
    project.close_project(save=False)
    print(f'Added the empty logical sheet "{NEW_SHEET}".')


if __name__ == "__main__":
    args = sys.argv[1:]
    target = Path(args[1]) if len(args) > 1 else DEFAULT_OUT
    main(Path(args[0]) if args else DEFAULT_SOURCE, target, "Sheet Move Demo")
    add_sheet(target)
