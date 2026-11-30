# Phase 7b — Hand Test List: BOMs, Wire List and Segment Report

Covers the new Project Navigator tabs BOM (a harness / a section /
infrastructure), Wire List and Segments, and the two new Project Settings
(wire end allowance, BOM length unit). Design log section 98; the decisions
are in section 90.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting.

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Test project: Phase 7/testProject/Phase7bDemo.dhelms
(a NEW file — Phase7aDemo.dhelms, which you edited, is untouched)

It is the 7a demo plus BOM data: the DT contact group now has wire seals
chosen by wire outer diameter (1.35–2.0 mm "SEAL-DT-GN (demo)",
2.01–3.0 mm "SEAL-DT-GY (demo)") and a cavity plug "PLUG-DT-SZ16 (demo)".
These are demo part numbers, not real parts.

Open the Project Navigator: View → Open Project Navigator (Ctrl+Shift+P).
Amber text = a line with a note (something missing or to check).


===========================================================================
A. THE TABS
===========================================================================

[ ] A1  Look at the Navigator's tabs.
        Expected: Nets, Warnings, BOM, Wire List, Segments, then the
        later-phase stubs. BOM and Wire List are no longer "coming later".
        Note: →

[ ] A2  BOM tab → open the chooser at the top.
        Expected: "Harness — Engine Harness", "… Body Harness",
        "… Dashboard Harness", "… Lighting Harness", then "Section — …" for
        each vehicle section, and last "Infrastructure — all devices".
        Note: →


===========================================================================
B. HARNESS BOM — Engine Harness
===========================================================================

[ ] B1  Choose "Harness — Engine Harness".
        Expected: bold category rows in this order: Connectors, Wires,
        Terminals, Seals, Cavity plugs, Accessories. Columns: Part number,
        Name, Description, Qty, Unit, Note. Top right: "15 lines".
        Note: →

[ ] B2  Connectors.
        Expected: DT04-4P 1 pc (piece X7), DT06-2S 1 pc (piece X1).
        Note: →

[ ] B3  Wires.
        Expected: FLRY-B-0.5-BK 1150 mm (pieces W002 950, W011 200) and
        FLRY-B-1.0-RD 950 mm (W001 950). Lines are by part number.
        Note: →

[ ] B4  Terminals.
        Expected: AI 0,5-8 WH 1 (A1:4 (W002)), AI 1-8 RD 1 (A1:3 (W001)),
        TERM-DT-SZ16-0.5to1.0mm² 4 (X1:1, X1:2, X7:3, X7:4). The DT terminal
        has no part number, so its name is shown and used to group.
        Note: →

[ ] B5  Seals and cavity plugs.
        Expected: SEAL-DT-GN (demo) 4 pc (the same four cavities: wire Ø
        1.6 and 1.9 mm both fit 1.35–2.0); PLUG-DT-SZ16 (demo) 2 pc for the
        empty cavities X7:1 and X7:2.
        Note: →

[ ] B6  Accessories.
        Expected: CONDUIT-NW13-PA6 870 mm (piece "S1 → BP1 → S2" 870),
        CONDUIT-NW10-PA6 180 mm (S3), TAPE-PVC-19-BK 360 mm ("S1 (2
        layers)": 120 mm × 1.5 overlap × 2 layers), CLAMP-P-13 1, GROMMET 1,
        LABEL 1 with its text "X7 FEED".
        Note: →

[ ] B7  Collapse Pieces, then Expand All.
        Expected: Collapse Pieces leaves the categories open but hides the
        pieces under each line; Expand All shows them all again.
        Note: →


===========================================================================
C. NOTES IN AMBER — Body Harness
===========================================================================

[ ] C1  Choose "Harness — Body Harness".
        Expected: "10 lines, 3 with notes" top right.
        Note: →

[ ] C2  Wires.
        Expected: an amber "(no wire type)" line, 1500 mm, note "1 wire
        without a wire type" (piece W004). FLRY-B-1.0-RD 1500 mm (W003),
        FLRY-B-0.5-BK 150 mm (the jumper W012 at its typed 150 mm).
        Note: →

[ ] C3  Terminals.
        Expected: an amber "(no terminal)" line, 5 pc, note "5 wire ends
        without a terminal" (X3:1, X2:1 of W004, X3:2, X3:5, X3:6). The X3
        (DTM) pins have no terminal group in the demo.
        Note: →

[ ] C4  Seals.
        Expected: an amber "(seal: diameter missing)" line, 1 pc: X2:1 (W004),
        "the wire type has no outer diameter" (W004 has no wire type at all).
        SEAL-DT-GN 1 pc for X2:1 (W003).
        Note: →

[ ] C5  Give W004 the wire type WIRE-0.5mm²-BK (Wire Properties), come back
        to the BOM tab.
        Expected: the "(no wire type)" line is gone and its 1500 mm moves to
        FLRY-B-0.5-BK (now 1650 mm); "(seal: diameter missing)" is gone and
        SEAL-DT-GN is 2 pc (wire Ø 1.6 mm). "(no terminal)" drops to 4 and
        the DT terminal goes up to 2 (0.5 mm² fits it at X2:1).
        Note: →


===========================================================================
D. SPLICES AND THE CONDUIT PIECES — Lighting Harness
===========================================================================

[ ] D1  Choose "Harness — Lighting Harness".
        Expected: Connectors DT04-2P 1 (X10), DT06-2S 2 (X11, X12); Wires
        0.5-BK 1000 mm (W014 550, W015 450), 1.0-RD 150 mm (W013).
        Note: →

[ ] D2  Accessories.
        Expected: CONDUIT-NW13-PA6 801 mm with three pieces S1 361, S2 267,
        S3 173 (one per placed piece); SPL-Y-16-16-16 1 pc at BP1.
        Note: →

[ ] D3  The last category.
        Expected: "Consumables" at the bottom with SPLICE-3P 1 pc
        ("SP1 (2 mm²)"). It is a consumable because 2 mm² is below the
        10 mm² splice threshold.
        Note: →

[ ] D4  Project Settings → set the splice threshold to 1 mm² → OK → BOM tab.
        Expected: SP1 moves from Consumables to a "Splices" category
        (second, after Connectors). Set the threshold back to 10.
        Note: →


===========================================================================
E. A HARNESS WITHOUT WIRES — Dashboard Harness
===========================================================================

[ ] E1  Choose "Harness — Dashboard Harness".
        Expected: Connectors X4, X5, X6; Cavity plugs PLUG-DT-SZ16 4 pc (all
        cavities of X4 and X5 are empty); no Wires, Terminals or Seals
        categories. X6 (TE-MCP) has no terminal group, so it gets no plugs.
        Note: →


===========================================================================
F. SECTION AND INFRASTRUCTURE BOMs
===========================================================================

[ ] F1  Choose "Section — Engine Bay".
        Expected: a "Devices" category with 0332019203 (the relay) 1 and
        ECU-001 1.
        Note: →

[ ] F2  Choose "Section — Dashboard", then "Section — Rear".
        Expected: Dashboard: ATO-10 1. Rear: an empty list, "0 lines".
        Note: →

[ ] F3  Choose "Infrastructure — all devices".
        Expected: all three devices (busbars will join them in Phase 8).
        Note: →

[ ] F4  Place a device on a logical sheet and leave its assignment empty
        (no section, no harness); look at Infrastructure again.
        Expected: it is listed with the amber note "a device in no section".
        Note: →


===========================================================================
G. PROJECT SETTINGS — allowance and length unit
===========================================================================

[ ] G1  File → Project Settings….
        Expected: new fields "Wire end allowance" (0.0 mm) and "BOM length
        unit" (mm / cm / m), with a short explanation.
        Note: →

[ ] G2  Set the allowance to 10 mm → OK → BOM, Engine Harness.
        Expected: FLRY-B-1.0-RD 970 mm (950 + 2 × 10); its piece reads
        "W001 · 950 mm + 2 × 10 mm". FLRY-B-0.5-BK 1190 mm (two wires).
        The Wire List still shows 950 mm: the allowance is for the BOM only.
        Note: →

[ ] G3  Set the unit to m → OK.
        Expected: the wires and the conduit/tape lines show in m (e.g.
        0.97 m, 0.87 m); pieces too. Then back to mm and 0 mm allowance.
        Note: →

[ ] G4  Save, close and reopen the project; open Project Settings.
        Expected: the allowance and the unit are kept.
        Note: →


===========================================================================
H. WIRE LIST
===========================================================================

[ ] H1  Wire List tab, "All wires".
        Expected: 15 wires (W001–W015); columns Wire, Net, Harness, From, To,
        Kind, Wire type, mm², Colour, Length (mm), Length source, Capacity,
        Current, Voltage drop, Cable, Conductor. "15 wires, 9 with notes".
        Note: →

[ ] H2  Length sources.
        Expected: W001 "Segments" 950; W011 (jumper on X7) Kind "Jumper",
        "Default — verify" 200, amber; W012 (jumper on X3) "Manual" 150, not
        amber; W005–W010 "not in a harness", no length.
        Note: →

[ ] H3  Current and voltage drop.
        Expected: W001 1.0 mm², 5 A, capacity 8.8 A, drop 0.083 V (one way,
        over its 950 mm). W002 0.5 mm² at 15 A over a 5.7 A capacity: its
        type, length, source, capacity and current cells are amber.
        Note: →

[ ] H4  W004.
        Expected: wire type "(no wire type)" in amber; no capacity or drop.
        Note: →

[ ] H5  Choose "Harness — Lighting Harness", then "Not in a harness".
        Expected: Lighting: W013–W015 (ends SP1:1…3 at the splice). Not in a
        harness: W005–W010 (6 wires).
        Note: →

[ ] H6  Click the column headers (e.g. Length, Harness).
        Expected: the list sorts by that column; click again to reverse.
        Note: →

[ ] H7  Right-click the W003 row → Wire Properties….
        Expected: Wire Properties opens for W003. (Double-click now shows
        the wire instead, see K5.)
        Note: →


===========================================================================
I. SEGMENTS
===========================================================================

[ ] I1  Segments tab, "Engine Harness".
        Expected: S1 A1 → BP1 600 mm, 2 wires (W001, W002); S2 BP1 → X1
        350, W001, W002; S3 BP1 → X7 200, 0 wires (the jumper W011 does not
        run through a segment).
        Note: →

[ ] I2  "Lighting Harness".
        Expected: the split S1 as its parts: S1a X10 → SP1 150 (W013), S1b
        SP1 → BP1 250 (W014, W015); S2 300 (W014); S3 200 (W015).
        Note: →

[ ] I3  On a harness sheet, clear a segment's length (Segment Properties);
        back to the Segments tab.
        Expected: its length shows "not set" in amber. In the BOM the wires
        through it count in the note "+ n wires without length" (amber), and
        the line keeps the known total. Put the length back.
        Note: →


===========================================================================
J. KEEPING UP TO DATE
===========================================================================

[ ] J1  With the Navigator open on the BOM tab, add a wire to Engine
        Harness (or delete one) on a sheet.
        Expected: the BOM shows the change after switching to another tab
        and back, or straight away when the project change reaches the
        Navigator. The chosen harness stays chosen.
        Note: →

[ ] J2  Add a harness or a section.
        Expected: it appears in the BOM chooser (and Wire List / Segments
        choosers), and the current choice is kept.
        Note: →


===========================================================================
K. DOUBLE-CLICK SHOWS THE ROW ON ITS SHEET (design log section 99)
===========================================================================

Start each with the LOGICAL sheet open, to check the harness sheet is
opened by itself.

[ ] K1  BOM, Engine Harness: double-click the piece "X1" under DT06-2S.
        Expected: the Engine Harness sheet opens, X1 is selected and centred,
        and the main window comes to the front.
        Note: →

[ ] K2  Lighting Harness: double-click the line DT06-2S (not a piece).
        Expected: both X11 and X12 are selected. A bold category row
        ("Connectors") does nothing.
        Note: →

[ ] K3  Engine Harness: double-click W001 under FLRY-B-1.0-RD; then W011
        (the jumper) under FLRY-B-0.5-BK.
        Expected: W001: segments S1 and S2 selected, status "Wire runs
        through S1 + S2 — 950 mm". W011: connector X7 selected (a jumper
        runs through no segment).
        Note: →

[ ] K4  Double-click a terminal or seal piece ("X1:1 (W001)"), a cavity
        plug ("X7:1") and an accessory piece ("S1 → BP1 → S2").
        Expected: the connector X1, the connector X7, the long conduit.
        Note: →

[ ] K5  Right-click the X1 piece → Show on Logical Sheet; then Show on
        Harness Sheet. On an accessory piece, right-click.
        Expected: X1's main placement on its logical sheet, then X1 on the
        harness sheet. For the accessory, "Show on Logical Sheet" is greyed.
        Note: →

[ ] K6  Section — Engine Bay: double-click ECU-001 (from a harness sheet).
        Expected: the logical sheet with A1 selected.
        Note: →

[ ] K7  Wire List: double-click W001; right-click it → Show on Logical
        Sheet; double-click W006 (in no harness). Segments tab: double-click
        S3.
        Expected: W001's route on the Engine Harness sheet, then the whole
        wire on the logical sheet; W006 on its logical sheet; S3 selected on
        the harness sheet.
        Note: →


[ ] K8  Open the Engine Harness sheet. Nets tab: double-click a net that
        is only on a logical sheet (e.g. BATT_+ or GND); then one of its
        wires.
        Expected: the logical sheet opens with the net's wires selected (the
        net row) or that wire (the wire row).
        Note: →

[ ] K9  Nets tab, from the harness sheet: double-click W001; right-click
        W001 → Show on Harness Sheet; right-click W006 → Wire Properties….
        Expected: W001 on its logical sheet; then its route on the Engine
        Harness sheet; W006: its logical sheet opens, the wire selected and
        Wire Properties opens.
        Note: →

[ ] K10 Assign a connector to Engine Harness without placing it on the
        harness sheet; BOM tab → Engine Harness → double-click it.
        Expected: its logical sheet opens with it selected; status "Not on
        the harness sheet yet — selected on its logical sheet." Right-click →
        Show on Harness Sheet opens the harness sheet ("Not drawn on this
        harness sheet."). Dashboard Harness (no harness sheet): X4 goes to
        its logical sheet.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — layout, wording, what the BOM should show differently
---------------------------------------------------------------------------

→
