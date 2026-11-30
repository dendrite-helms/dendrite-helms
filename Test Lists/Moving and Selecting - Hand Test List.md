# Moving and Selecting — Hand Test List (logical sheets)

Covers Shift+click / Shift+drag selection, moving several items with wires
following live, arrow-key nudging, dragging a wire leg, click-again cycling,
and the rule for wires on top of each other. Design log section 96.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting.

Test project: Phase 7/testProject/Phase7aDemo.dhelms, sheet "Power & Signals"
(or any logical sheet with connectors and wires). Nothing here changes the
file format.


===========================================================================
S. SELECTING
===========================================================================

[ ] S1  Shift+click X1, then X2, then K1.
        Expected: all three selected. Shift+click X2 again: only X2 drops out.
        Note: →

[ ] S2  Shift+drag on empty canvas around two components and a label.
        Expected: a dashed blue box; on release what lies fully inside is
        added to the selection (status bar: "n items added…").
        Note: →

[ ] S3  A plain click on a component; a plain drag on empty canvas; Esc.
        Expected: as before — selects one, pans, clears.
        Note: →


===========================================================================
M. MOVING
===========================================================================

[ ] M1  Select X1 and X2 (Shift+click) and drag one of them.
        Expected: both move; the wires between them move along keeping their
        shape, live while you drag; wires to other components stretch at
        their moved end.
        Note: →

[ ] M2  Look at the labels on those wires during and after M1.
        Expected: on wires moving whole they move along; on stretched wires
        they stay on the wire.
        Note: →

[ ] M3  Select a component and press the arrow keys.
        Expected: it moves one grid step per press; its wires follow.
        Note: →

[ ] M4  Select a wire (Shift+click it) together with a component and drag
        the component.
        Expected: the selected wire moves along whole.
        Note: →

[ ] M5  A T-junction: select the wire it sits in the middle of (whole wire,
        double-click) and nudge it with the arrow keys.
        Expected: the junction dot moves with it; the wire ending at the
        junction follows; the nets stay joined.
        Note: →

[ ] M6  Select two mated connectors and move them; then move one alone.
        Expected: together they move as a pair; alone it snaps / unsnaps as
        before.
        Note: →

[ ] M7  Save, close, reopen.
        Expected: everything where you left it.
        Note: →


===========================================================================
L. DRAGGING A WIRE LEG
===========================================================================

[ ] L1  Click a leg in the middle of a wire (it turns orange), then press
        on that same leg and drag.
        Expected: the leg moves sideways (on the wire grid), the legs next to
        it stretch; release stores it.
        Note: →

[ ] L2  Do the same with a straight wire from pin to pin.
        Expected: the ends stay on their pins; a short stub and a jog appear
        at each end.
        Note: →

[ ] L2a Draw a wire with an angled leg (hold Shift), select that leg and
        drag it.
        Expected: it follows the mouse in grid steps, keeping its angle.
        Between two horizontal legs: dragging left / right slides the corners
        along them; dragging up / down grows vertical legs from the ends of
        the horizontal legs. A leg from a pin keeps the pin with a short stub.
        Note: →

[ ] L3  Drag on a wire that is NOT selected.
        Expected: the sheet pans (as before).
        Note: →


===========================================================================
R. WIRES ON TOP OF EACH OTHER
===========================================================================

[ ] R1  Draw a wire X?:1 → Y?:1. Then try to draw a second wire from another
        pin straight along it.
        Expected: the click that would put it on top is refused; status bar:
        "Not drawn there: it would lie on top of W… which does not start at
        the same pin…". You can click another route.
        Note: →

[ ] R2  Draw a second wire from the SAME start pin along the first one, then
        off to a different pin.
        Expected: allowed (the line splits).
        Note: →

[ ] R3  Try to finish such a wire on the SAME end pin as the first one.
        Expected: refused (one unsplit line would be two wires).
        Note: →

[ ] R4  Move a component so one of its stretched wires ends up on top of
        another wire.
        Expected: not undone; both wires turn red; the status bar names them;
        Sheet → Run DRC lists WIRE_OVERLAP.
        Note: →

[ ] R5  Where the two lie on top of each other: click, then click again on
        the same spot.
        Expected: the second click selects the other wire (status bar:
        "W…, leg … (2 of 2 here)"); hover there: the tooltip names both.
        Then drag its leg away: both turn back to normal.
        Note: →

[ ] R6  Draw two wires between the same two pins on separate routes; run DRC.
        Expected: a WIRE_DUPLICATE warning.
        Note: →


[ ] R7  Two wires from the same pin running together (R2), give both a wire
        type, put a net label on the stretch they share.
        Expected: the label shows the net name once and both wires:
        "NAME  W001 · 1.0mm²-RD, W004 · 0.5mm²-BK". Move the label past the
        point where they split: only the wire still running there is shown.
        A wire just crossing at the label's point is not listed.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

→
