# Phase 6c — Hand Test List: Jumpers and Wiring Tables

Covers jumper wires (default length flagged "verify", typed lengths, the
loop symbol on harness sheets) and connector wiring tables on harness
sheets. Design log section 83.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting
(e.g. "B3 failed").

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Test project: Phase 6/testProject/Phase6cDemo.dhelms
(a NEW file — Phase6Demo.dhelms and Phase6bDemo.dhelms are untouched)

It contains everything from the 6b demo, plus:
  - Jumper X7:3 → X7:4 (Engine Harness, sheet "Power & Signals"), on the
    default length (200 mm, flagged "verify").
  - Jumper X3:5 → X3:6 (Body Harness), with a typed length of 150 mm.
  - Wiring tables: X1 and X7 on "Engine Harness", X3 on "Body Harness"
    (enlarged to 400 % — it is a 1:1 sheet), X10 on "Lighting Harness".

The first time you open an OLDER demo file with this version, it is
upgraded automatically and a backup "<name>.v9.bak" is written next to it
(see D3).


===========================================================================
A. JUMPER WIRES
===========================================================================

[ ] A1  Open "Engine Harness". Look at X7.
        Expected: a small amber, dashed loop on top of the X7 box,
        labelled "200 mm".
        Note: →

[ ] A2  Hover the loop.
        Expected: tooltip "Jumper W0..  X7:3 → X7:4", "200 mm — Default —
        verify", and what double-click / right-click do.
        Note: →

[ ] A3  Drag X7 somewhere else.
        Expected: the loop moves with the box. Pressing on the loop itself
        also drags X7.
        Note: →

[ ] A4  Double-click the loop, type 180, OK.
        Expected: the loop turns dark grey and solid, labelled "180 mm".
        Status bar: "W0..: length set to 180 mm."
        Note: →

[ ] A5  Double-click the loop again, clear the field, OK.
        Expected: back to amber "200 mm" (the default, verify again).
        Note: →

[ ] A6  Right-click the loop.
        Expected: Set Jumper Length… / Confirm Default Length (200 mm) /
        Reset to Default Length. "Confirm" is only enabled while it is on
        the default; "Reset" only once a length was typed. Try Confirm:
        the loop turns grey with "200 mm".
        Note: →

[ ] A7  Open "Body Harness" and zoom in on X3.
        Expected: a grey (typed) loop labelled "150 mm".
        Note: →

[ ] A8  Project Navigator → Nets. Find the X7:3 → X7:4 wire (after A5,
        so it is on the default again).
        Expected: Length "200 mm  (verify)" in amber; tooltip "jumper on
        X7: default length 200 mm — verify". The X3 jumper shows "150 mm".
        Note: →

[ ] A9  Device Tree → Engine Harness → Wires. Find the jumper.
        Expected: its row shows "200 mm  (verify)".
        Note: →

[ ] A10 Right-click the jumper wire on "Power & Signals" → Wire
        Properties….
        Expected: the Length row is a field (empty, grey "200" shown) with
        "mm" and an amber "jumper — Default (200 mm), verify". Type 210,
        OK; reopen: the field shows 210 and "jumper — length typed".
        Type "abc" and press OK: refused with a message.
        Note: →

[ ] A11 Wire Properties of an ordinary wire (e.g. A1:3 → X1:1).
        Expected: Length is plain text (from the segments), no field.
        Note: →

[ ] A12 File → Project Settings…: set "Default jumper length" to 250 mm.
        Expected: every jumper still on the default (amber) now shows
        250 mm; jumpers with a typed length keep theirs.
        Note: →

[ ] A13 On "Engine Harness" (X7 jumper on the default), Sheet → Run
        Design Rule Check.
        Expected: a warning JUMPER_LENGTH: "… W0.. is a jumper on X7:
        default length … mm — verify …". Type its length; run DRC again:
        the warning is gone.
        Note: →

[ ] A14 File → Project Settings… → Wire type enforcement: Strict (some
        wires in Engine Harness have no wire type).
        Expected: the X7 loop is grey, labelled "—"; tooltip mentions
        Strict. Net List: "blocked (Strict)". Set it back to Warn.
        Note: →

[ ] A15 On "Lighting" press W and draw a wire from X12 pin 2 to X12 pin 1
        (both ends on X12). Open "Lighting Harness".
        Expected: a new amber "200 mm" loop on X12. Right-click X12 → Place
        Wiring Table: cavity 1 lists two lines (SP1 and the jumper to X12 /
        2), cavity 2 points at X12 / 1.
        Note: →


===========================================================================
B. WIRING TABLES
===========================================================================

[ ] B1  On "Engine Harness" look at the X1 and X7 tables.
        Expected: a title "X1  DT06-2S", a header row, one line per cavity:
        Cavity, Pin Name, Wire Colour, Cross Section (mm²), Net Name,
        Target Device, Target Pin, Wire Length (mm), Terminal. A dashed
        leader line runs to the connector.
        Note: →

[ ] B2  X7's table.
        Expected: cavity 2 (unused) in grey with empty cells; cavities 3
        and 4 (the jumper) point at each other (X7 / 4 and X7 / 3), length
        "200  (verify)" in amber.
        Note: →

[ ] B3  Drag a table somewhere else.
        Expected: it moves (snapping to the grid); the leader line follows.
        Drag the connector: the leader's end follows the connector.
        Note: →

[ ] B4  Click a table to select it, then drag the small square at its
        bottom-right corner.
        Expected: the whole table grows / shrinks (text too). Status bar:
        "Wiring table at …%".
        Note: →

[ ] B5  Right-click a table → Columns….
        Expected: a checkbox per column ("Wire" — the W0.. ID — is off by
        default). Untick a few, OK: the table drops those columns. Untick
        all: OK is disabled. "Restore Defaults" ticks the default set.
        Note: →

[ ] B6  Right-click a table → Reset Size (100 %).
        Expected: back to normal size (only enabled when resized).
        Note: →

[ ] B7  Right-click the X1 box.
        Expected: "Remove Wiring Table" (it has one). Choose it: the table
        goes. Right-click again: "Place Wiring Table" — the table comes
        back above-right of X1 and is selected.
        Note: →

[ ] B8  Right-click a device reference (A1) or a splice.
        Expected: no wiring table entry (connectors only).
        Note: →

[ ] B9  Select a table and press Delete.
        Expected: the table goes; the connector stays.
        Note: →

[ ] B10 Live update on the harness sheet: double-click S2 (BP1 – X1) and
        type another length.
        Expected: X1's Wire Length cells (cavities 1 and 2) change at once.
        Note: →

[ ] B11 Live update from a logical sheet: on "Power & Signals" change the
        wire type of A1:3 → X1:1 (Wire Properties), then open
        "Engine Harness".
        Expected: X1 cavity 1 shows the new colour and cross section, and
        its terminal is re-evaluated.
        Note: →

[ ] B12 "Body Harness" (1:1): the X3 table at 400 %.
        Expected: readable at a zoom where the whole harness fits. Cavity 1
        and 2 both show X2 / 1 (two wires on X2:1). Cavity 8 shows X7 / 1
        with length "—" (that wire is in no harness).
        Note: →

[ ] B13 "Lighting Harness": X10's table.
        Expected: cavity 1 → SP1 / 1, 150. Cavity 2 unused (grey).
        Note: →

[ ] B14 Right-click X1 → Remove from Harness Sheet.
        Expected: its wiring table goes with it. Place X1 again (I): it
        comes back without a table.
        Note: →


===========================================================================
C. SAVING
===========================================================================

[ ] C1  Move, resize and change the columns of a table, type a jumper
        length, then File → Save, close and reopen the project.
        Expected: everything as you left it.
        Note: →

[ ] C2  Make a change (move a table), then close and choose Don't Save.
        Reopen.
        Expected: the change is gone.
        Note: →


===========================================================================
D. GENERAL
===========================================================================

[ ] D1  Dark mode: open a harness sheet.
        Expected: tables, loops and amber flags readable (the sheet itself
        stays white).
        Note: →

[ ] D2  Hand-test lists from earlier phases still pass where you re-check
        them (nothing that used to work broke).
        Note: →

[ ] D3  Open your Phase6bDemo.dhelms.
        Expected: opens normally; a backup "Phase6bDemo.dhelms.v9.bak"
        appears next to it. Its jumper-less harnesses look the same as
        before.
        Note: →


===========================================================================
E. VIEW TOGGLES (design log section 84)
===========================================================================

[ ] E1  On "Engine Harness" open the View menu.
        Expected: "Jumper Loops (harness sheets)" and "Wiring Table Leader
        Lines (harness sheets)", both ticked. On a logical sheet both are
        greyed out.
        Note: →

[ ] E2  Untick Jumper Loops.
        Expected: the loop on X7 disappears; the leader lines stay. The X7
        table, the Net List and Wire Properties still show the jumper's
        length. Give a segment a length: the loop stays hidden.
        Note: →

[ ] E3  Untick Wiring Table Leader Lines. Drag the X1 and X7 tables to one
        side of the sheet.
        Expected: the dashed lines are gone; tables stay and still update.
        Loops are unaffected (tick Jumper Loops again: the loop is back).
        Note: →

[ ] E4  Open another harness sheet, then come back. Then Save, close and
        reopen the project.
        Expected: each sheet keeps its own settings (e.g. Lighting Harness
        still shows its leader lines).
        Note: →


===========================================================================
F. DEVICE TREE NAVIGATION (design log section 85)
===========================================================================

[ ] F1  Open "Engine Harness". In the Device Tree double-click X1 (the
        parent row under Engine Harness → Connectors).
        Expected: "Power & Signals" opens with X1 selected and centred —
        even though X1 is also on the open harness sheet.
        Note: →

[ ] F2  Expand X1 and double-click its child row "↳ Engine Harness
        (harness sheet)".
        Expected: "Engine Harness" opens with the X1 box selected.
        Note: →

[ ] F3  Same with other types: A1 (device, Engine Bay section; child row on
        Engine Harness as a reference) and SP1 (splice; child row on
        Lighting Harness).
        Expected: parent row → its logical sheet; child row → the harness
        sheet with it selected.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------
Anything else you noticed (looks, speed, wording, ideas):

→
