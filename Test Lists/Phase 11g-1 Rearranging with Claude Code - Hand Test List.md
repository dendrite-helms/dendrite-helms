# Phase 11g-1 — Rearranging with Claude Code (§169 part 1) — Hand Test List

Claude Code can now see a sheet (a picture, and where every item is drawn),
move items that are already placed to a place you name in your words (a zone,
columns, beside an item), and draw wires again without deleting them, so wire
IDs, net names and wire properties stay. It can also take an item's drawing off
a sheet and put it back, and place a device without drawing some of its
built-in connectors. Decided in design log §169 (from the E30 cluster
feedback). **Not here yet:** mating by Claude Code, test contacts, renumbering
wires and deleting empty sheets (part 2).

You test by asking Claude Code in plain words; it chooses the operations. The
texts below are what Dendrite writes in the **Claude Code Changes** panel. If
Claude Code words a request differently (for example zone D4 instead of
"columns 4–5"), the line differs accordingly. Judge whether the result is what
you asked for.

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

1. **Your E30 drawing is not saved.** The file E30_Cluster.dhelms on disk is
   empty; the drawing exists only in the Dendrite that is open. Use
   File → Save there first (Claude Code never saves).
2. Install the new app: quit Dendrite, open `dist/Dendrite-HELMS-0.1.0.dmg`,
   drag Dendrite HELMS onto Applications and choose **Replace**.
3. Open **Phase 11/testProject/Phase11g1Demo.dhelms** and the sheet
   **Bench test**. It's crowded on purpose, the way Claude Code placed things
   in your project:
   - A20 CLUSTER-DEMO, a device with pins 1–6 and a built-in connector
     A20-C2, which sits on A20's right edge over pins 4–6;
   - G20 BENCH-SUPPLY (+, −), R20 and R21 RES-1K, Q20 NPN-BC547 (B, C, E),
     and X20 DT06-4S;
   - wires W147 to W153; G20:+ to A20:4 is **not** drawn (no clean path).
4. Tools → Connect Claude Code…: the first two boxes ticked (read, change).
   Start Claude Code in a terminal.

The tests build on each other in order. To start again, close the project
without saving and open the demo again.

===========================================================================
S. SEEING THE SHEET
===========================================================================

[ ] S1  Ask Claude Code: "Look at the sheet Bench test in Dendrite and tell
        me what is on it and where."
        Expected: it looks at a picture of the sheet. Tools → Connect Claude
        Code… → Recent requests shows a line "get_sheet_image — Bench test".
        It names A20, G20, R20, Q20, R21 and X20 and where they are. Does its
        description match what you see?
        Note: →

[ ] S2  Ask: "Exactly where is X20 drawn, in mm and frame zones?"
        Expected: a box in mm (x, y, width, height; y counted downwards) and
        its zones, such as "A7–A8". Do the zones match the frame letters and
        numbers you see?
        Note: →

===========================================================================
M. MOVING ITEMS
===========================================================================

[ ] M1  Ask: "Move X20 into column 8."
        Expected: X20 goes into column 8 at the same height. The Changes panel
        shows "Moved X20 into column 8 on Bench test; wires routed again: W151
        and W153". Click each wire: still W151 (X20:1 to R20:2) and W153
        (X20:2 to A20:2), with the same nets.
        Note: →

[ ] M2  Ask: "Move G20 25 mm below A20."
        Expected: "Moved G20 below A20 on Bench test; wires routed again:
        W147". G20 sits under A20, centred under it.
        Note: →

[ ] M3  Ask: "Move R20, Q20 and R21 together to zone D4."
        Expected: "Moved Q20, R20 and R21 to zone D4 on Bench test; wires
        routed again: W150, W151 and W152". The three keep their places
        relative to each other; the group's top left is in D4.
        Note: →

[ ] M4  Ask: "Move X20 right next to A20, 2 mm away."
        Expected: refused, and nothing moves. Claude Code passes on Dendrite's
        reason, which starts "Not moved: the place overlaps …" and names the
        items and wires in the way.
        Note: →

[ ] M5  Edit → Undo.
        Expected: M3 is undone as one step. R20, Q20 and R21 are back where
        they were after M2, with their wires as before.
        Then Edit → Redo, so M3 is done again for the next tests.
        Note: →

[ ] M6  Ask: "Move A20-C2 down 20 mm." (a built-in connector, which can't move
        alone)
        Expected: the whole of A20 moves 20 mm down with its C2. The line
        starts "Moved A20 by 0, 20 mm on Bench test". Then undo it.
        Note: →

===========================================================================
W. WIRES KEEP THEIR NAMES
===========================================================================

[ ] W1  Ask: "Rename net Net47 to BENCH_GND, then route all wires on Bench
        test again."
        Expected: two lines: "Net Net47 → BENCH_GND", then "Re-routed on
        Bench test; wires routed again: …" listing the wires. Click W147 and
        W152: net BENCH_GND, IDs unchanged.
        Note: →

[ ] W2  Look at the sheet after W1.
        Expected: every wire runs in right angles from pin to pin, and none
        lies on top of another (no red wires). Claude Code reports no new
        rule-check findings. Are the routes reasonable? Note any that go a
        long way round.
        Note: →

===========================================================================
P. A BUILT-IN CONNECTOR THAT ISN'T DRAWN
===========================================================================

[ ] P1  Ask: "Connect G20:+ to A20:4."
        Expected: refused: "No clean path from G20:+ to A20:4 on Bench test —
        items are in the way. …". A20-C2 covers A20's pins 4–6, the same
        situation as C2 in your E30 project.
        Note: →

[ ] P2  Ask: "Take A20-C2 off the sheet; it stays part of A20."
        Expected: "A20-C2 taken off Bench test (still part of A20)". The C2
        symbol is gone from the sheet. In the Device Tree, A20-C2 is still
        under A20, in grey (not on a sheet).
        Note: →

[ ] P3  Ask: "Put A20-C2 back on the sheet."
        Expected: "Placed A20-C2 again on Bench test (on A20)". It sits on
        A20's right edge again.
        Note: →

[ ] P4  Ask: "Take A20-C2 off the sheet again and then connect G20:+ to
        A20:4."
        Expected: "A20-C2 taken off Bench test (still part of A20)" and "Wire
        W154: G20:+ → A20:4 on Bench test".
        Note: →

[ ] P5  Ask: "Place another CLUSTER-DEMO in zone E2, without drawing its C2."
        Expected: "Placed A3 (CLUSTER-DEMO) on Bench test; A3-C2 not drawn
        (part of A3, in the Device Tree)". The number may be the next free A
        number. A3-C2 is grey under A3 in the Device Tree.
        Note: →

[ ] P6  Ask: "Take G20 off the sheet."
        Expected: refused: "G20 on Bench test: wires end on it (W147 and W154)
        — delete or move those first."
        Note: →

[ ] P7  Save, close and open the project again.
        Expected: everything is as you left it: positions, the wires and
        their IDs, BENCH_GND, and A20-C2 off the sheet.
        Note: →

===========================================================================
R. REAL WORK
===========================================================================

[ ] R1  In your E30 project (after saving it, see Before you start): ask
        Claude Code what you asked last time: "place A2 right of column 6 and
        everything else left of column 5".
        Expected: done in a few changes, with no items or wires deleted and
        the wire IDs and net names kept. How close is the result to what you
        wanted?
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
