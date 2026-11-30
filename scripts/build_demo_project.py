# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — build a demo project for hand-testing Phases 4–6.

Usage:
    venv/bin/python scripts/build_demo_project.py [output.dhelms] [--overwrite]

Default output: "Phase 8/testProject/Phase8bDemoScripted.dhelms" (built from
scratch; the tester's Phase8bDemo is made by add_phase8b_demo.py from their
Phase 8a demo). An existing file is
NOT replaced unless --overwrite is given: demo files are used for hand-testing
and may hold the tester's own changes.

Everything is created through the app's own code paths: the seed library
importer, the instance/placement queries, and a headless MainWindow whose
scene receives drawn wires exactly as the wire tool emits them, so pin
attachment, nets, labels and terminal assignment behave as in the UI.

Contents (see the printed summary):
  Sheet "Power & Signals" — ECU, relay, fuse and four connectors. X1 (Engine
  Harness) and X2 (Body Harness) are a mated pair drawn face to face: wires
  leave each from the back. Shows labels with net name and wire type, a
  clean wire, an overloaded wire, a pin with no Terminal Group, a manual
  terminal override, two wires on one pin, nets named in Wire Properties
  (two separate GND wires joined by name), a deliberately wrong wire between
  connectors of two harnesses (magenta), a wire with a loose end, a wire
  touching no pin, and a sheet port.
  Sheet "Lighting" — a sheet port and two unwired connectors to draw on.
  Harness sheet "Engine Harness" (A3, not to scale) — X1 and X7, the ECU A1
  as a device reference endpoint, a breakout point BP1, and segments S1/S2
  with lengths (A1 → X1 wires come out at 950 mm) and S3 left without a
  length (dashed amber).
  Harness sheet "Body Harness" (1:1 on the 2 m harness table, scale check
  on) — X2 and X3 through BP1: S1 is drawn to scale (green), S2 is drawn
  shorter than its typed length (red). Both X2 → X3 wires are 1500 mm.
  Splice demo (Phase 6b) — on the "Lighting" sheet, X10 feeds splice SP1,
  which branches to X11 and X12 (each wire got its own port on SP1; all one
  net). Harness sheet "Lighting Harness" (A3, not to scale): SP1 sits on S1
  (X10–BP1, 400 mm) 150 mm from X10, splitting it into S1a 150 + S1b 250 mm.
  Wire lengths: X10→SP1 150, X11→SP1 550, X12→SP1 450 mm. SP1 is a
  consumable (2.0 mm² ≤ 10 mm²).
  Jumpers and wiring tables (Phase 6c) — jumper X7:3 → X7:4 (Engine
  Harness) on the default length (amber, "verify"); jumper X3:5 → X3:6
  (Body Harness) with a typed 150 mm. Wiring tables: X1 and X7 on Engine
  Harness, X3 on Body Harness (enlarged to 400 %, it is a 1:1 sheet), X10
  on Lighting Harness.
  Accessories (Phase 7a) — Engine Harness: conduit NW13 from 50 mm after A1
  across BP1 to 30 mm before X1 (one piece, no splitter), conduit NW10 on S3,
  2 layers of PVC tape on the first 120 mm of S1, a P-clamp halfway along S1,
  a grommet on S2 and a label "X7 FEED" near X7 (S3 is given 200 mm).
  Lighting Harness: a conduit NW13 piece on each of S1 (across SP1), S2 and
  S3, joined at BP1 by a TPU Y-splitter SPL-Y-16-16-16.
  BOM data (Phase 7b) — the DT contact group has wire seals by outer
  diameter (1.35–2.0 / 2.01–3.0 mm) and a cavity plug for empty cavities,
  so the harness BOMs show seals and plugs (demo part numbers).
  Exports (Phase 7c) — the project is named after its file ("Phase 7c
  Demo"); a demo company name and logo are set (Project Settings), so the
  exported workbooks and PDFs show them. W006–W010 (the devices' wires on
  Power & Signals) are in no harness: the NOT_IN_HARNESS design rule lists
  them (W005, between two harnesses, stays with the HARNESS rule).
  Cables (Phase 8a) — W001 and W002 are the two conductors of C001, a
  CABLE-2C-0.5mm² in the Engine Harness (marker across both on Power &
  Signals; ordered as one cable in the BOM). Sheet "HV" and harness sheet
  "HV Harness": X30 → X31 through C002, a 2-core HV cable, drawn orange on
  both sheets.
  HV connectors (Phase 8b) — a series in the library: HVC-280-SERIES holds
  the shared Parts Assembly Table (housing, HV terminal and seal per used
  cavity, shield ring, HVIL bridge, CPA, cap) and HV attributes; HVC-280-2P-F
  is based on it (its own housing replaces the base's, the cap is hidden);
  HVC-280-2P-M is based on it (its own pin terminal replaces the base's, a
  backshell added); HVC-630-2P copied HVC-280-2P-F's rows once; HVC-1P-NEW
  has no table yet. X30 / X31 on sheet "HV" are the F / M pair (pins 1 HV+,
  2 HV-, 3 HVIL); C002's conductors on pins 1–2, and an LV wire X30:3 →
  X31:3 on the HVIL pins (allowed). On purpose: X32, an LV connector, has an
  HV wire WIRE-35mm²-OR-HV (HV_ON_LV error), and X34 (HVC-1P-NEW) has no
  table (HV_NO_ASSEMBLY warning). The HV Harness BOM lists the HV assembly
  parts (2 used cavities each: the HVIL pin is not counted); the
  Manufacturing export has the HV Assembly sheet.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

DEFAULT_OUT = ROOT / "Phase 8" / "testProject" / "Phase8bDemoScripted.dhelms"



def _demo_logo_png() -> bytes:
    """A small made-up logo (a blue badge and the name), drawn here: no file needed."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath
    image = QImage(560, 160, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#2F6FD0"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(4, 4, 152, 152), 28, 28)
    tri = QPainterPath()
    tri.moveTo(40, 120)
    tri.lineTo(80, 40)
    tri.lineTo(120, 120)
    tri.closeSubpath()
    p.setBrush(QColor("white"))
    p.drawPath(tri)
    font = QFont("Arial", 1)
    font.setPixelSize(70)
    font.setBold(True)
    p.setFont(font)
    p.setPen(QColor("#1F2937"))
    p.drawText(QRectF(180, 0, 380, 160), Qt.AlignmentFlag.AlignVCenter, "DENDRITE")
    p.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")  # type: ignore[call-overload]
    buffer.close()
    return bytes(data.data())


def demo_name(out: Path) -> str:
    """The project's name from its file: "Phase7bDemo.dhelms" → "Phase 7b Demo"."""
    import re
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Z])", " ", out.stem).strip() or "Demo"

def main(out: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    from app.database import component_queries as cq
    from app.database import instance_queries as iq
    from app.database import net_queries as nq
    from app.database import wire_type_queries as wtq
    from app.database.connection import db
    from app.models.component import Component, TerminalGroup, TerminalGroupEntry, TerminalGroupSeal
    from app.models.instance import InstanceData, PlacementData
    from app.models.net import NetLabelData, Point, SheetPortData
    from app.models.project import project
    from app.utils.seed_importer import import_seed_file
    from app.utils.wire_geometry import simplify
    from app.windows.main_window import MainWindow

    out.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("-wal", "-shm", ".v0.bak"):
        Path(f"{out}{suffix}").unlink(missing_ok=True)
    project.new_project(out, demo_name(out))
    import_seed_file()
    db.set_project_setting("wire_enforcement", "warn")
    # Exports (Phase 7c): a demo company and logo, shown on every export.
    from app.exports.logo import encode
    db.set_project_setting("company_name", "Dendrite Demo Engineering (demo)")
    db.set_project_setting("company_logo_png", encode(_demo_logo_png()))

    comp = {c.name: c.id for c in cq.get_all_components()}
    section = {s.name: s.id for s in iq.get_all_vehicle_sections()}
    harness = {h.name: h.id for h in iq.get_all_harnesses()}

    # ── Terminals and Terminal Groups ─────────────────────────────────────────
    # Demo crimp contacts for Deutsch DT. Part numbers left blank on purpose:
    # no verified ones; these exist only to exercise terminal assignment.
    def terminal(name: str, desc: str) -> int:
        return cq.create_component(Component(
            name=name, component_type="terminal", sub_type="contact",
            manufacturer="Deutsch", part_number="",
            description=f"{desc} (demo data, part number not verified)",
            attributes={}, pins=[], symbols=[],
        ))

    dt_small = terminal("TERM-DT-SZ16-0.5to1.0mm²", "DT size 16 contact, 0.5–1.0 mm²")
    dt_large = terminal("TERM-DT-SZ16-1.0to2.0mm²", "DT size 16 contact, 1.0–2.0 mm²")

    def group(name: str, entries: list[tuple[int, float, float]], seals=(), plug: str = "") -> int:
        return cq.create_terminal_group(TerminalGroup(
            name=name, description="demo", cavity_plug_part_num=plug,
            entries=[TerminalGroupEntry(terminal_component_id=t, min_cross_section_mm2=lo,
                                        max_cross_section_mm2=hi) for t, lo, hi in entries],
            seals=[TerminalGroupSeal(min_wire_diameter_mm=lo, max_wire_diameter_mm=hi,
                                     seal_part_number=pn) for lo, hi, pn in seals],
        ))

    # Sealed DT cavities (Phase 7b BOM): wire seals by wire outer diameter and a
    # cavity plug for empty cavities. Demo part numbers, not verified.
    g_dt = group("DT-SZ16-CONTACTS", [(dt_small, 0.35, 1.0), (dt_large, 1.01, 2.0)],
                 seals=[(1.35, 2.0, "SEAL-DT-GN (demo)"), (2.01, 3.0, "SEAL-DT-GY (demo)")],
                 plug="PLUG-DT-SZ16 (demo)")
    g_fe = group("FERRULES-STD", [
        (comp["TERM-FE-0.5mm²-WH"], 0.3, 0.75),
        (comp["TERM-FE-1.0mm²-RD"], 0.76, 1.25),
        (comp["TERM-FE-1.5mm²-BK"], 1.26, 2.0),
    ])
    for name in ("DT04-4P", "DT06-2S", "DT04-2P"):
        cq.set_pins_terminal_group([p.id for p in cq.get_pins(comp[name])], g_dt)
    for name in ("ECU-GENERIC", "FUSE-10A-STD", "RLY-SPDT-12V"):
        cq.set_pins_terminal_group([p.id for p in cq.get_pins(comp[name])], g_fe)
    # DTM04-8PA and the TE MCP connectors deliberately get no group.

    # ── Sheets, instances, placements ─────────────────────────────────────────
    s1 = project.create_sheet("Power & Signals", "logical", "A3", 420.0, 297.0)
    s2 = project.create_sheet("Lighting", "logical", "A3", 420.0, 297.0)

    def place(cname, desig, sheet, x, y, *, sec=None, har=None, mirror=False) -> int:
        inst = iq.create_instance(InstanceData(
            component_id=comp[cname], designation=desig,
            vehicle_section_id=section.get(sec) if sec else None,
            harness_id=harness.get(har) if har else None,
        ))
        iq.create_placement(PlacementData(instance_id=inst, sheet_id=sheet, x_mm=x, y_mm=y,
                                          mirror_x=mirror, is_main=True))
        return inst

    a1 = place("ECU-GENERIC", "A1", s1, 40, 60, sec="Engine Bay")
    k1 = place("RLY-SPDT-12V", "K1", s1, 40, 170, sec="Engine Bay")
    f1 = place("FUSE-10A-STD", "F1", s1, 150, 200, sec="Dashboard")
    # Mated pair, mating faces towards each other: wires leave from the backs.
    x1 = place("DT06-2S", "X1", s1, 150, 50, har="Engine Harness")
    x2 = place("DT04-2P", "X2", s1, 178, 50, har="Body Harness", mirror=True)
    x3 = place("DTM04-8PA", "X3", s1, 270, 40, har="Body Harness")
    x7 = place("DT04-4P", "X7", s1, 270, 150, har="Engine Harness")
    place("DT04-2P", "X4", s2, 80, 80, har="Dashboard Harness")
    place("DT06-2S", "X5", s2, 220, 80, har="Dashboard Harness", mirror=True)
    place("TE-MCP-2P", "X6", s2, 80, 170, har="Dashboard Harness")

    nq.create_sheet_port(SheetPortData(sheet_id=s1, port_name="TO_LIGHTS", net_name="LIGHT_FEED",
                                       direction="out", x=360, y=240))
    nq.create_sheet_port(SheetPortData(sheet_id=s2, port_name="TO_LIGHTS", net_name="LIGHT_FEED",
                                       direction="in", x=30, y=240))

    # ── Wires, drawn through the real scene ───────────────────────────────────
    win = MainWindow()
    win._on_project_opened()
    win._open_sheet(s1)

    def open_scene():
        """The open sheet's scene (always set once a sheet is open)."""
        assert win._scene is not None
        return win._scene
    scene = open_scene()
    hits = scene.pin_hits()
    pins = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in hits}
    from app.canvas.items.placement_item import PlacementItem
    from app.canvas.items.wire_item import WireItem
    centre_x = {   # symbol body centre, so "outward" is away from the symbol
        it.instance_id: it.mapToScene(it.boundingRect().center()).x()
        for it in scene.items() if isinstance(it, PlacementItem)
    }

    def outward(inst, n, length=8.0) -> tuple[Point, Point]:
        """A pin and the point `length` mm straight out from its symbol."""
        p = pins[(inst, n)]
        side = 1.0 if p.x >= centre_x[inst] else -1.0
        return p, Point(p.x + side * length, p.y)

    def wire(a_inst, a_pin, b_inst, b_pin, via_x=None, stub=8.0) -> list[Point]:
        """Orthogonal wire leaving and entering each pin away from its symbol."""
        a, a_out = outward(a_inst, a_pin, stub)
        b, b_out = outward(b_inst, b_pin, stub)
        mx = via_x if via_x is not None else round((a_out.x + b_out.x) / 2)
        return simplify([a, a_out, Point(mx, a_out.y), Point(mx, b_out.y), b_out, b])

    def loose(inst, n, length=20.0, drop=0.0) -> list[Point]:
        a, a_out = outward(inst, n, length)
        return [a, a_out] + ([Point(a_out.x, a_out.y + drop)] if drop else [])

    def draw(points: list[Point]) -> int:
        sc = open_scene()
        before = {it.segment_id for it in sc.items() if isinstance(it, WireItem)}
        sc.wire_drawn.emit(points)
        after = {it.segment_id for it in sc.items() if isinstance(it, WireItem)}
        (new,) = after - before
        return new

    def props(seg_id, wire_type, amps=None, from_t=None, to_t=None) -> None:
        conn = wtq.ensure_segment_connection(seg_id)
        wtq.apply_wire_properties(conn.id, comp.get(wire_type), amps, from_t, to_t,
                                  note="demo project")

    # 1. Clean wire, Engine Harness: A1:3 → X1:1, 1.0 mm², 5 A.
    w1 = draw(wire(a1, "3", x1, "1", via_x=100))
    props(w1, "WIRE-1.0mm²-RD", 5.0)
    # 2. Overloaded, Engine Harness: A1:4 → X1:2, 0.5 mm² carrying 15 A.
    w3 = draw(wire(a1, "4", x1, "2", via_x=110))
    props(w3, "WIRE-0.5mm²-BK", 15.0)
    # 3. Body Harness, no Terminal Group at the far end: X2:1 → X3:1.
    w4 = draw(wire(x2, "1", x3, "1"))
    props(w4, "WIRE-1.0mm²-RD", 2.0)
    # 4. Second wire on X2:1 (double crimp): X2:1 → X3:2, joins the net of wire 3.
    draw(wire(x2, "1", x3, "2", via_x=215))
    # 4b. Deliberately wrong: X3:8 (Body) → X7:1 (Engine). One wire, one
    #     harness — drawn magenta and listed as not in a harness.
    w9 = draw(wire(x3, "8", x7, "1", via_x=255))
    props(w9, "WIRE-1.0mm²-RD", 1.0)
    # 5. Manual terminal override at the from end: K1:87 → F1:1.
    w5 = draw(wire(k1, "87", f1, "1"))
    props(w5, "WIRE-1.5mm²-RD", 8.0, from_t=comp["TERM-FE-1.0mm²-RD"])
    # 6. No wire type yet: A1:2 → K1:86.
    draw(wire(a1, "2", k1, "86", via_x=15))
    # 7. Loose end: F1:2 → free point, labelled BATT_+.
    w7 = draw(loose(f1, "2", 25.0))
    # 8. Two separate ground wires joined into one net by the name GND.
    w8a = draw(loose(a1, "1", 12.0, drop=25.0))
    w8b = draw(loose(k1, "85", 6.0, drop=25.0))
    # 9. A wire touching no pin (for deleting / drawing tests).
    draw([Point(300, 230), Point(340, 230), Point(340, 260)])
    # 10. Jumpers (Phase 6c): both ends on one connector.
    w10 = draw(wire(x7, "3", x7, "4", stub=6.0))
    props(w10, "WIRE-0.5mm²-BK")
    w11 = draw(wire(x3, "5", x3, "6", stub=6.0))
    props(w11, "WIRE-0.5mm²-BK")

    # ── Labels on wires ───────────────────────────────────────────────────────
    def seg_points(seg_id):
        return next(s.points for s in nq.get_wire_segments_for_sheet(s1) if s.id == seg_id)

    def label_on(seg_id, leg=0):
        a, b = seg_points(seg_id)[leg], seg_points(seg_id)[leg + 1]
        nq.create_net_label(NetLabelData(sheet_id=s1, net_name="",
                                         x=(a.x + b.x) / 2, y=(a.y + b.y) / 2))

    label_on(w1)
    label_on(w7)
    label_on(w8a, leg=1)
    label_on(w8b, leg=1)
    win._open_sheet(s1)      # reload with labels, then derive nets
    win._sync_wires()

    # Nets are named by hand, as in Wire Properties (labels only show them, §126);
    # the second GND joins the first, as answering "connect?" with Yes does.
    def name_net(seg_id, name):
        net_id = next(s.net_id for s in nq.get_wire_segments_for_sheet(s1) if s.id == seg_id)
        nq.rename_net(net_id, name, join=True)

    for seg_id, name in ((w1, "IGN_FEED"), (w7, "BATT_+"), (w8a, "GND"), (w8b, "GND")):
        name_net(seg_id, name)
    win._open_sheet(s1)

    # Wire Type tool on the typed wires that have no label yet: each gets a
    # label showing its (automatic) net name and its wire type.
    for seg_id, wire_type, leg in ((w3, "WIRE-0.5mm²-BK", 3), (w4, "WIRE-1.0mm²-RD", 3),
                                   (w5, "WIRE-1.5mm²-RD", 3), (w9, "WIRE-1.0mm²-RD", 1)):
        pts = seg_points(seg_id)
        a, b = pts[min(leg, len(pts) - 2)], pts[min(leg, len(pts) - 2) + 1]
        win._start_wire_type_tool(comp[wire_type])
        # a quarter of the way along, clear of the IGN_FEED label above
        win._on_wire_type_clicked(seg_id, round(a.x + (b.x - a.x) / 4, 3),
                                  round(a.y + (b.y - a.y) / 4, 3))
    open_scene().set_mode(open_scene().mode.SELECT)

    # ── Harness sheets ────────────────────────────────────────────────────────
    from app.database import harness_queries as hq
    from app.utils.page_sizes import HARNESS_TABLE_SMALL
    h_eng = project.create_sheet("Engine Harness", "harness", "A3", 420.0, 297.0,
                                 harness_id=harness["Engine Harness"])
    n_x1 = hq.add_connector_node(h_eng, x1, 340, 80)
    n_x7 = hq.add_connector_node(h_eng, x7, 340, 210)
    n_a1 = hq.add_reference_node(h_eng, a1, 60, 145)
    bp = hq.add_breakout(h_eng, 220, 145)
    for a, b, length in ((n_a1, bp, 600), (bp, n_x1, 350), (bp, n_x7, None)):
        seg = hq.add_segment(a.id, b.id)
        hq.set_segment_length(seg.id, length)

    t = HARNESS_TABLE_SMALL
    h_body = project.create_sheet("Body Harness", "harness", t.name, t.width_mm, t.height_mm,
                                  harness_id=harness["Body Harness"], true_scale=True)
    hq.set_scale_check(h_body, True)
    n_x2 = hq.add_connector_node(h_body, x2, 200, 400)
    n_x3 = hq.add_connector_node(h_body, x3, 1500, 400)
    bp = hq.add_breakout(h_body, 700, 400)
    for a, b, length in ((n_x2, bp, 500), (bp, n_x3, 1000)):   # S2 drawn 800 mm: off scale
        seg = hq.add_segment(a.id, b.id)
        hq.set_segment_length(seg.id, length)
    # ── Splice demo: Lighting sheet + Lighting Harness ────────────────────────
    from PySide6.QtCore import QPointF
    from app.models.instance import HarnessData
    harness["Lighting Harness"] = iq.create_harness(HarnessData(name="Lighting Harness"))
    # Wires leave each connector from its back (spine side), not its mating face.
    x10 = place("DT04-2P", "X10", s2, 250, 150, har="Lighting Harness", mirror=True)
    x11 = place("DT06-2S", "X11", s2, 380, 110, har="Lighting Harness")
    x12 = place("DT06-2S", "X12", s2, 380, 210, har="Lighting Harness")
    sp1 = place("SPLICE-0.5to2.5mm²-IS", "SP1", s2, 320.0, 180.0)
    win._open_sheet(s2)
    lpins = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in open_scene().pin_hits()}
    sp_item = next(it for it in open_scene().items()
                   if isinstance(it, PlacementItem) and it.instance_id == sp1)

    def slot(dx: float, dy: float) -> Point:
        sp = sp_item.mapToScene(QPointF(dx, dy))
        return Point(round(sp.x(), 6), round(sp.y(), 6))

    def to_splice(inst, pin, end: Point, side: float) -> int:
        """Pin → out of the connector's back → across → onto the splice slot."""
        a = lpins[(inst, pin)]
        out = Point(a.x + side * 8, a.y)
        return draw(simplify([a, out, Point(out.x, end.y), end]))

    for inst, pin, end, side, wt in ((x10, "1", slot(-3, 0), 1.0, "WIRE-1.0mm²-RD"),
                                     (x11, "1", slot(0, -3), -1.0, "WIRE-0.5mm²-BK"),
                                     (x12, "1", slot(0, 3), -1.0, "WIRE-0.5mm²-BK")):
        props(to_splice(inst, pin, end, side), wt)
    win._sync_wires()

    h_light = project.create_sheet("Lighting Harness", "harness", "A3", 420.0, 297.0,
                                   harness_id=harness["Lighting Harness"])
    n10 = hq.add_connector_node(h_light, x10, 40, 150)
    n11 = hq.add_connector_node(h_light, x11, 380, 80)
    n12 = hq.add_connector_node(h_light, x12, 380, 220)
    bp = hq.add_breakout(h_light, 240, 150)
    trunk = None
    for a, b, length in ((n10, bp, 400), (bp, n11, 300), (bp, n12, 200)):
        seg = hq.add_segment(a.id, b.id)
        hq.set_segment_length(seg.id, length)
        trunk = trunk or seg
    hq.add_splice(h_light, sp1, trunk.id, distance_mm=150)

    # ── Jumper length and wiring tables (Phase 6c) ────────────────────────────
    from app.database import wiring_table_queries as wtab
    hq.set_jumper_length(wtq.ensure_segment_connection(w11).id, 150.0)
    wtab.place_table(n_x1.id, 250, 20)
    wtab.place_table(n_x7.id, 250, 235)
    t_x3 = wtab.place_table(n_x3.id, 1350, 120)
    wtab.set_scale(t_x3.id, 4.0)
    wtab.place_table(n10.id, 30, 190)

    # ── Accessories (Phase 7a) ────────────────────────────────────────────────
    from app.database import accessory_queries as aq
    comp = {c.name: c.id for c in cq.get_all_components()}

    def top(sheet_id, label):
        return next(sg for sg in hq.get_segments(sheet_id) if sg.label == label and sg.parent_id is None)

    seg1, seg2, seg3 = top(h_eng, "S1"), top(h_eng, "S2"), top(h_eng, "S3")
    hq.set_segment_length(seg3.id, 200)
    aq.create_span(h_eng, comp["CONDUIT-NW13-PA6"], [seg1.id, seg2.id], n_a1.id, 50 / 600, 30 / 350)
    aq.create_span(h_eng, comp["CONDUIT-NW10-PA6"], [seg3.id], seg3.from_node_id, 0.0, 0.1)
    aq.create_span(h_eng, comp["TAPE-PVC-19-BK"], [seg1.id], n_a1.id, 0.0, 1 - 120 / 600, layers=2)
    aq.create_point(h_eng, comp["CLAMP-P-13"], seg1.id, n_a1.id, 0.5)
    aq.create_point(h_eng, comp["GROMMET-EPDM-20"], seg2.id, seg2.from_node_id, 150 / 350)
    aq.create_point(h_eng, comp["LABEL-HS-9x25"], seg3.id, n_x7.id, 40 / 200, "X7 FEED")
    lbp = next(n for n in hq.get_nodes(h_light) if n.label == "BP1")
    for label in ("S1", "S2", "S3"):
        sg = top(h_light, label)
        start = sg.from_node_id if sg.to_node_id == lbp.id else sg.to_node_id
        aq.create_span(h_light, comp["CONDUIT-NW13-PA6"], [sg.id], start, 0.06, 15 / (sg.length_mm or 100))
    aq.create_splitter(h_light, comp["SPL-Y-16-16-16"], lbp.id)

    # ── Cables (Phase 8a) ─────────────────────────────────────────────────────
    from app.database import cable_queries as cabq
    comp = {c.name: c.id for c in cq.get_all_components()}
    # W001 (A1:3 → X1:1) and W002 (A1:4 → X1:2) become the two conductors of a
    # 2-core cable C001 in the Engine Harness; its marker sits across both.
    c001 = cabq.create_cable(comp["CABLE-2C-0.5mm²"])
    cabq.assign(c001, [(wtq.ensure_segment_connection(w1).id, 1), (wtq.ensure_segment_connection(w3).id, 2)])
    p_a, p_b = pins[(a1, "3")], pins[(a1, "4")]
    cabq.create_marker(c001, s1, 92.0, round((p_a.y + p_b.y) / 2, 3))
    # ── HV connectors (Phase 8b) ──────────────────────────────────────────────
    # A series: HVC-280-SERIES holds the shared Parts Assembly Table; -2P-F and
    # -2P-M are based on it (one replaces the housing and hides the cap, the
    # other replaces the terminal and adds a backshell); HVC-630-2P copied the
    # rows once; HVC-1P-NEW has none yet.
    from app.database import hv_assembly as hva
    from app.models.component import ComponentPin
    Row = hva.AssemblyRow
    hv_attrs = {"pitch_mm": 0.0, "ip_rating": "IP6K9K", "mating_system": "HVC-280", "voltage_class": "B",
                "shield_continuity": True, "assembly_torque_nm": 2.5,
                "assembly_tools": "HT-280 crimp tool, 2.5 Nm torque driver", "test_voltage_v": 2500.0,
                "insulation_resistance_mohm": 500.0}

    def hv_connector(name, gender, pn, desc, base=None, pins=3) -> int:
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
    hv_connector("HVC-1P-NEW", "female", "HVC-1P-NEW", "HV connector — table still to fill in", pins=1)
    cq.create_component(Component(
        name="WIRE-35mm²-OR-HV", component_type="wire", description="HV single core 35 mm², orange",
        attributes={"cross_section_mm2": 35.0, "insulation_material": "XLPE", "voltage_rating_v": 1000,
                    "temperature_rating_c": 150, "outer_diameter_mm": 10.5, "color": "OG"}))
    comp = {c.name: c.id for c in cq.get_all_components()}

    # An HV link on its own sheet: X30 (plug) → X31 (receptacle) through the
    # 2-core HV cable C002, in the HV Harness (one 1200 mm segment, drawn orange
    # on both sheets), and an LV wire between their HVIL pins.
    harness["HV Harness"] = iq.create_harness(HarnessData(name="HV Harness"))
    s_hv = project.create_sheet("HV", "logical", "A3", 420.0, 297.0)
    x30 = place("HVC-280-2P-F", "X30", s_hv, 80, 120, har="HV Harness")
    x31 = place("HVC-280-2P-M", "X31", s_hv, 330, 120, har="HV Harness", mirror=True)
    x32 = place("DT04-2P", "X32", s_hv, 80, 240, har="HV Harness")       # on purpose: an HV wire on it
    place("HVC-1P-NEW", "X34", s_hv, 330, 240, har="HV Harness")         # on purpose: no table yet
    win._open_sheet(s_hv)
    hv_pins = {(h.instance_id, h.pin_number): Point(h.x, h.y) for h in open_scene().pin_hits()}
    hv_wires = []
    for n in ("1", "2"):
        a, b = hv_pins[(x30, n)], hv_pins[(x31, n)]
        k = int(n)       # side by side, not on top of each other (WIRE_OVERLAP)
        hv_wires.append(draw(simplify([a, Point(a.x - 6 - 4 * k, a.y), Point(a.x - 6 - 4 * k, a.y + 40 + 6 * k),
                                       Point(b.x + 6 + 4 * k, a.y + 40 + 6 * k), Point(b.x + 6 + 4 * k, b.y), b])))
    c002 = cabq.create_cable(comp["CABLE-HV-2C-4mm²-S"])
    cabq.assign(c002, [(wtq.ensure_segment_connection(seg).id, i + 1) for i, seg in enumerate(hv_wires)])
    first = hv_pins[(x30, "1")]
    cabq.create_marker(c002, s_hv, 200.0, first.y + 52)
    # HVIL: an LV wire X30:3 → X31:3 — allowed, they are HVIL pins.
    a, b = hv_pins[(x30, "3")], hv_pins[(x31, "3")]
    hvil = draw(simplify([a, Point(a.x - 18, a.y), Point(a.x - 18, a.y + 58), Point(b.x + 18, a.y + 58),
                          Point(b.x + 18, b.y), b]))
    props(hvil, "WIRE-0.5mm²-BK")
    # On purpose: an HV wire on the LV connector X32 (HV_ON_LV).
    p32 = hv_pins[(x32, "1")]
    props(draw([p32, Point(p32.x - 30, p32.y)]), "WIRE-35mm²-OR-HV")
    win._sync_wires()
    h_hv = project.create_sheet("HV Harness", "harness", "A3", 420.0, 297.0, harness_id=harness["HV Harness"])
    n30 = hq.add_connector_node(h_hv, x30, 60, 150)
    n31 = hq.add_connector_node(h_hv, x31, 360, 150)
    hq.set_segment_length(hq.add_segment(n30.id, n31.id).id, 1200)
    project.save_project()

    # ── Summary ───────────────────────────────────────────────────────────────
    print(f"Demo project written to: {out}\n")
    routes = hq.all_wire_routes()
    for net in wtq.get_net_wire_list():
        wires = net["wires"]
        print(f"  {net['net_name']:<10} {len(wires)} wire(s)")
        for w in wires:
            issues = "; ".join(w["violations"]) or "ok"
            route = routes.get(w["connection"].id)
            length = route.text if route else ""
            print(f"      {w['from_label']:>6} → {w['to_label']:<6} {w['wire_type'] or '(no type)':<16} "
                  f"{length:<18} {issues}")
    project.close_project()
    win.close()
    del app


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--overwrite"]
    target = Path(args[0]).resolve() if args else DEFAULT_OUT
    if target.exists() and "--overwrite" not in sys.argv:
        sys.exit(f"{target} already exists and may hold hand-testing changes.\n"
                 "Pass --overwrite to replace it, or give another output file.")
    main(target)
