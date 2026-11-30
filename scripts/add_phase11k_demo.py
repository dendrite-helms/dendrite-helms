# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11kDemo.dhelms for the hand test of design
log §173 (11k, Claude Code deletes, moves and lines up labels; pins without
a gender): the 11j demo (scripts/add_phase11j_demo.py) plus a logical sheet
"Labels 11k" with
  - X80, a 6-way header HDR-6-NG made with its gender not given (as the E30
    ESP32 headers), wired pin for pin to X81, a female plug PLUG-6F — six
    wires, no labels on them yet;
  - two labels put there by hand: one on X80:1's wire right against X81's
    pins, and one on no wire (as left behind when a wire is deleted);
  - X82, a 4-way HDR-4-NG (gender not given), and X83, a male HDR-4-M, listed
    under each other's Mates with, placed apart and not mated.
Refuses to overwrite.

    python scripts/add_phase11k_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import add_phase11j_demo  # noqa: E402
from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11kDemo.dhelms"
SHEET = "Labels 11k"


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    add_phase11j_demo.main(source, out)             # refuses when `out` exists

    from PySide6.QtWidgets import QApplication

    from app.database import net_queries as nq
    from app.database.connection import db
    from app.models.net import NetLabelData
    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    project.name = "Phase 11k Labels Demo"
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    pins6 = [{"number": str(i)} for i in range(1, 7)]
    pins4 = [{"number": str(i)} for i in range(1, 5)]
    win.ai_edit("Headers", [
        {"op": "create_component", "type": "connector", "name": "HDR-6-NG", "description": "Pin header 6-way",
         "pins": pins6, "not_given": ["gender"]},
        {"op": "create_component", "type": "connector", "name": "PLUG-6F", "description": "Plug 6-way, female",
         "attributes": {"gender": "female"}, "pins": pins6},
        {"op": "create_component", "type": "connector", "name": "HDR-4-NG", "description": "Pin header 4-way",
         "pins": pins4, "not_given": ["gender"]},
        {"op": "create_component", "type": "connector", "name": "HDR-4-M", "description": "Header plug 4-way, male",
         "attributes": {"gender": "male"}, "pins": pins4},
        {"op": "add_mate", "connector_a": "HDR-4-NG", "connector_b": "HDR-4-M"},
        {"op": "create_sheet", "name": SHEET},
    ], library_add=True, library_change=True)
    win.ai_edit("Labels sheet", [
        {"op": "place_item", "component": "HDR-6-NG", "sheet": SHEET, "designation": "X80", "to": {"zone": "C2"}},
        {"op": "place_item", "component": "PLUG-6F", "sheet": SHEET, "designation": "X81",
         "to": {"right_of": "X80", "gap_mm": 110, "align": "top"}},
        {"op": "place_item", "component": "HDR-4-NG", "sheet": SHEET, "designation": "X82", "to": {"zone": "E2"}},
        {"op": "place_item", "component": "HDR-4-M", "sheet": SHEET, "designation": "X83", "to": {"zone": "E4"}},
    ])
    sheet_id = win._current_sheet_id
    assert sheet_id is not None and win._scene is not None

    def scene():
        return _scene_of(win)
    from app.canvas.items.placement_item import PlacementItem
    from app.database.instance_queries import update_placement_transform
    from app.models.net import Point
    from app.database.undo import undo
    items = {it.placement_data.designation: it for it in scene().items() if isinstance(it, PlacementItem)}
    x80 = items["X80"]                       # turned to face X81: its wires leave towards it
    x80.flip_y_axis()
    update_placement_transform(x80.placement_id, x80.placement_data.rotation, True, False)
    db.commit()
    win._open_sheet(sheet_id)
    items = {it.placement_data.designation: it for it in scene().items() if isinstance(it, PlacementItem)}

    def pin(desig: str, number: str):
        return next(h for h in scene().pin_hits()
                    if h.instance_id == items[desig].instance_id and h.pin_number == number)
    dy = pin("X80", "1").y - pin("X81", "1").y   # X81's pins level with X80's
    if abs(dy) > 1e-6:
        win.ai_edit("Level", [{"op": "move_items", "items": ["X81"], "to": {"dx_mm": 0, "dy_mm": dy}}])
        items = {it.placement_data.designation: it for it in scene().items() if isinstance(it, PlacementItem)}
    for i in range(1, 7):                    # drawn straight across, as by hand
        a, b = pin("X80", str(i)), pin("X81", str(i))
        scene().wire_drawn.emit([Point(a.x, a.y), Point(b.x, b.y)])
        undo.mark()
    from app.canvas.items.wire_item import WireItem
    first = next(w for w in scene().items() if isinstance(w, WireItem)
                 and scene().wire_name(w) == _wire_of(db, "X80", "1"))
    end = first.segment.points[-1]
    nq.create_net_label(NetLabelData(sheet_id=sheet_id, net_name="", x=end.x - 2.0, y=end.y, rotation=0.0))
    frame = scene().frame
    nq.create_net_label(NetLabelData(sheet_id=sheet_id, net_name="", x=round(frame.width * 0.40),
                                     y=round(frame.height * 0.30), rotation=0.0))
    db.commit()
    project.save_project()
    print(f"{out.name}: sheet '{SHEET}' — X80 (HDR-6-NG, no gender) wired to X81 (PLUG-6F), a label by hand on "
          f"{_wire_of(db, 'X80', '1')} against X81, one on no wire; X82 (HDR-4-NG) and X83 (HDR-4-M) not mated")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


def _scene_of(win):
    """The open sheet's scene (there is one: the demo just drew on it)."""
    assert win._scene is not None
    return win._scene


def _wire_of(db, desig: str, pin: str) -> str:
    from app.ai_access import tools
    p = next(p for p in tools.get_item(desig)["pins"] if p["pin"] == pin)
    return p["wires"][0]


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
