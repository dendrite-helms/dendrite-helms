# Move to Sheet — Hand Test List

Covers moving items from one logical sheet to another: dragging onto a tab,
a Sheet tree row or another area, the Move to Sheet command, the outlines
and collisions, wires bridged by sheet port pairs, undo, and Claude Code's
move. Design log sections 157 (decided) and 158 (built).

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

Open Phase 11/testProject/SheetMoveDemo.dhelms (project "Sheet Move Demo":
the project of the Phase 10 demos, with one more logical sheet, "Moved
Items", which is empty). Open the sheets "Power & Signals", "Devices 8c-3",
"Mating 8c-2" and "Moved Items" so each has a tab. Undo after each test
unless it says otherwise, and close without saving at the end.

The drag tests (D) matter most: the automatic tests drive the mouse through
the program, but not through macOS itself.

===========================================================================
D. DRAGGING
===========================================================================

[ ] D1  "Power & Signals": select K1 and F1 (Shift+click). Drag them up
        onto the tab "Moved Items" and hold still.
        Expected: the status bar says "Hold to move the selection to Moved
        Items…"; after about half a second that sheet comes to the front,
        K1 and F1 are shown as blue dashed outlines on the cursor, with
        short wire stubs and small port boxes. The mouse button is still
        down.
        Note: →

[ ] D2  Still holding: move into the drawing and release.
        Expected: K1 and F1 are on "Moved Items", selected, arranged as
        they were. The status bar says "Moved F1, K1 from Power & Signals
        to Moved Items — n sheet port pairs added."
        Note: →

[ ] D3  Go back to "Power & Signals" (undo not yet).
        Expected: K1 and F1 are gone; the wires that went to them are as
        they were drawn and end in sheet ports, each showing the zone of
        its partner on "Moved Items" (e.g. "20.B3"). Right-click a port →
        Go to Matching Port: it jumps to the stub on "Moved Items".
        Note: →

[ ] D4  Undo once.
        Expected: K1 and F1 are back on "Power & Signals" exactly where
        they were, the ports are gone on both sheets. The History panel
        showed one step, "Move to Sheet — …".
        Note: →

[ ] D5  Drag X1 out of the drawing, hold it over the tab "Moved Items" for
        a moment, then move away from the tab again without waiting, back
        into the drawing, and release.
        Expected: nothing is carried; X1 is simply moved (or back where it
        was). Undo if it moved.
        Note: →

[ ] D6  Drag X1 onto the row "Moved Items" in the Sheet tree and hold; then
        drop it in the drawing. Also: close the tab "Moved Items" first and
        repeat.
        Expected: as D1–D2 both times; a closed sheet is opened.
        Note: →

[ ] D7  View → Sheet Layout → Left | Right, "Power & Signals" left, "Moved
        Items" right. Drag X2 from the left drawing straight into the right
        one and release.
        Expected: the outlines appear as soon as the cursor is over the
        right drawing, and X2 lands there. Back to One Sheet afterwards.
        Note: →

[ ] D8  Drag X1 onto the tab of a harness sheet (e.g. "Engine Harness").
        Expected: the status bar says it is a harness sheet and items move
        between logical sheets only; nothing is carried.
        Note: →

===========================================================================
C. THE COMMAND, COLLISIONS, CANCELLING
===========================================================================

[ ] C1  "Power & Signals": right-click A1 → Move to Sheet ▸ Moved Items.
        Expected: the submenu lists the other logical sheets only. "Moved
        Items" opens with A1's outline on the cursor (no button held). A
        click puts it down.
        Note: →

[ ] C2  Leave A1 on "Moved Items". On "Power & Signals" select X1, Edit →
        Move Selection to Sheet ▸ Moved Items, and move the outline onto A1.
        Expected: the outline turns red. Click: nothing is moved, the
        status bar says "Not moved: X1 would lie on A1 — everything stays
        on its sheet", and X1 is still on "Power & Signals".
        Note: →

[ ] C3  Again for X1; move the outline partly outside the sheet's frame.
        Expected: red; a click cancels with "… would be outside the
        sheet's frame".
        Note: →

[ ] C4  Again for X1; press Esc. Again; right-click.
        Expected: both cancel ("Move cancelled — everything stays on its
        sheet"). While carrying, the wheel still zooms and the middle
        button pans.
        Note: →

===========================================================================
B. WHAT GOES ALONG, WHAT IS BRIDGED
===========================================================================

[ ] B1  "Devices 8c-3": select only A10-X1 (the connector on A10's border)
        and move it to "Moved Items".
        Expected: all of A10 goes: the device, its built-in and fitted
        connectors, both cables with their markers, and the mated X60 and
        X61. The status bar names who went along. The wires to X62 and X63
        stay on "Devices 8c-3" and end in ports named after the pins
        ("X60.1" …).
        Note: →

[ ] B2  After B1: Project Navigator → Wire List.
        Expected: the wires between X60 / X62 and X61 / X63 have the same
        ID, From, To, wire type and net as before the move (compare after
        undo). Undo.
        Note: →

[ ] B3  "Mating 8c-2": select one connector of a mated pair and move it.
        Expected: its counterpart goes along, still mated on the new sheet.
        Undo.
        Note: →

[ ] B4  "Power & Signals": select two connectors that are wired to each
        other and move both.
        Expected: the wires between them move whole, with their shape and
        any net labels on them; no ports for those wires. Undo.
        Note: →

[ ] B5  "Power & Signals": click a wire between two connectors (only the
        wire), right-click → Move to Sheet ▸ Moved Items.
        Expected: nothing is carried; the status bar says "Not moved: W…
        stays: it is connected to … and …".
        Note: →

===========================================================================
U. AFTERWARDS
===========================================================================

[ ] U1  After any move with ports: Tools → run the rule check.
        Expected: no new kind of finding because of the move. Findings of
        the moved items are listed under the new sheet; a finding about a
        bridged wire can be listed on both sheets it is drawn on.
        Note: →

[ ] U2  After a move: on the new sheet, drag the moved item a little.
        Expected: an ordinary move; the stub follows its pin. Nothing is
        stuck from the earlier drag.
        Note: →

[ ] U3  Move something, save, close, open the file again.
        Expected: both sheets as you left them. (Use a copy of the demo for
        this one.)
        Note: →

===========================================================================
A. CLAUDE CODE
===========================================================================

[ ] A1  Ask: "Move K1 and F1 to the sheet Moved Items."
        Expected: one change set; the Changes panel line reads "Moved F1,
        K1 from Power & Signals to Moved Items — n sheet port pairs added."
        They are placed in free space, on nothing. Undo takes it back as
        one step.
        Note: →

[ ] A2  Ask: "Move X1 to the sheet Engine Harness."
        Expected: refused — a harness sheet; nothing changed.
        Note: →
