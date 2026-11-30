# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11mDemo.dhelms for the hand test of design
log §175 (11m, component values): the 11k demo (scripts/add_phase11k_demo.py)
plus a logical sheet "Values 11m" with
  - R1 RESISTOR-1K (Value 1 kΩ, Rating 1/4 W) and R2 RESISTOR-2K2 (2.2 kΩ,
    1/4 W), both drawn with the starter Resistor symbol;
  - R3 and R4 from the generic RESISTOR (no value of its own), given their
    own values 4.7 kΩ and 10 kΩ on the item;
  - R5, another RESISTOR-1K, with Show value off;
  - Q1 TRANSISTOR-NPN (Value 2N3904), a generated box;
all in a new vehicle section "Bench 11m", so its BOM has the Value column.
Refuses to overwrite.

    python scripts/add_phase11m_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import add_phase11k_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11mDemo.dhelms"
SHEET = "Values 11m"
SECTION = "Bench 11m"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    add_phase11k_demo.main(source, out)             # refuses when `out` exists

    from PySide6.QtWidgets import QApplication

    from app.database import drawn_symbols as ds
    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Phase 11m Values Demo"
    ds.add_starter_set()                             # (already there from the 11e-2 demo: adds nothing)
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    two = [{"number": "1"}, {"number": "2"}]

    def resistor(name: str, description: str, value: str = "") -> dict:
        attrs = {"designation_prefix": "R", "no_terminals": True}
        if value:
            attrs |= {"value": value, "rating": "1/4 W"}
        return {"op": "create_component", "type": "device", "name": name, "description": description,
                "attributes": attrs, "pins": two}
    _check(win.ai_edit("Resistors and a transistor", [
        resistor("RESISTOR-1K", "Resistor 1 kOhm, 1/4 W", "1 kΩ"),
        resistor("RESISTOR-2K2", "Resistor 2.2 kOhm, 1/4 W", "2.2 kΩ"),
        resistor("RESISTOR", "Resistor, value on the item"),
        {"op": "create_component", "type": "device", "name": "TRANSISTOR-NPN", "description": "NPN transistor",
         "attributes": {"designation_prefix": "Q", "value": "2N3904", "no_terminals": True},
         "pins": [{"number": "B", "name": "Base"}, {"number": "C", "name": "Collector"},
                  {"number": "E", "name": "Emitter"}]},
        {"op": "use_symbol", "device": "RESISTOR-1K", "symbol": "Resistor"},
        {"op": "use_symbol", "device": "RESISTOR-2K2", "symbol": "Resistor"},
        {"op": "use_symbol", "device": "RESISTOR", "symbol": "Resistor"},
        {"op": "create_sheet", "name": SHEET},
    ], library_add=True, library_change=True))
    _check(win.ai_edit("Values sheet", [
        {"op": "place_item", "component": "RESISTOR-1K", "sheet": SHEET, "designation": "R1", "to": {"zone": "B2"}},
        {"op": "place_item", "component": "RESISTOR-2K2", "sheet": SHEET, "designation": "R2", "to": {"zone": "B4"}},
        {"op": "place_item", "component": "RESISTOR", "sheet": SHEET, "designation": "R3", "to": {"zone": "D2"}},
        {"op": "place_item", "component": "RESISTOR", "sheet": SHEET, "designation": "R4", "to": {"zone": "D4"}},
        {"op": "place_item", "component": "RESISTOR-1K", "sheet": SHEET, "designation": "R5", "to": {"zone": "D6"}},
        {"op": "place_item", "component": "TRANSISTOR-NPN", "sheet": SHEET, "designation": "Q1",
         "to": {"zone": "B6"}},
        {"op": "set_item", "item": "R3", "value": "4.7 kΩ"},
        {"op": "set_item", "item": "R4", "value": "10 kΩ"},
        {"op": "set_item", "item": "R5", "show_value": False},
    ]))
    from app.database.instance_queries import create_vehicle_section
    from app.models.instance import VehicleSection
    create_vehicle_section(VehicleSection(name=SECTION))
    _check(win.ai_edit("Section", [{"op": "assign_items", "items": ["R1", "R2", "R3", "R4", "R5", "Q1"],
                                    "vehicle_section": SECTION}]))
    project.save_project()
    print(f"{out.name}: sheet '{SHEET}' — R1 1 kΩ, R2 2.2 kΩ (their parts' values), R3 4.7 kΩ and R4 10 kΩ "
          f"(their own, on the generic RESISTOR), R5 1 kΩ hidden, Q1 2N3904 (a box); section '{SECTION}'")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


def _check(result: dict) -> None:
    if result.get("refused") or not result.get("changes"):
        raise SystemExit(f"Demo step refused: {result}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
