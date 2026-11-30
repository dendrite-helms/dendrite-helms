# Sheet Frame and Numbers — Hand Test List

Covers the port cross-references: the sheet frame with zones, sheet
numbers, Renumber Sheets (step 1), and the port's new look (step 2). Design
log sections 119 (decisions), 120 and 121.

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

Any project works; Phase 8/testProject/Phase8aDemo.dhelms is a good one.
When an older project is opened, its sheets get the numbers 1, 2, 3 … in
the Sheet tree's order (the file is migrated, with a .v18.bak backup).


===========================================================================
F. THE SHEET FRAME
===========================================================================

[ ] F1  Open a logical A3 sheet (e.g. Power & Signals).
        Expected: a frame 5 mm inside the page edge; columns 1–8 along the
        top, rows A–F on the left and right, a short line between zones;
        the grid only inside the drawing area; bottom right in bold the
        sheet number and name ("3  Power & Signals").
        Note: →

[ ] F2  Open an A4 portrait sheet, and a harness sheet (e.g. Body Harness,
        2 m × 0.8 m).
        Expected: A4 portrait has 4 columns × 6 rows. The 2 m sheet has 40
        columns and rows A–R — the letters I and O are left out (not to be
        read as 1 and 0).
        Note: →

[ ] F3  Look for anything drawn under the frame strip, near the page edge.
        Expected: it is still there (drawn over the strip); move it into the
        drawing area.
        Note: →

[ ] F4  View → Appearance: Classic and Refined.
        Expected: the frame is drawn in both, in the style's colours.
        Note: →


===========================================================================
N. SHEET NUMBERS
===========================================================================

[ ] N1  Look at the Sheet tree.
        Expected: each sheet shows its number before its name ("3  Power &
        Signals"); its tooltip shows "Number: 3".
        Note: →

[ ] N2  Right-click a sheet → Sheet Number… → type "01_A1" → OK.
        Expected: the Sheet tree and the open sheet's frame show "01_A1".
        Note: →

[ ] N3  Sheet Number… on another sheet → type "01_a1" (another sheet has
        01_A1).
        Expected: refused — "Sheet '…' already has the number 01_a1." — and
        asked again (upper and lower case count as the same). Cancel keeps
        the old number.
        Note: →

[ ] N4  Sheet Number… → clear the field → OK.
        Expected: the sheet has no number; the tree and the frame show only
        its name.
        Note: →

[ ] N5  New Sheet (with the last sheet numbered e.g. 01_A2).
        Expected: "Sheet number" is filled in with 01_A3. Type a number
        another sheet has → OK is refused with a message.
        Note: →

[ ] N6  Drag a sheet to another place in the Sheet tree.
        Expected: its number stays (numbers are not renumbered by order).
        Note: →


===========================================================================
R. RENUMBER SHEETS
===========================================================================

[ ] R1  Right-click a sheet → Renumber Sheets….
        Expected: all sheets in the Sheet tree's order with "Number now" and
        "New number"; pattern prefix empty, start 1, step 1, digits 1. No
        order choices (sheets keep the tree's order).
        Note: →

[ ] R2  Prefix "01_A" → the preview shows 01_A1, 01_A2 …; drag a row to
        another place in the preview → the numbers follow; Renumber.
        Expected: the Sheet tree and the open frames show the new numbers.
        Note: →

[ ] R3  Select two sheets (Shift/Cmd+click) → right-click → Renumber 2
        Sheets… → choose numbers another sheet (not selected) already has.
        Expected: those rows are red, "another sheet already has that
        number", Renumber is greyed out. Swapping the two sheets' own
        numbers is fine.
        Note: →

[ ] R4  DRC on a sheet whose number another sheet also has (only possible
        in files put together outside the program).
        Expected: SHEET_NUMBER_DUPLICATE warning naming the other sheet.
        Note: →


===========================================================================
P. THE PORT'S NEW LOOK
===========================================================================

[ ] P1  Place a new port on a wire's loose end, with a matching port on
        another sheet (e.g. TO_LIGHTS).
        Expected: a small symbol of fixed size; the net name above the wire
        right next to the port; past the symbol the other port's sheet
        number and zone, e.g. "4.E1". Hover: "→ Lighting / E1".
        Note: →

[ ] P2  Open an older project (e.g. the 8a demo).
        Expected: its ports show their port names (as before). Right-click a
        port → Show Zones of Matching Ports: it shows the zones; right-click
        → Show Port Name: back. Edit Port… has the same choice ("Shows:").
        Note: →

[ ] P3  Move the matching port on the other sheet to another zone; come
        back (or have both sheets side by side).
        Expected: the zone follows (e.g. 4.E1 → 4.C3).
        Note: →

[ ] P4  Renumber the other sheet (Sheet Number… → 01_A4).
        Expected: the port shows 01_A4.E1.
        Note: →

[ ] P5  Rotate a port (R) through 90°, 180°, 270°.
        Expected: the texts stay readable: above a horizontal wire, beside a
        vertical one, reading bottom to top.
        Note: →

[ ] P6  A port with no matching port, set to show zones; a port matched on
        two other sheets.
        Expected: no match: its port name in grey. Two matches: both zones,
        "3.F8, 5.B2".
        Note: →

[ ] P7  Select several ports (Shift+click or a selection box), right-click
        one of them → Show Zones of Matching Ports (n Ports); then → Show
        Port Names (n Ports).
        Expected: all selected ports switch; the status bar says "x of n
        ports now show …"; an entry is greyed out if all already show that.
        Note: →

[ ] P8  Place an "in" and an "out" port in empty space (no wire).
        Expected: each has a small open circle where the wire is to connect;
        "in" has its point at the circle, "out" its flat end. Draw a wire to
        one: its circle goes.
        Note: →

[ ] P9  Look at ports of each direction, in both appearance styles.
        Expected: a 2 mm black line where the wire connects, then a small
        2 × 2 mm triangle: "in" pointing at the wire, "out" pointing away,
        "both" a diamond; refined light grey with a dark outline, classic
        purple. A port with no wire: a small open circle at the line's end.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — the frame's look, zone sizes, where the number shows
---------------------------------------------------------------------------

→
