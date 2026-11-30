# Phase 8a — Hand Test List: Multi-Core and HV Cables

Covers cable types in the library, Assign to Cable on logical sheets, the
cable marker, HV cables in orange, cables in the BOM, the wire list, the
Device Tree, the conduit check and the cable design rules. Design log
sections 107 (decisions) and 109.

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

Test project: Phase 8/testProject/Phase8aDemo.dhelms (a NEW file; the
Phase 7 demos are untouched). It contains everything from the 7c demo, plus:
  - W001 and W002 (A1 → X1) are the conductors of cable C001
    (CABLE-2C-0.5mm², Engine Harness), with its marker on Power & Signals;
  - a sheet "HV" and harness sheet "HV Harness": X30 → X31 through C002
    (CABLE-HV-2C-4mm²-S), drawn orange.
Older projects get the 5 demo cables with Library → Import Library….


===========================================================================
A. LIBRARY (Database Editor, Ctrl+D)
===========================================================================

[ ] A1  Look at the component browser.
        Expected: "Multi-Core Cable" (CABLE-2C-0.5mm², CABLE-4C-1.0mm²-S,
        CABLE-2P-0.5mm²-S), "HV Cable" (CABLE-HV-1C-35mm²-S,
        CABLE-HV-2C-4mm²-S) and "Cable Conductor (core)" with the cores
        already made (CORE-0.5mm²-BN …). Clicking a cable shows its
        conductors, Ø, shield, jacket (HV: class, voltage, outer shield).
        Note: →

[ ] A2  New Component → Multi-Core Cable. Set Conductors to 3, change a
        colour and a cross section, set the outer diameter → OK; reopen it.
        Expected: a table row per conductor (No., Colour, Cross section);
        the values are kept.
        Note: →

[ ] A3  New Component → HV Cable.
        Expected: the same page plus the HV fields (inner / outer shield,
        inner jacket, orange jacket mandatory, voltages, currents, HV safety
        class B / C, standard, OEM spec).
        Note: →


===========================================================================
B. ASSIGN TO CABLE (logical sheet)
===========================================================================

[ ] B1  Power & Signals: look at W001 and W002 (A1 → X1).
        Expected: an oval across both wires with "C001  CABLE-2C-0.5mm²"
        below it. Hover a wire: "Cable C001 / 1 BN (CABLE-2C-0.5mm²)".
        Their wire labels show CORE-0.5mm²-BN / -BU.
        Note: →

[ ] B2  Shift+click W003 and W004 (X2 → X3) → right-click one of them →
        "Assign 2 Wires to Cable…" → New cable of type CABLE-4C-1.0mm²-S.
        Expected: the dialog lists both wires with a conductor each (1 BN,
        2 BU); OK → a marker C003 where you right-clicked; the wires keep
        their IDs and get the core types; the status bar says which
        conductors they became.
        Note: →

[ ] B3  Right-click another wire → Assign to Cable… → "Add to existing
        cable" → C003.
        Expected: only its free conductors (3 BK, 4 GY) are offered.
        Note: →

[ ] B4  Try to give a cable more wires than it has conductors (e.g. 3
        wires to a 2-core).
        Expected: OK is greyed out: "Not enough conductors …".
        Note: →

[ ] B5  Drag the C003 marker along the wires; move one of its wires.
        Expected: the oval moves and always encloses its wires; after
        reopening the sheet it is where you left it.
        Note: →

[ ] B6  Wire Type tool (T) on a conductor; double-click it for Wire
        Properties.
        Expected: the tool refuses ("conductor … of cable … — its type is
        the cable's core"); Wire Properties shows "Cable: C003 — conductor
        1 BN (…)" with the wire type greyed out.
        Note: →

[ ] B7  Right-click a conductor → Remove from Cable; then right-click the
        marker → Remove Cable (its wires stay).
        Expected: the wire leaves the cable (keeps its core type); after
        the cable's last wire leaves, the cable and its marker are gone.
        Note: →


===========================================================================
C. HV CABLES ARE ORANGE (no symbol)
===========================================================================

[ ] C1  Open the sheet "HV".
        Expected: X30 → X31, both conductors of C002 orange, its marker
        orange ("C002  CABLE-HV-2C-4mm²-S"); no ⚡ anywhere.
        Note: →

[ ] C2  Open the harness sheet "HV Harness".
        Expected: segment S1 (1200 mm) orange; its tooltip lists the
        conductors ("C002/1 BK …") and "Cables: C002 …".
        Note: →


===========================================================================
D. HARNESS, BOM, LISTS
===========================================================================

[ ] D1  Navigator → BOM → Engine Harness.
        Expected: a "Cables" category after Wires: CABLE-2C-0.5mm² 950 mm
        (piece "C001 (W001, W002)"); W001 and W002 are no longer under
        Wires; terminals and seals still counted per conductor end.
        Note: →

[ ] D2  Project Settings → Wire end allowance 10 mm; BOM again.
        Expected: C001 970 mm (950 + 2 × 10).  Set it back to 0.
        Note: →

[ ] D3  Navigator → Wire List.
        Expected: Cable and Conductor columns filled for the conductors (C001,
        1 BN; C002, 1 BK …). Export → the Manufacturing workbook's Wire List
        and Connector Pin Table have Cable columns.
        Note: →

[ ] D4  Device Tree → Engine Harness and HV Harness.
        Expected: "Multi-Core Cables (1)" with "C001  CABLE-2C-0.5mm²  (2/2
        conductors)  950 mm" and its conductors "1 BN · W001 …" nested
        under it (C002 in orange); the conductors are not under Wires.
        Note: →

[ ] D5  Put a conduit on S1 of the Engine Harness (Draw → Place Accessory)
        small enough to trigger the size check.
        Expected: ACC_CONDUIT_SIZE counts C001 once with its outer Ø (4.8
        mm), not its two cores.
        Note: →


===========================================================================
E. DESIGN RULES
===========================================================================

[ ] E1  Run DRC on the Engine Harness sheet.
        Expected: no CABLE_ROUTE: C001's conductors run together (A1 → BP1
        → X1).
        Note: →

[ ] E2  Make a cable whose conductors go to connectors on different
        branches (e.g. one to X1, one to X7 of the Engine Harness).
        Expected: allowed (they fan out at the cable's end) — no CABLE_ROUTE.
        Note: →

[ ] E3  Put one conductor of a cable into another harness (Wire Properties
        → Harness), run DRC on its logical sheet.
        Expected: CABLE_HARNESS: "Cable … has conductors in … and … — a
        cable belongs to one harness."
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — the marker's look, what else a cable should show
---------------------------------------------------------------------------

→
