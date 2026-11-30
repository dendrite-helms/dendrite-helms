# Phase 11p — Wiring Tables for Splices; Claude Code Places Wiring Tables - Hand Test List

Built on 2026-11-24 (design log §181). A splice on a harness sheet can have a
wiring table like a connector's, with the same columns: a line per port in port
order, the port number in the Cavity column, and Pin Name and Terminal left
empty. Claude Code can now place and remove wiring tables for connectors and
splices. Not covered here: connector wiring tables themselves (Phase 6c list),
which have not changed.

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

1. Install the new app (dist/Dendrite-HELMS-0.1.0.dmg, Replace). The file
   version is still 40, so nothing changes in your files until you place a table.
2. Open Phase 11/testProject/Phase11pDemo.dhelms (a fresh copy of the 7c
   demo) and open the harness sheet "Lighting Harness". On it:
   X10 —S1a 150— SP1 —S1b 250— BP1, then BP1 to X11 (S2) and X12 (S3).
   The splice SP1 has three wires (to X10:1, X11:1 and X12:1) and no table.
   X10 already has a wiring table.
3. The tests build on each other within each section.

===========================================================================
S. A SPLICE'S WIRING TABLE BY HAND
===========================================================================

[ ] S1  Right-click the SP1 diamond.
        Expected: the menu has "Place Wiring Table" at the top, above
        "Remove Splice from Segment".
        Note: →

[ ] S2  Choose Place Wiring Table.
        Expected: a table appears above and to the right of SP1, selected,
        with a dashed leader line to the diamond. The status bar reads
        "Wiring table for SP1 placed — drag it where it goes; the corner
        handle resizes it."
        Note: →

[ ] S3  Read the table.
        Expected: the title is "SP1  SPLICE-0.5to2.5mm²-IS". The columns are the
        same as X10's table. There are three lines with Cavity 1, 2 and 3, in that order:
          1  RD  1    Net1  X10  1  150
          2  BK  0.5  Net1  X11  1  550
          3  BK  0.5  Net1  X12  1  450
        Pin Name and Terminal are empty on every line.
        Note: →

[ ] S4  Drag the table elsewhere, then make it bigger with its corner handle.
        Expected: it moves and scales like a connector's table; the leader
        line follows it.
        Note: →

[ ] S5  Drag X10 down by a few centimetres.
        Expected: SP1 slides along its segment, and the table's leader line
        stays attached to the SP1 diamond while you drag and after you let go.
        Note: →

[ ] S6  Right-click the table → Columns…, untick Pin Name and Terminal, OK.
        Expected: the two empty columns disappear; the rest stays.
        Note: →

[ ] S7  View → Wiring Table Leader Lines (untick), then tick it again.
        Expected: SP1's leader line hides and comes back with the others.
        Note: →

[ ] S8  Right-click SP1 again.
        Expected: the menu now says "Remove Wiring Table". Choose it.
        Expected: the table goes; SP1 stays on its segment.
        Note: →

[ ] S9  Place SP1's table again, then Edit → Undo.
        Expected: the table goes. Edit → Redo brings it back.
        Note: →

[ ] S10 Save, close and reopen the project, then open Lighting Harness.
        Expected: SP1's table is where you left it, with its size and columns.
        Note: →

[ ] S11 Right-click SP1 → Remove Splice from Segment.
        Expected: the table goes with the splice; S1a and S1b merge back into S1.
        (Undo afterwards to get them back.)
        Note: →

[ ] S12 Right-click the breakout point BP1.
        Expected: no Place Wiring Table on its menu.
        Note: →

===========================================================================
C. CLAUDE CODE (Tools → Connect Claude Code… must be connected)
===========================================================================

[ ] C1  Ask Claude Code: "Put a wiring table on SP1" (with SP1 table-less).
        Expected: the table appears beside SP1, as in S2; the change shows in
        the Claude Code Changes panel as "Wiring table for SP1 on Lighting
        Harness's sheet"; Edit → Undo takes it away.
        Note: →

[ ] C2  Ask it to put wiring tables on X11 and X12, at the right side of the sheet.
        Expected: both tables appear on the right, each with its leader line.
        Note: →

[ ] C3  Ask it to put a wiring table on SP1 again (while it has one).
        Expected: it is refused with "SP1: This splice already has a wiring
        table." and nothing changes.
        Note: →

[ ] C4  Ask it to remove the wiring tables of X11 and X12.
        Expected: both go; X11 and X12 stay on the sheet.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
