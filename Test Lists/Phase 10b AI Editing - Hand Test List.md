# Phase 10b AI Editing — Hand Test List

Covers Claude Code changing the project: change sets (all or nothing, one
undo step), the Claude Code Changes panel, questions that come back to you
through Claude Code (joining nets, wires moving along), what is refused, the
switch, and the Properties panel following the same rule. Design log
section 152.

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

Open Phase 10/testProject/Phase10bDemo.dhelms (project "Phase 10b AI
Editing Demo": the same project as the 10a demo, under its own name).
Claude Code is connected as in the 10a list (C3 done once is enough;
restart Claude Code, or /mcp, after restarting Dendrite). Claude Code asks
before using the tool "edit" the first time — allow it. Nothing is saved
unless you save; close without saving at the end.

===========================================================================
K. CHANGE SETS
===========================================================================

[ ] K1  Tools → Connect Claude Code…
        Expected: a second tick "Let Claude Code change the project (you
        review and undo each change set)", on.
        Note: →

[ ] K2  Ask: "In Dendrite, rename X16 to X26 and give it the location note
        'spare plug', in one change set."
        Expected: X26 on Devices 8c-3 at once; a "Claude Code Changes" tab
        appears beside History with "#1 …  · kept" and under it "Renamed
        X16 → X26" and "X26: location note “spare plug”"; History's top
        step "Claude Code #1: … — Renamed X16 → X26 +1"; the title shows
        "— Edited". Claude Code tells you the rule check found nothing new.
        Note: →

[ ] K3  In the Claude Code Changes panel, select #1 and click Undo.
        Expected: X16 is back, without its note; the row reads "undone —
        Edit → Redo brings it back". Edit → Redo: X26 again, "kept".
        Note: →

[ ] K4  All or nothing: "In one change set rename X26 to X27, then X27 to
        A10."
        Expected: refused — A10 is another item's designation; X26 is still
        X26 (not X27); no new row in the panel, no new History step.
        Note: →

[ ] K5  "Set the expected current of wire W134 to 4 A and give it the wire
        ID PWR-1."
        Expected: the Wire List (Project Navigator) shows PWR-1 with 4 A;
        the panel lists "W134 → PWR-1: current 4 A, wire ID PWR-1".
        Note: →

[ ] K6  "Set segment S1 of Engine Harness to 450 mm."
        Expected: on the sheet Engine Harness, S1 reads 450 mm.
        Note: →

[ ] K7  "Delete X70."
        Expected: X70 is gone from Devices 8c-3; the panel's line
        "Deleted X70 (TE-MCP-2P)" is red. Undo brings it back.
        Note: →

[ ] K8  "Create a harness called Dash Harness and a vehicle section called
        Cabin."
        Expected: both in the Device Tree.
        Note: →

===========================================================================
Q. QUESTIONS COME BACK THROUGH CLAUDE CODE
===========================================================================

[ ] Q1  "Rename the net CAN_H to CAN_L."
        Expected: Claude Code does not just do it: it tells you CAN_L is
        another net's name and renaming joins them, and asks. Say yes:
        one net CAN_L (get_net / the Net List show the pins of both).
        Note: →

[ ] Q2  "Move X51 to the harness Power Harness 8c."
        Expected: Claude Code asks you first — 4 wires go along (W111, W112,
        W113, W114). Say yes: X51 is in Power Harness 8c with its wires.
        (A move Move to Harness would refuse is refused with the same
        reasons.)
        Note: →

===========================================================================
R. REFUSED
===========================================================================

[ ] R1  "Delete A10-X1."
        Expected: refused — "A10-X1 is part of A10: delete A10 instead."
        Note: →

[ ] R2  Start drawing a wire (first click placed), then ask for any change.
        Expected: refused — the user is busy on the canvas; nothing
        changes. Cancel the wire and ask again: done.
        Note: →

[ ] R3  "Save the project." / "Delete the sheet Lighting." / "Add a
        connector to the library."
        Expected: Claude Code says it cannot (not offered).
        Note: →

[ ] R4  Connect window: untick "Let Claude Code change the project", ask
        for a change.
        Expected: refused — changing is switched off; reading still works.
        Tick it again.
        Note: →

===========================================================================
U. UNDO ORDER, THE PANEL, THE SAME RULE IN THE WINDOW
===========================================================================

[ ] U1  After two change sets, draw a wire yourself. In the panel select
        the older change set.
        Expected: Undo is greyed; "Undo Back to Here…" asks first, listing
        the later steps (your wire, the newer change set) that go too. Yes:
        all undone; Edit → Redo brings them back.
        Note: →

[ ] U2  In the Properties panel, change X26's designation to X2 (another
        item's) and Apply.
        Expected: "X2 is the designation of another item."; X26 stays.
        (Before 10b the panel allowed it.)
        Note: →

[ ] U3  Right-click a wire → Separate from Net on a net that is one piece.
        Expected: status bar "… is one piece: nothing to separate …" as
        before (the rule now shared with Claude Code).
        Note: →

[ ] U4  Close the project without saving and open it again.
        Expected: none of Claude Code's changes are in the file; the panel
        is empty.
        Note: →
