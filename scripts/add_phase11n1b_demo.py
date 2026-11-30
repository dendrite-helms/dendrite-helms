# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11n1bDemo.dhelms for the hand test of design
log §176 points 13–20 (test points as a special kind of connector): the 11n-1
demo (scripts/add_phase11n1_demo.py) plus two terminals in the library,
MX-064-F (Molex female crimp pin, part number 1-1234567-1, 0.35–0.75 mm²) and
FASTON-6.3-F (no part number, 1.5–2.5 mm²), and on sheet "Test points 11n":
  - TP10.1 (on R10:1): pin MX-064-F, Show pin on;
  - TP10.2: pin FASTON-6.3-F, Show pin on;
  - TP10.3: pin MX-064-F, Show pin off;
  - TP10.4: no pin.
Refuses to overwrite.

    python scripts/add_phase11n1b_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import add_phase11m_demo  # noqa: E402
import add_phase11n1_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11n1bDemo.dhelms"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    add_phase11n1_demo.main(source, out)            # refuses when `out` exists

    from PySide6.QtWidgets import QApplication

    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Phase 11n-1 Test Point Pins Demo"
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    check = add_phase11m_demo._check
    check(win.ai_edit("Pins", [
        {"op": "create_component", "type": "signal terminal", "name": "MX-064-F", "part_number": "1-1234567-1",
         "description": "Molex 0.64 female crimp pin",
         "attributes": {"min_cross_section_mm2": 0.35, "max_cross_section_mm2": 0.75}},
        {"op": "create_component", "type": "signal terminal", "name": "FASTON-6.3-F",
         "description": "Faston 6.3 female receptacle",
         "attributes": {"min_cross_section_mm2": 1.5, "max_cross_section_mm2": 2.5}},
    ], library_add=True))
    check(win.ai_edit("Test point pins", [
        {"op": "set_item", "item": "TP10.1", "pin": "MX-064-F", "show_pin": True},
        {"op": "set_item", "item": "TP10.2", "pin": "FASTON-6.3-F", "show_pin": True},
        {"op": "set_item", "item": "TP10.3", "pin": "MX-064-F"},
    ]))
    project.save_project()
    print(f"{out.name}: TP10.1 pin MX-064-F shown, TP10.2 FASTON-6.3-F shown, TP10.3 MX-064-F hidden, TP10.4 none")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
