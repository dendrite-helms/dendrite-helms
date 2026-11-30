# Phase 8b — Hand Test List

Covers HV connectors: the Parts Assembly Table (rows, a base connector with
replace / hide, Copy Rows From…), the HV attributes, rows as BOM lines, the
HV Assembly export sheet, HVIL pins, the HV checks and the orange look.
Design log sections 131 (decisions) and 132 (built).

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

Phase 8/testProject/Phase8bDemo.dhelms is made for it (schema version 23):
your Phase 8a demo with everything in it, plus the HVC-280 series in the
library (SERIES as base, 2P-F and 2P-M based on it, 630-2P with copied
rows, 1P-NEW without a table), and the new sheet "HV 8b" (harness "HV
Harness 8b", with its harness sheet) with
X30 / X31 (an F / M pair: C002 on pins 1–2, an LV wire on the HVIL pins),
X32 (an LV connector with an HV wire — HV_ON_LV on purpose) and X34 (no
table — HV_NO_ASSEMBLY on purpose). The L tests make their own connectors;
the demo's are there to look at and compare. Close without saving if you
want to repeat a test.


===========================================================================
L. LIBRARY: HV CONNECTORS AND THEIR TABLE
===========================================================================

[ ] L1  Database Editor → New component.
        Expected: "Connector (HV)" is in the type list. Make HVC-SERIES:
        its Attributes tab has an "HV connector" box (voltage class, shield
        continuity, torque, tools, test voltage, insulation resistance).
        Set some, OK, Edit… again: they are kept.
        Note: →

[ ] L2  HVC-SERIES → Pin Table: three pins.
        Expected: the Type drop-down offers hvil too. Set pin 3 to hvil.
        Note: →

[ ] L3  HVC-SERIES's page → Assembly tab.
        Expected: only HV connectors have it (an LV connector has none).
        Add Row…: Housing H-100 (per connector, step 1); HV terminal T-35
        (per used cavity, step 2, note "crimp tool HT-500"); Primary seal
        S-10 (per used cavity, step 3). They are listed by step; the tab
        says "Assembly (3 rows)".
        Note: →

[ ] L4  Make HVC-2P (Connector (HV)). Assembly → Based on: HVC-SERIES.
        Expected: the three rows appear in grey, "from HVC-SERIES".
        Edit… is greyed out for them.
        Note: →

[ ] L5  Select the HV terminal row → Replace… → T-25.
        Expected: T-35 is gone from HVC-2P's table; an own row T-25 says
        "own — replaces HV terminal T-35". HVC-SERIES still has T-35.
        Note: →

[ ] L6  Select the seal row → Hide.
        Expected: it stays listed, struck through, "(hidden)"; the button
        now says Show. Show brings it back.
        Note: →

[ ] L7  Add a row to HVC-SERIES (e.g. Cover C-1), then look at HVC-2P.
        Expected: HVC-2P shows the new row too.
        Note: →

[ ] L8  Make HVC-3P → Assembly → Copy Rows From… → HVC-2P.
        Expected: "n rows copied"; they are its own (black), and a later
        change to HVC-SERIES does not reach HVC-3P.
        Note: →

[ ] L9  Try: HVC-SERIES Based on HVC-2P; and delete HVC-SERIES in the
        component list.
        Expected: both refused, saying why (a circle; HVC-2P is based on it).
        Note: →


===========================================================================
D. ON THE SHEETS
===========================================================================

[ ] D1  Place HVC-2P as X10 in a harness, wire two of its cavities with an
        HV wire type (a Wire component whose name ends in "-HV", e.g.
        WIRE-35-HV — the naming rule; or a conductor of an HV cable).
        Expected: in the Device Tree, X10's connector icon is orange (in
        the classic style: its name).
        Note: →

[ ] D2  The harness sheet → put X10 on it.
        Expected: X10's box has an orange outline; LV connectors don't.
        No ⚡ anywhere.
        Note: →

[ ] D3  Draw an HV wire to an LV connector's cavity; and an LV wire to X10
        pin 1 (signal) and to pin 3 (hvil). Run the design rule check.
        Expected: HV_ON_LV for the first; LV_ON_HV for pin 1; nothing for
        the hvil pin.
        Note: →

[ ] D4  Place an HV connector without any rows on a logical sheet; DRC.
        Expected: a warning HV_NO_ASSEMBLY naming it.
        Note: →


===========================================================================
B. BOM AND EXPORT
===========================================================================

[ ] B1  Project Navigator → the harness BOM.
        Expected: a category "HV assembly parts" after Connectors: H-100 ×1,
        T-25 ×2 (two wired cavities), … each with "X10 (HVC-2P, 2 used
        cavities)" under it. A second X10-like connector adds up.
        Note: →

[ ] B2  Export Reports → Manufacturing (Excel or PDF).
        Expected: an "HV Assembly" sheet after Unconnected Pins: X10's steps
        in order with quantities and notes. A harness without HV connectors
        says "No HV connectors in this harness."
        Note: →


===========================================================================
I. LIBRARY EXPORT / IMPORT
===========================================================================

[ ] I1  Library → Export Library…; a new project → Import Library….
        Expected: HVC-2P is still based on HVC-SERIES, with T-25 replacing
        T-35 and the seal hidden; HVC-3P has its copied rows.
        Note: →


===========================================================================
H. A HARNESS SHEET SHOWING ANOTHER HARNESS (design log §133)
===========================================================================

[ ] H1  Your case: put X14 on the sheet called "Test Harness".
        Expected: refused, saying X14 belongs to Test Harness but this sheet
        shows Body Harness, and what to do.
        Note: →

[ ] H2  On that sheet (still empty): Sheet → Assign Harness… → Test Harness.
        Expected: the question says it shows Body Harness now; afterwards X14
        and X15 can be placed on it. On a harness sheet with something on it,
        Assign Harness… is greyed out.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — roles missing, rows hard to read, quantities you expected
differently
---------------------------------------------------------------------------

→
