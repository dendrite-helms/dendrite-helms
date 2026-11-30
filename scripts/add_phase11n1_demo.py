# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11n1Demo.dhelms for the hand test of design
log §176 part 1 (11n-1, test points on device pins, turning, label and
harness fixes): the 11m demo (scripts/add_phase11m_demo.py) plus a logical
sheet "Test points 11n" with
  - R10 RESISTOR-1K and R11 RESISTOR-2K2 (drawn Resistor symbols) and Q10
    TRANSISTOR-NPN (a box), sketched with wires straight from their pins to
    X90 PLUG-6F: R10:1–X90:1, R10:2–X90:2, R11:1–X90:3, Q10:B–X90:4;
  - test contact set TP10 (MX-064-TP, 4 contacts): TP10.1 put on R10:1 by
    Claude Code (its wire moved onto TP10.1), TP10.2–TP10.4 loose, for the
    hand test;
  - R11 turned 90° (standing) by Claude Code;
  - X90 in harness "TH1 Tach test harness".
Refuses to overwrite.

    python scripts/add_phase11n1_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import add_phase11m_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11n1Demo.dhelms"
SHEET = "Test points 11n"
HARNESS = "TH1 Tach test harness"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    add_phase11m_demo.main(source, out)             # refuses when `out` exists

    from PySide6.QtWidgets import QApplication

    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Phase 11n-1 Test Points Demo"
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    check = add_phase11m_demo._check
    check(win.ai_edit("Sheet", [{"op": "create_sheet", "name": SHEET}]))
    check(win.ai_edit("Parts", [
        {"op": "place_item", "component": "PLUG-6F", "sheet": SHEET, "designation": "X90", "to": {"zone": "C7"},
         "harness": HARNESS},
        {"op": "place_item", "component": "RESISTOR-1K", "sheet": SHEET, "designation": "R10", "to": {"zone": "B2"}},
        {"op": "place_item", "component": "RESISTOR-2K2", "sheet": SHEET, "designation": "R11", "to": {"zone": "D2"},
         "rotate": 90},
        {"op": "place_item", "component": "TRANSISTOR-NPN", "sheet": SHEET, "designation": "Q10",
         "to": {"zone": "F2"}},
    ]))
    check(win.ai_edit("Sketch", [
        {"op": "connect", "from_pin": "R10:1", "to_pin": "X90:1"},
        {"op": "connect", "from_pin": "R10:2", "to_pin": "X90:2"},
        {"op": "connect", "from_pin": "R11:1", "to_pin": "X90:3"},
        {"op": "connect", "from_pin": "Q10:B", "to_pin": "X90:4"},
    ]))
    check(win.ai_edit("Test points", [
        {"op": "place_item", "component": "MX-064-TP", "sheet": SHEET, "designation": "TP10", "count": 4,
         "to": {"zone": "B5"}},
        {"op": "put_contact", "contact": "TP10.1", "pin": "R10:1"},
    ]))
    project.save_project()
    print(f"{out.name}: sheet '{SHEET}' — R10, R11 (turned), Q10 wired straight to X90; TP10.1 on R10:1 "
          f"(its wire moved onto it), TP10.2–TP10.4 loose")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
