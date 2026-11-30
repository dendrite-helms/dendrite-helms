# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Build Phase 11/testProject/Phase11g1Demo.dhelms for the hand test of Claude
Code rearranging a sheet (design log §169, part 1): the 10a demo's project
with a crowded sheet "Bench test" like the E30 cluster bench test — a cluster
CLUSTER-DEMO (A20, with a built-in connector C2), a supply G20, resistors R20
and R21, a transistor Q20 and a test connector X20, all bunched together in
columns 1–3 and wired, drawn the way Claude Code places them. Refuses to
overwrite.

    python scripts/add_phase11g1_demo.py [source] [out]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from add_phase10a_demo import DEFAULT_SOURCE, ROOT  # noqa: E402
from add_phase10a_demo import main as copy_project  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 11" / "testProject" / "Phase11g1Demo.dhelms"


def _device(name: str, prefix: str, pins: list[tuple[str, str]]) -> dict:
    return {"op": "create_component", "type": "device", "name": name,
            "attributes": {"designation_prefix": prefix},
            "pins": [{"number": n, "name": label} for n, label in pins]}


def main(source: Path, out: Path) -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    copy_project(source, out, "Rearrange Demo")

    from PySide6.QtWidgets import QApplication

    from app.database import component_queries as cq
    from app.database.connection import db
    from app.models import device_parts as dp
    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    project.open_project(out)
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    win.ai_edit("Bench parts", [
        _device("CLUSTER-DEMO", "A", [("1", "Ground"), ("2", "+12 V KL15"), ("3", "Tach in"), ("4", "+12 V KL30"),
                                      ("5", "Speed in"), ("6", "Fuel level")]),
        _device("RES-1K", "R", [("1", "1"), ("2", "2")]),
        _device("NPN-BC547", "Q", [("B", "Base"), ("C", "Collector"), ("E", "Emitter")]),
        _device("BENCH-SUPPLY", "G", [("+", "+12 V"), ("-", "0 V")]),
        {"op": "create_component", "type": "connector", "name": "CL-AUX-4", "attributes": {"gender": "male"},
         "pins": [{"number": str(i)} for i in range(1, 5)]},
    ])
    cluster = db.fetchone("SELECT id FROM components WHERE name = 'CLUSTER-DEMO'")
    aux = db.fetchone("SELECT id FROM components WHERE name = 'CL-AUX-4'")
    assert cluster is not None and aux is not None
    comp = cq.get_component(cluster["id"])
    assert comp is not None
    comp.attributes.update(dp.device_parts_attrs(dp.DeviceParts(builtin=[dp.BuiltinConnector("C2", aux["id"])])))
    cq.update_component(comp)
    plug = db.fetchone("SELECT name FROM components WHERE component_type = 'connector' AND name LIKE 'DT06-4S%'") \
        or db.fetchone("SELECT name FROM components WHERE component_type = 'connector' ORDER BY id")
    assert plug is not None
    win.ai_edit("Bench test", [
        {"op": "create_sheet", "name": "Bench test", "page_size": "A3"},
        {"op": "place_item", "component": "CLUSTER-DEMO", "sheet": "Bench test", "designation": "A20"},
        {"op": "place_item", "component": "BENCH-SUPPLY", "sheet": "Bench test", "designation": "G20",
         "near": ["A20"]},
        {"op": "place_item", "component": "RES-1K", "sheet": "Bench test", "designation": "R20", "near": ["A20"]},
        {"op": "place_item", "component": "NPN-BC547", "sheet": "Bench test", "designation": "Q20",
         "near": ["R20"]},
        {"op": "place_item", "component": "RES-1K", "sheet": "Bench test", "designation": "R21", "near": ["Q20"]},
        {"op": "place_item", "component": plug["name"], "sheet": "Bench test", "designation": "X20",
         "near": ["G20"]},
    ])
    from app.ai_access.tools import ToolRefusal
    made, blocked = [], []
    for a, b in (("G20:+", "A20:4"), ("G20:-", "A20:1"), ("R20:1", "Q20:B"), ("Q20:C", "R21:1"),
                 ("R21:2", "A20:3"), ("X20:1", "R20:2"), ("Q20:E", "A20:1"), ("X20:2", "A20:2")):
        try:                                   # crowded on purpose: some find no clean path, as in the E30 bench test
            win.ai_edit(f"{a} to {b}", [{"op": "connect", "from_pin": a, "to_pin": b}])
            made.append(f"{a}–{b}")
        except ToolRefusal:
            blocked.append(f"{a}–{b}")
    print("wires:", ", ".join(made), "| no clean path (left to draw after rearranging):", ", ".join(blocked) or "none")
    project.save_project()
    rows = db.fetchall("SELECT ci.designation FROM placements p JOIN component_instances ci ON ci.id = p.instance_id "
                       "JOIN sheets s ON s.id = p.sheet_id WHERE s.name = 'Bench test' ORDER BY ci.designation")
    print(f"{out.name}: sheet 'Bench test' with {', '.join(r['designation'] for r in rows)}")
    project.close_project(save=False)
    win.close()
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0]) if args else DEFAULT_SOURCE, Path(args[1]) if len(args) > 1 else DEFAULT_OUT)
