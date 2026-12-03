# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Builds the guide's example project (design log §186): resources/examples/Trailer Lighting.dhelms —
the finished result of the Getting Started tutorial (docs/guide/getting-started.md).

    venv/bin/python scripts/make_example_project.py          (rewrites the example)

A small trailer lighting harness, made only from the starter library
(seeds/components.json, imported as the tutorial does):
  - X1 the trailer plug (DTM04-8PA); X2 / X3 the left and right rear lamp plugs (DT04-4P);
    X4 the number plate lamp plug (DT04-2P); SP1 a splice joining the grounds;
  - wires: indicators, tail lights, brake lights, number plate (WIRE-1.0mm²-RD) and the
    grounds through SP1 (WIRE-1.5mm²-BK); nets named (IND_L, TAIL_R, GND …);
  - harness "Trailer" and its harness sheet: X1 —S1 2500— BP1, then S2 900 to X2,
    S3 900 to X3, S4 300 to X4; SP1 on S1, 400 mm before BP1; wiring tables on X1 and SP1.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "examples" / "Trailer Lighting.dhelms"
SHEET = "Trailer lighting"
HARNESS = "Trailer"
SIGNAL, GROUND = "WIRE-1.0mm²-RD", "WIRE-1.5mm²-BK"
# (from, to, net): the trailer plug's pins to the lamps
WIRES = [("X1:1", "X2:1", "IND_L"), ("X1:2", "X3:1", "IND_R"), ("X1:3", "X2:2", "TAIL_L"),
         ("X1:4", "X3:2", "TAIL_R"), ("X1:5", "X2:3", "BRAKE_L"), ("X1:6", "X3:3", "BRAKE_R"),
         ("X1:7", "X4:1", "PLATE")]
GROUNDS = ["X1:8", "X2:4", "X3:4", "X4:2"]


def _check(result: dict) -> dict:
    if result.get("refused") or not result.get("changes"):
        raise SystemExit(f"Example step refused: {result}")
    return result


def main(out: Path = OUT) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from app.models.project import project
    _app = QApplication.instance() or QApplication([])
    out.parent.mkdir(parents=True, exist_ok=True)
    for old in (out, out.with_suffix(".json")):
        old.unlink(missing_ok=True)
    project.new_project(out, "Trailer Lighting")

    from app.utils.seed_importer import DEFAULT_SEED_PATH, import_seed_file
    import_seed_file(DEFAULT_SEED_PATH)                                  # the tutorial's step 2
    sheet = project.create_sheet(SHEET, "logical", "A3", 420, 297)
    from app.windows.main_window import MainWindow
    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)

    _check(win.ai_edit("Harness", [{"op": "create_harness", "name": HARNESS}]))
    _check(win.ai_edit("Items", [
        {"op": "place_item", "component": "DTM04-8PA", "sheet": SHEET, "designation": "X1", "harness": HARNESS,
         "to": {"zone": "C2"}, "mirror": True},                        # its wire side towards the lamps
        {"op": "place_item", "component": "DT04-4P", "sheet": SHEET, "designation": "X2", "harness": HARNESS,
         "to": {"zone": "B6"}},
        {"op": "place_item", "component": "DT04-4P", "sheet": SHEET, "designation": "X3", "harness": HARNESS,
         "to": {"zone": "D6"}},
        {"op": "place_item", "component": "DT04-2P", "sheet": SHEET, "designation": "X4", "harness": HARNESS,
         "to": {"zone": "E6"}},
        {"op": "place_item", "component": "SPLICE-0.5to2.5mm²-IS", "sheet": SHEET, "designation": "SP1",
         "harness": HARNESS, "to": {"zone": "D4"}},
    ]))
    _check(win.ai_edit("Wires", [{"op": "connect", "from_pin": a, "to_pin": b} for a, b, _n in WIRES]
                       + [{"op": "connect", "from_pin": g, "to_pin": "SP1"} for g in GROUNDS]))
    _check(win.ai_edit("Wire IDs", [{"op": "renumber_wires", "sheet": SHEET, "order": "connector"}]))

    from app.ai_access import tools
    rows = tools.wire_list(HARNESS)["wires"]
    changes: list[dict] = []
    renamed: set[str] = set()
    for row in rows:
        ends = {str(row.get("from_end", "")), str(row.get("to_end", ""))}
        signal = next(((a, b, n) for a, b, n in WIRES if {a, b} == ends), None)
        changes.append({"op": "set_wire", "wire": row["wire_id"], "wire_type": SIGNAL if signal else GROUND})
        name = signal[2] if signal else "GND"
        if row.get("net") and name not in renamed:
            changes.append({"op": "rename_net", "net": row["net"], "new_name": name})
            renamed.add(name)
    _check(win.ai_edit("Wire types and nets", changes))
    _check(win.ai_edit("Labels", [{"op": "label_wires", "sheet": SHEET}]))

    # The harness sheet (drawn by hand in the tutorial; Claude Code does not draw harness sheets).
    from app.database import harness_queries as hq
    from app.database import wiring_table_queries as wtab
    from app.database.connection import db
    def one(sql: str, arg: str) -> int:
        row = db.fetchone(sql, (arg,))
        assert row is not None, arg
        return row["id"]
    hid = one("SELECT id FROM harnesses WHERE name = ?", HARNESS)
    hs = project.create_sheet("Trailer harness", "harness", "A3", 420, 297, harness_id=hid)

    def iid(desig: str) -> int:
        return one("SELECT id FROM component_instances WHERE designation = ?", desig)
    x1 = hq.add_connector_node(hs, iid("X1"), 50, 150)
    x2 = hq.add_connector_node(hs, iid("X2"), 340, 80)
    x3 = hq.add_connector_node(hs, iid("X3"), 340, 220)
    x4 = hq.add_connector_node(hs, iid("X4"), 340, 150)
    bp = hq.add_breakout(hs, 250, 150)
    s1 = hq.add_segment(x1.id, bp.id)
    for seg, length in ((s1, 2500), (hq.add_segment(bp.id, x2.id), 900), (hq.add_segment(bp.id, x3.id), 900),
                        (hq.add_segment(bp.id, x4.id), 300)):
        hq.set_segment_length(seg.id, length)
    sp = hq.add_splice(hs, iid("SP1"), s1.id, distance_mm=2100)
    wtab.place_table(x1.id, 30, 175)
    wtab.place_table(sp.id, 150, 40)
    # New sheets take "Drawn by" from this computer's user (Preferences): a shipped example carries no name.
    db.execute("UPDATE sheets SET drawn_by = NULL")
    db.commit()
    project.save_project()
    print(f"Wrote {out.relative_to(ROOT)}: {len(rows)} wires, harness sheet with 4 segments, SP1 on S1")
    project.close_project(save=False)
    for bak in out.parent.glob(f"{out.name}.v*.bak"):
        bak.unlink()


if __name__ == "__main__":
    main()
