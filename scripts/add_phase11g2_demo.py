# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11g2Demo.dhelms for the hand test of
design log §169 part 2: the rearrange demo (scripts/add_phase11g1_demo.py)
plus
  - CL-AUX-4F, a female 4-way connector listed under Mates with for CL-AUX-4
    (A20's built-in C2), placed as X21 beside it, not mated;
  - test contact parts MX-064-TP (Molex 0.64 test pin, female), BANANA-4M
    (banana plug, male) and CROC-RD (red alligator clip, unspecified); a set
    TP1 of four MX-064-TP and a set TP2 of two BANANA-4M, on no pin yet;
  - a harness "TH1 Tach test harness" with its harness sheet, empty;
  - an empty logical sheet "Spare".
Refuses to overwrite.

    python scripts/add_phase11g2_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import add_phase11g1_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11g2Demo.dhelms"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    add_phase11g1_demo.main(source, out)            # refuses when `out` exists

    from PySide6.QtWidgets import QApplication

    from app.database.connection import db
    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Test Contacts Demo"
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    win.ai_edit("Test parts", [
        {"op": "create_component", "type": "connector", "name": "CL-AUX-4F", "attributes": {"gender": "female"},
         "pins": [{"number": str(i)} for i in range(1, 5)]},
        {"op": "add_mate", "connector_a": "CL-AUX-4F", "connector_b": "CL-AUX-4"},
        {"op": "create_component", "type": "test contact", "name": "MX-064-TP", "part_number": "MX-064-TP",
         "manufacturer": "Molex", "description": "Test pin, female, 0.64 mm", "attributes": {"gender": "female"}},
        {"op": "create_component", "type": "test contact", "name": "BANANA-4M", "part_number": "BANANA-4M",
         "description": "Banana plug, 4 mm, male", "attributes": {"gender": "male"}},
        {"op": "create_component", "type": "test contact", "name": "CROC-RD", "part_number": "CROC-RD",
         "description": "Alligator clip, red"},
        {"op": "create_harness", "name": "TH1 Tach test harness"},
    ], library_add=True, library_change=True)
    win.ai_edit("Bench additions", [
        {"op": "place_item", "component": "CL-AUX-4F", "sheet": "Bench test", "designation": "X21",
         "to": {"zone": "D6"}},
        {"op": "place_item", "component": "MX-064-TP", "sheet": "Bench test", "designation": "TP1", "count": 4,
         "to": {"zone": "E2"}},
        {"op": "place_item", "component": "BANANA-4M", "sheet": "Bench test", "designation": "TP2", "count": 2,
         "to": {"zone": "E1"}},
        {"op": "create_sheet", "name": "Spare"},
    ])
    har = db.fetchone("SELECT id FROM harnesses WHERE name = 'TH1 Tach test harness'")
    assert har is not None
    project.create_sheet("TH1 Tach test harness", "harness", "A3", 420, 297, harness_id=har["id"])
    project.save_project()
    rows = db.fetchall("SELECT ci.designation FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
                       "JOIN sheets s ON s.id = p.sheet_id WHERE s.name = 'Bench test' ORDER BY ci.designation")
    print(f"{out.name}: 'Bench test' with {', '.join(r['designation'] for r in rows)}; harness TH1 with its "
          "empty sheet; empty sheet 'Spare'")
    project.close_project(save=False)
    win.close()
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
