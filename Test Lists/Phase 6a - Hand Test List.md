# Phase 6a — Hand Test List

Covers everything built from the start of Phase 6 up to 2026-10-08:
harness sheets, segments, wire lengths, and the fixes that followed
(design log sections 54–60).

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

Put one of these in the brackets in front of each test:

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write anything you noticed after the arrow on the "Note:" line, e.g.

    [!] E3  Double-click S3 ...
            Note: → dialog opened but the length did not update

Each test has an ID (A1, B2, ...). Mention the ID when reporting back,
e.g. "E3 failed", so it's clear which test you mean.

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Test project: Phase 6/testProject/Phase6Demo.dhelms

It contains:
  - "Power & Signals" and "Lighting" — logical sheets (as in Phase 5)
  - "Engine Harness" — harness sheet, A3, NOT to scale
        A1 (ECU, device reference) —S1 600 mm— BP1 —S2 350 mm— X1
                                               BP1 —S3 (no length)— X7
        The wires A1:3→X1:1 and A1:4→X1:2 come out at 950 mm.
  - "Body Harness" — harness sheet, 1:1 scale on the 2 m harness table,
    scale check ON
        X2 —S1 500 mm— BP1 —S2 1000 mm— X3
        S1 is drawn 500 mm (green), S2 is drawn only 800 mm (red).
        Both X2→X3 wires come out at 1500 mm.
  - "Dashboard Harness" has NO harness sheet yet (used in section B).

Tip: for a fresh demo, run in the project folder
    venv/bin/python scripts/build_demo_project.py "Phase 6/testProject/Fresh.dhelms"
(It writes a new file and will not replace an existing one unless you add
--overwrite, so Phase6Demo.dhelms with your test changes stays as it is.)


===========================================================================
A. OPENING HARNESS SHEETS
===========================================================================

[ ] A1  Open the demo, click the "Engine Harness" sheet.
        Expected: boxes X1, X7; a dashed grey box "A1 ECU-GENERIC (ref)";
        a black dot BP1; segment labels "S1 600 mm", "S2 350 mm";
        S3 dashed amber, labelled "S3 length not set".
        Note: →

[ ] A2  Look at the status bar at the bottom left.
        Expected: "... Engine Harness, not to scale".
        Note: →

[ ] A3  Open "Body Harness".
        Expected: status bar says "1:1"; S1 green, S2 red.
        (Zoom in, the 1:1 sheet is 2 m wide so text is small.)
        Note: →

[ ] A4  On a harness sheet, open the Draw menu.
        Expected: Wire, Net Label, Sheet Port, Wire Type and Place Component
        are greyed out; Harness Segment, Breakout Point and
        Place Connector / Device Reference are available.
        On a logical sheet it's the other way round.
        Note: →

[ ] A5  On a harness sheet, press W, L and T.
        Expected: nothing happens (no wire/label/wire-type tool starts).
        Note: →


===========================================================================
B. CREATING A HARNESS SHEET
===========================================================================

[ ] B1  Sheet → New Sheet…, choose "Harness".
        Expected: a "Harness" dropdown appears, offering only
        "Dashboard Harness" and "New harness…" (Engine and Body already
        have sheets).
        Note: →

[ ] B2  In the same dialog, open the page size list.
        Expected: A4, A3, A2, A1 marked "not to scale"; harness table
        sizes and Custom… marked "1:1". A0 and US sizes are not offered.
        The grey line under it says "Not to scale…" or "Drawn at 1:1…"
        depending on the choice.
        Note: →

[ ] B3  Create it: Dashboard Harness, A3. Then open the Device Tree.
        Expected: under Dashboard Harness, X4, X5, X6 now have a BLUE dot
        (in a harness with a sheet, but not on it yet).
        Note: →

[ ] B4  New Sheet → Harness → "New harness…" → OK → type a name.
        Expected: the harness is created and the sheet is bound to it;
        it appears under Harnesses in the Device Tree.
        Note: →


===========================================================================
C. PLACING CONNECTORS AND DEVICE REFERENCES
===========================================================================

[ ] C1  On the new Dashboard Harness sheet press I (or P).
        Expected: a list with X4, X5, X6. Pick one, click on the sheet.
        It is dropped there, on the grid.
        Note: →

[ ] C2  Place the remaining two the same way. Check the Device Tree.
        Expected: their dots turn GREEN.
        Note: →

[ ] C3  Press I again when all are placed.
        Expected: a message that every connector is already on the sheet.
        Note: →

[ ] C4  Device Tree → right-click a connector of THIS harness that is not
        on the sheet yet → "Place on current sheet".
        Expected: goes straight to placing it (no list), click to drop.
        Note: →

[ ] C5  Try to place a connector from another harness: Device Tree →
        right-click e.g. X1 (Engine Harness) → "Place on current sheet"
        while on the Dashboard sheet, then click on the sheet.
        Expected: nothing is placed; the status bar says "X1 belongs to
        Engine Harness. A connector can only be in one harness."
        Note: →

[ ] C6  From the Database Editor, try "Place on Sheet" for any component
        while a harness sheet is open.
        Expected: a message saying harness sheets show connectors already
        placed on logical sheets.
        Note: →

[ ] C7  Right-click a connector box → "Remove from Harness Sheet".
        Expected: it disappears from the sheet (and its segments with it);
        in the Device Tree it stays in the harness, dot turns blue.
        Note: →


===========================================================================
D. DRAWING SEGMENTS AND BREAKOUT POINTS
===========================================================================

[ ] D1  Press S. Click a connector, then another connector.
        Expected: a dashed amber segment "S1 length not set" between them.
        The bottom-right indicator shows "SEGMENT (...)".
        Note: →

[ ] D2  Still in the tool, click empty canvas, then another connector.
        Expected: a breakout point (BP…) is created where you clicked and
        the chain continues from it.
        Note: →

[ ] D3  Press Escape once, then click a node.
        Expected: first Escape only ends the chain (still in SEGMENT mode);
        the click starts a new chain. A second Escape leaves the tool.
        Note: →

[ ] D4  Press S, click in the MIDDLE of an existing segment, then on a
        connector.
        Expected: the segment is split by a new breakout point; the branch
        goes from there. Both parts of the split segment have no length.
        Note: →

[ ] D5  Press B and click on empty canvas, then on a segment.
        Expected: empty canvas → a loose breakout point; on a segment →
        the segment is split. Status bar says which segment was split.
        Note: →

[ ] D6  Try to draw a second segment between two nodes already joined.
        Expected: refused, status bar says they are already joined.
        Note: →

[ ] D7  Drag a connector box or breakout point.
        Expected: it snaps to the grid; its segments follow while dragging.
        Close and reopen the sheet: the position is kept.
        Note: →

[ ] D8  Select a segment, press Delete.
        Expected: the segment is removed.
        Note: →

[ ] D9  Delete a breakout point that has exactly TWO segments.
        Expected: the two segments merge back into one. If both had a
        length, the merged one has the sum.
        Note: →

[ ] D10 Check breakout labels (BP1, BP2…).
        Expected: placed beside the dot, not on top of a segment line.
        Note: →


===========================================================================
E. SEGMENT LENGTHS AND WIRE LENGTHS (not-to-scale sheet: Engine Harness)
===========================================================================

[ ] E1  Hover over S1.
        Expected: tooltip "S1: 600 mm", the number of wires routed through
        and each wire (net, from → to).
        Note: →

[ ] E2  Click S1 once (select it).
        Expected: the same wire information appears in the status bar.
        Note: →

[ ] E3  Double-click S3, type 400, OK.
        Expected: S3 turns solid, label "S3 400 mm". No "adjust the
        drawing" choice in the dialog (this sheet is not to scale) and
        nothing on the drawing moves.
        Note: →

[ ] E4  Double-click S3 again, clear the field, OK.
        Expected: back to dashed amber "length not set".
        Note: →

[ ] E5  Type an invalid length (e.g. "abc" or 0).
        Expected: a red message in the dialog, nothing saved.
        Note: →

[ ] E6  Right-click a segment.
        Expected: Set Length…, Clear Length, Delete Segment
        (Use Drawn Length only appears on 1:1 sheets).
        Note: →

[ ] E7  Compare line thickness: S1 and S2 (2 wires) vs S3 (no wires).
        Expected: segments carrying more wires are drawn thicker.
        Note: →


===========================================================================
F. 1:1 SHEETS — SCALE CHECK AND LENGTH MOVES THE DRAWING (Body Harness)
===========================================================================

[ ] F1  View → Scale Check (1:1 harness sheets): untick it.
        Expected: S1 and S2 turn normal dark grey. Tick it again: green/red
        come back. Switch sheets and come back: the setting is remembered.
        On a not-to-scale sheet this menu item is greyed out.
        Note: →

[ ] F2  Hover S2.
        Expected: tooltip shows "1000 mm (drawn 800.0 mm)".
        Note: →

[ ] F3  Double-click S2.
        Expected: the dialog shows the drawn length and three choices:
        "Move X3" (selected), "Move BP1 and the 1 node beyond it",
        "Keep the drawing as it is".
        Note: →

[ ] F4  Keep "Move X3", OK.
        Expected: X3 moves outwards along the segment until S2 is drawn
        1000 mm; S2 turns green; X2 and BP1 do not move.
        Note: →

[ ] F5  Double-click S1, type 700, choose "Move BP1 and the … nodes beyond
        it", OK.
        Expected: BP1 AND X3 move together (the branch keeps its shape);
        X2 stays where it is; S1 is green.
        Note: →

[ ] F6  Double-click a segment, type a new length, choose "Keep the drawing
        as it is".
        Expected: only the number changes; the segment turns red.
        Note: →

[ ] F7  Right-click a red segment → "Use Drawn Length (n mm)".
        Expected: the length becomes the drawn length, segment turns green.
        Note: →

[ ] F8  Drag a connector so its segment matches the typed length.
        Expected: with Scale Check on, the colour updates after you let go.
        Note: →


===========================================================================
G. WIRE LENGTHS IN THE NAVIGATOR, WIRE PROPERTIES AND DEVICE TREE
===========================================================================

[ ] G1  Open the Project Navigator (Ctrl+Shift+P) → Nets.
        Expected: a "Length" column. A1:3 → X1:1 and A1:4 → X1:2 show
        950 mm; X2:1 → X3:1 and X2:1 → X3:2 show 1500 mm (or the new
        value after section F).
        Note: →

[ ] G2  In the Nets list, hover a length that says "length incomplete" or
        "not routed" (e.g. clear S1 on Engine Harness first).
        Expected: amber text; tooltip names the segment(s) without a
        length or the reason it is not routed.
        Note: →

[ ] G3  Open Wire Properties of A1:3 → X1:1 (right-click it in the Device
        Tree → Wire Properties…).
        Expected: a "Length" line, e.g. "950 mm (S1 + S2)".
        Note: →

[ ] G4  Device Tree, wires under Engine Harness.
        Expected: each wire row ends with its length.
        Note: →

[ ] G5  Change a segment length on a harness sheet with the Navigator open.
        Expected: the Length column updates.
        Note: →

[ ] G6  File → Project Settings…: set Wire type enforcement to Strict, OK.
        (X2:1 → X3:2 on Body Harness has no wire type.)
        Expected: Body Harness wire lengths show "blocked (Strict)" in the
        Navigator's Length column. Set it back to Warn: the lengths return.
        Note: →


===========================================================================
H. DESIGN RULE CHECK ON HARNESS SHEETS
===========================================================================

[ ] H1  On Engine Harness: Sheet → Run Design Rule Check.
        Expected: a warning that S3 has no length.
        Note: →

[ ] H2  Remove X1 from the sheet (right-click → Remove), run DRC again.
        Expected: warnings that connector X1 is in the harness but not on
        its sheet, and that its wires are not routed.
        Note: →

[ ] H3  Draw a segment that closes a loop (e.g. X1 directly to X7 while
        both are connected through BP1), run DRC.
        Expected: a warning that the segment closes a loop.
        Note: →


===========================================================================
I. NAVIGATION — DEVICE TREE ↔ SHEET  (design log §56)
===========================================================================

[ ] I1  On Engine Harness, double-click X1 in the Device Tree.
        Expected: X1's box on the HARNESS sheet is selected and centred —
        you stay on the harness sheet.
        Note: →

[ ] I2  On Engine Harness, double-click a component that is not on this
        sheet (e.g. K1).
        Expected: jumps to the logical sheet where it is placed.
        Note: →

[ ] I3  On a logical sheet, double-click a component placed on that sheet.
        Expected: it is selected and centred there (no sheet change).
        Note: →

[ ] I4  On Engine Harness, double-click the wire A1:3 → X1:1 in the
        Device Tree.
        Expected: S1 and S2 are selected on the harness sheet; status bar:
        "Wire runs through S1 + S2 — 950 mm".
        Note: →

[ ] I5  On a logical sheet, double-click a wire in the Device Tree.
        Expected: opens its sheet and Wire Properties (as before).
        Note: →

[ ] I6  On Engine Harness, Command+click S1.
        Expected: both wires through S1 are highlighted (yellow) in the
        Device Tree; status bar "S1: 2 wires routed through".
        Note: →

[ ] I7  On Body Harness, Command+click S1.
        Expected: only the typed wire is highlighted; status bar adds that
        1 wire without a wire type is not listed in the Device Tree.
        Note: →

[ ] I8  Command+click a connector box on a harness sheet.
        Expected: highlights that connector in the Device Tree.
        Note: →


[ ] I9  Device Tree, under Engine Harness: look below X1.
        Expected: a child row "↳ Engine Harness (harness sheet)" — the
        placement of X1 on the harness sheet. Same for X7, X2, X3, and
        "↳ Engine Harness (harness sheet)" under A1 in Engine Bay.
        Note: →

[ ] I10 Double-click that child row while on a logical sheet.
        Expected: the harness sheet opens with X1's box selected and centred.
        Note: →

[ ] I11 Command+click X1's box on the harness sheet, then Command+click X1
        on the logical sheet.
        Expected: first the CHILD row is highlighted, then the main X1 row.
        Note: →


[ ] I12 On Engine Harness, Device Tree → right-click the wire A1:3 → X1:1
        → Wire Properties….
        Expected: you STAY on the harness sheet; S1 and S2 are selected and
        the Wire Properties dialog opens. (On a logical sheet it still jumps
        to the wire's sheet, as before.)
        Note: →


[ ] I13 Command+click a segment (wires turn yellow in the Device Tree), then
        click any other row in the Device Tree.
        Expected: the yellow highlight disappears. Same when you click
        normally on the sheet instead.
        Note: →


[ ] I14 On a logical sheet, Command+click a wire that has a wire type.
        Expected: its row is highlighted (yellow) in the Device Tree. On a
        wire without a type, the status bar says it has no wire type yet and
        is therefore not listed.
        Note: →


===========================================================================
J. PANNING WITH THE LEFT MOUSE BUTTON  (design log §57)
===========================================================================

[ ] J1  Zoom in with the scroll wheel, then left-drag on empty canvas.
        Expected: the sheet moves with the mouse (closed-hand cursor).
        Note: →

[ ] J2  Left-drag starting ON a wire (logical) or a segment (harness).
        Expected: the sheet pans; the wire/segment does not move.
        Note: →

[ ] J3  Left-drag a component / connector box / label.
        Expected: the item moves, the sheet does not pan.
        Note: →

[ ] J4  Single click on empty canvas while something is selected.
        Expected: the selection is cleared (no pan).
        Note: →

[ ] J5  In the Wire tool (W) or Segment tool (S), left-drag.
        Expected: no panning — the tool uses the click. Middle-mouse drag
        and Space+drag still pan.
        Note: →


===========================================================================
K. GRID SETTINGS AND SNAPPING  (design log §59–60)
===========================================================================

[ ] K1  Sheet → Grid Settings….
        Expected: "Project defaults" (2 mm / 0.5 mm) and "This sheet —
        <name>" with "Use the project defaults" ticked and its fields greyed
        out. A sheet name with "&" (Power & Signals) shows the "&".
        Note: →

[ ] K2  Change the project defaults (e.g. 5 mm / 1 mm), OK.
        Expected: the grid on the open sheet changes immediately; other
        sheets without their own values use it too.
        Note: →

[ ] K3  Untick "Use the project defaults" and give this sheet 10 mm / 5 mm.
        Expected: only this sheet changes; reopen the dialog — the values
        are kept. Tick it again to go back.
        Note: →

[ ] K4  On a logical sheet, drag a connector around.
        Expected: it jumps in grid steps; its pins sit on the snap grid.
        Note: →

[ ] K5  Set snap grid = visible grid (e.g. 2 mm / 2 mm), drag a connector.
        Expected: its pins sit exactly on the drawn grid lines.
        Note: →

[ ] K6  Rotate (R) / flip (X, Y) a connector with a 2 mm snap grid.
        Expected: pins stay on the grid lines; attached wires follow.
        Note: →

[ ] K7  Drag a plug close to its mating counterpart (e.g. in
        Phase 5/testProject/MatingTest.dhelms).
        Expected: mating snap still works ("X… mated with X…").
        Note: →


[ ] K8  Sheet → Grid Settings…: untick "same as snap grid" next to "Wire
        snap grid" (project defaults) and set it to e.g. 5 mm; snap grid 0.5.
        Expected: drawing a wire, its corner points jump in 5 mm steps,
        while dragging a component still snaps to 0.5 mm. The status bar
        shows "… snap 0.5 mm, wires 5 mm". Pins and loose wire ends still
        attract the wire.
        Note: →

[ ] K9  Give one sheet its own grid (untick "Use the project defaults") and
        its own wire snap grid; reopen the dialog and the sheet.
        Expected: the values are kept; other sheets keep the project's.
        Note: →


===========================================================================
L. DARK MODE READABILITY  (design log §55)
===========================================================================

[ ] L1  Device Tree in dark mode.
        Expected: all names readable (light text on dark background).
        Note: →

[ ] L2  Start any tool (W, S, B…).
        Expected: the indicator bottom right is white text on dark blue,
        readable.
        Note: →

[ ] L3  Command+click a component on a sheet.
        Expected: the Device Tree highlight is yellow with black text,
        readable; it goes back to normal when you highlight something else.
        Note: →


===========================================================================
M. QUICK REGRESSION — LOGICAL SHEETS STILL WORK
===========================================================================

[ ] M1  Draw a wire between two connector pins on a logical sheet.
        Note: →

[ ] M1b Press W, click a pin, click two or three points on empty canvas,
        moving the mouse in between.
        Expected: the dotted path stays visible up to every point you
        clicked, plus a dotted line to the cursor; you keep drawing the same
        wire. Double-click (or click a pin) finishes it as one wire.
        Note: →

[ ] M1c Press W, click a pin, then HOLD Shift and move the mouse.
        Expected: the leg to the cursor is one straight dotted line to the
        nearest grid point (wire snap grid), at any angle, with
        "angle° · length mm" by the cursor (e.g. a 2×4 mm diagonal shows
        26.6°). Shift-click places it; release Shift and the next leg is
        right-angled again. HOLD Shift + Option instead: the angle moves in
        5° steps. Tab still flips the corner direction; Shift does not.
        Note: →

[ ] M1c2 Set the wire snap grid equal to the visible grid (e.g. 2 mm), start
        a wire on a grid corner, hold Shift and draw diagonals across a 2×2,
        a 2×4 and a 4×4 mm rectangle.
        Expected: each leg ends exactly on the rectangle's corner. With
        Shift + Option (5° steps) a 45° leg ends on a corner and other
        angles end exactly on a grid line.
        Note: →

[ ] M1d Shift-click near a component pin.
        Expected: the wire ends exactly on the pin (pin wins over the angle).
        Then move that component: the angled leg stretches to follow, no
        extra corner appears.
        Note: →

[ ] M1e Draw a wire from a pin to empty canvas (a loose end). Press W and
        move near that loose end.
        Expected: an orange square marks the end; clicking starts there and
        the new part continues the SAME wire. Clicking a loose end while
        drawing finishes the wire there and joins the two.
        Note: →

[ ] M1f View → Snap to Wire Ends: untick it.
        Expected: no orange square, the cursor snaps to the grid; a wire
        ending near (not on) a loose end stays a separate wire. The setting
        is remembered after restarting the app. Tick it again.
        Note: →

[ ] M1g Draw a wire with several corners between two connector pins and
        give it a wire type. Click ONE straight part of it (a "leg").
        Expected: only that leg turns orange. Press Delete: only that leg
        goes. A middle leg splits the wire into two (both keep the wire
        type); an end leg makes the wire shorter (that end becomes loose).
        Note: →

[ ] M1h Redraw the gap: W, start on one loose end (orange square), click the
        other loose end.
        Expected: one wire again, from pin to pin, still with its wire type.
        Note: →

[ ] M1i Right-click a wire.
        Expected: "Wire Properties…", "Delete This Leg", "Delete Wire" — the
        last removes the whole wire.
        Note: →

[ ] M1j Draw a wire, then a second wire running along part of the first
        (on top of it). Click the first wire (or hover it).
        Expected: it is highlighted along its WHOLE length, including where
        the other wire lies on top of it.
        Note: →

[ ] M2  Apply a wire type with T, open Wire Properties by double-click.
        Note: →

[ ] M3  Move a connector with wires attached — the wires follow.
        Note: →

[ ] M4  Save, close and reopen the project — everything is still there.
        Note: →


===========================================================================
N. SAVING AND DOUBLE-CLICK ON WIRES  (design log §73)
===========================================================================

[ ] N1  Double-click a wire with several legs.
        Expected: the WHOLE wire turns orange (no dialog). Delete removes
        the whole wire. Wire Properties: right-click → Wire Properties…, or
        Edit → Wire Properties….
        Note: →

[ ] N2  Make a change (e.g. move a component). Look at the window title /
        the red close button.
        Expected: it shows unsaved changes (a dot in the close button on
        macOS); after File → Save (Cmd+S) the mark disappears.
        Note: →

[ ] N3  Make a change, then File → Close Project → "Don't Save". Reopen.
        Expected: the change is NOT there; the file is as last saved.
        Note: →

[ ] N4  Make a change, quit the app (Cmd+Q) → Cancel.
        Expected: the app stays open with the project and your change.
        Note: →

[ ] N5  Make a change, Close Project → Save. Reopen.
        Expected: the change is there.
        Note: →

[ ] N6  Open a project, change nothing, close it.
        Expected: no question asked.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------
Anything else you noticed (looks, speed, wording, ideas):

→
