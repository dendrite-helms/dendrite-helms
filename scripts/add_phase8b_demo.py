# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — make the Phase 8b demo from the Phase 8a demo.

Usage:
    venv/bin/python scripts/add_phase8b_demo.py [source.dhelms] [output.dhelms] [--overwrite]

Defaults: source "Phase 8/testProject/Phase8aDemo.dhelms" (the tester's 8a
demo, with their own sheets and items), output
"Phase 8/testProject/Phase8bDemo.dhelms". The source is only copied, never
changed. An existing output is NOT replaced unless --overwrite is given.

Everything in the source stays as it is. Added (Phase 8b, design log §131–132):
  Library — the HVC-280 HV connector series: HVC-280-SERIES holds the shared
  Parts Assembly Table (housing, HV terminal and seal per used cavity, shield
  ring, HVIL bridge, CPA, cap) and HV attributes; HVC-280-2P-F is based on it
  (its own housing replaces the base's, the cap is hidden); HVC-280-2P-M is
  based on it (its own pin terminal replaces the base's, a backshell added);
  HVC-630-2P copied 2P-F's rows once; HVC-1P-NEW has no table yet. An HV wire
  type WIRE-35mm²-OR-HV.
  Sheet "HV 8b" and harness "HV Harness 8b" (with its harness sheet) — X30 /
  X31, the F / M pair (pins HV+, HV-, HVIL), a 2-core HV cable on pins 1–2,
  an LV wire on the HVIL pins (allowed). On purpose: X32, an LV connector,
  has an HV wire (HV_ON_LV), and X34 (HVC-1P-NEW) has no table
  (HV_NO_ASSEMBLY). The harness BOM lists the HV assembly parts; the
  Manufacturing export has the HV Assembly sheet.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_SOURCE = ROOT / "Phase 8" / "testProject" / "Phase8aDemo.dhelms"
DEFAULT_OUT = ROOT / "Phase 8" / "testProject" / "Phase8bDemo.dhelms"


def main(source: Path, out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    from app.canvas.items.wire_item import WireItem
    from app.database import cable_queries as cabq
    from app.database import component_queries as cq
    from app.database import harness_queries as hq
    from app.database import hv_assembly as hva
    from app.database import instance_queries as iq
    from app.database import wire_type_queries as wtq
    from app.models.component import Component, ComponentPin
    from app.models.instance import HarnessData, InstanceData, PlacementData
    from app.models.net import Point
    from app.models.project import project
    from app.utils.wire_geometry import simplify
    from app.windows.main_window import MainWindow

    for stale in (out, Path(f"{out}-wal"), Path(f"{out}-shm"), out.with_suffix(".json")):
        stale.unlink(missing_ok=True)
    shutil.copy2(source, out)
    project.open_project(out)
    project.name = "Phase 8b Demo"
    names = {c.name for c in cq.get_all_components()}
    from app.database.connection import db
    taken = {r["designation"] for r in db.fetchall("SELECT designation FROM component_instances")}
    for d in ("X30", "X31", "X32", "X34"):
        if d in taken:
            raise SystemExit(f"The project already has {d}: nothing added.")

    # ── Library: the HVC-280 series ──────────────────────────────────────────
    Row = hva.AssemblyRow
    hv_attrs = {"pitch_mm": 0.0, "ip_rating": "IP6K9K", "mating_system": "HVC-280", "voltage_class": "B",
                "shield_continuity": True, "assembly_torque_nm": 2.5,
                "assembly_tools": "HT-280 crimp tool, 2.5 Nm torque driver", "test_voltage_v": 2500.0,
                "insulation_resistance_mohm": 500.0}

    def hv_connector(name, gender, pn, desc, base=None, pins=3) -> int:
        if name in names:
            raise SystemExit(f"The library already has {name}: nothing added.")
        cid = cq.create_component(Component(
            name=name, component_type="connector", sub_type="hv_connector", manufacturer="Demo HV",
            part_number=pn, description=desc, attributes={**hv_attrs, "gender": gender, "num_cavities": pins},
            pins=[ComponentPin(pin_number=str(i), pin_name={1: "HV+", 2: "HV-", 3: "HVIL"}[i], gender=gender,
                               pin_type="hvil" if i == 3 else "power") for i in range(1, pins + 1)]))
        if base is not None:
            hva.set_base(cid, base)
        return cid

    series = hv_connector("HVC-280-SERIES", "female", "HVC-280", "HVC 280 series — the parts its connectors share")
    rows = {}
    for role, pn, desc, per, step, note in (
            ("housing", "H-280-2P", "Housing 2-pole", "connector", 1, ""),
            ("hv_terminal", "T-280-4", "HV socket terminal 4 mm²", "cavity", 2, "crimp tool HT-280"),
            ("primary_seal", "S-280-4", "Wire seal 4 mm²", "cavity", 3, ""),
            ("shield_ring", "SR-280", "Shield ring", "connector", 4, "crimp, then 2.5 Nm"),
            ("hvil", "HVIL-280-B", "HVIL bridge", "connector", 5, ""),
            ("cpa", "CPA-280", "Connector position assurance", "connector", 6, ""),
            ("cover", "CAP-280", "Protective cap", "connector", 7, "remove before mating")):
        rows[role] = hva.add_row(series, Row(role=role, part_number=pn, description=desc, per=per,
                                             step=step, note=note))
    hvc_f = hv_connector("HVC-280-2P-F", "female", "HVC-280-2P-F", "HV plug 2-pole + HVIL", base=series)
    hva.replace_row(hvc_f, rows["housing"], Row(role="housing", part_number="H-280-2P-F",
                                                description="Plug housing 2-pole", step=1))
    hva.hide_row(hvc_f, rows["cover"])
    hvc_m = hv_connector("HVC-280-2P-M", "male", "HVC-280-2P-M", "HV receptacle 2-pole + HVIL", base=series)
    hva.replace_row(hvc_m, rows["hv_terminal"], Row(role="hv_terminal", part_number="T-280-4-M",
                                                    description="HV pin terminal 4 mm²", per="cavity", step=2,
                                                    note="crimp tool HT-280"))
    hva.add_row(hvc_m, Row(role="backshell", part_number="BS-280-90", description="90° backshell",
                           step=8, note="2.5 Nm"))
    hvc_630 = hv_connector("HVC-630-2P", "female", "HVC-630-2P", "HV plug 630 series (rows copied once)")
    hva.copy_rows_from(hvc_630, hvc_f)
    new = hv_connector("HVC-1P-NEW", "female", "HVC-1P-NEW", "HV connector — table still to fill in", pins=1)
    hv_wire = cq.create_component(Component(
        name="WIRE-35mm²-OR-HV", component_type="wire", description="HV single core 35 mm², orange",
        attributes={"cross_section_mm2": 35.0, "insulation_material": "XLPE", "voltage_rating_v": 1000,
                    "temperature_rating_c": 150, "outer_diameter_mm": 10.5, "color": "OG"}))
    comp = {c.name: c.id for c in cq.get_all_components()}

    # ── Sheet "HV 8b", harness "HV Harness 8b" ───────────────────────────────
    harness = iq.create_harness(HarnessData(name="HV Harness 8b"))
    sheet = project.create_sheet("HV 8b", "logical", "A3", 420.0, 297.0)

    def place(component_id: int, desig: str, x: float, y: float, mirror: bool = False) -> int:
        inst = iq.create_instance(InstanceData(component_id=component_id, designation=desig, harness_id=harness))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=x, y_mm=y,
                                          mirror_x=mirror, is_main=True))
        return inst

    x30 = place(hvc_f, "X30", 80, 120)
    x31 = place(hvc_m, "X31", 330, 120, mirror=True)
    x32 = place(comp["DT04-2P"], "X32", 80, 240)          # on purpose: an HV wire on an LV connector
    place(new, "X34", 330, 240)                             # on purpose: no table yet

    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(sheet)

    def scene():
        assert win._scene is not None
        return win._scene

    def draw(points: list[Point]) -> int:
        before = {it.segment_id for it in scene().items() if isinstance(it, WireItem)}
        scene().wire_drawn.emit(points)
        (made,) = {it.segment_id for it in scene().items() if isinstance(it, WireItem)} - before
        return made

    def wire_type(seg_id: int, type_id: int) -> None:
        conn = wtq.ensure_segment_connection(seg_id)
        wtq.apply_wire_properties(conn.id, type_id, None, None, None, note="demo project")

    pins = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in scene().pin_hits()}
    hv = []
    for k in (1, 2):                    # the HV cable's conductors, side by side
        a, b = pins[(x30, str(k))], pins[(x31, str(k))]
        hv.append(draw(simplify([a, Point(a.x - 6 - 4 * k, a.y), Point(a.x - 6 - 4 * k, a.y + 40 + 6 * k),
                                 Point(b.x + 6 + 4 * k, a.y + 40 + 6 * k), Point(b.x + 6 + 4 * k, b.y), b])))
    cable = cabq.create_cable(comp["CABLE-HV-2C-4mm²-S"])
    cabq.assign(cable, [(wtq.ensure_segment_connection(seg).id, i + 1) for i, seg in enumerate(hv)])
    cabq.create_marker(cable, sheet, 200.0, pins[(x30, "1")].y + 52)
    a, b = pins[(x30, "3")], pins[(x31, "3")]       # HVIL: an LV wire between the HVIL pins (allowed)
    wire_type(draw(simplify([a, Point(a.x - 18, a.y), Point(a.x - 18, a.y + 58), Point(b.x + 18, a.y + 58),
                             Point(b.x + 18, b.y), b])), comp["WIRE-0.5mm²-BK"])
    p32 = pins[(x32, "1")]                            # on purpose: HV_ON_LV
    wire_type(draw([p32, Point(p32.x - 30, p32.y)]), hv_wire)
    win._sync_wires()

    hsheet = project.create_sheet("HV Harness 8b", "harness", "A3", 420.0, 297.0, harness_id=harness)
    n30 = hq.add_connector_node(hsheet, x30, 60, 150)
    n31 = hq.add_connector_node(hsheet, x31, 360, 150)
    hq.set_segment_length(hq.add_segment(n30.id, n31.id).id, 1200)
    project.save_project()
    print(f"Phase 8b demo written to: {out}\n  (from {source}, which is unchanged)")
    project.close_project()
    win.close()
    del app


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--overwrite"]
    source = Path(args[0]).resolve() if args else DEFAULT_SOURCE
    target = Path(args[1]).resolve() if len(args) > 1 else DEFAULT_OUT
    if target.exists() and "--overwrite" not in sys.argv:
        sys.exit(f"{target} already exists and may hold hand-testing changes.\n"
                 "Pass --overwrite to replace it, or give another output file.")
    if target == source:
        sys.exit("The output must not be the source.")
    main(source, target)
