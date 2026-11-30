# Phase 11k — Labels and Pins Without a Gender - Hand Test List

Claude Code can now place labels on free spots, line up the labels of wires
running side by side, move a label, line up chosen labels and delete labels;
a wire it deletes takes its labels along. A pin whose gender is not given
(neither on the pin nor on its connector) is drawn as a plain line end and
mates with any pin. Decided in design log §173 (from `Dendrite_MCP_fixes.md`
section 11, the E30 bench test). Not covered: labels you place or move by
hand, which work as before.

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

1. Install the new app: quit Dendrite, open `dist/Dendrite-HELMS-0.1.0.dmg`,
   drag Dendrite HELMS onto Applications and choose **Replace**.
2. Open **Phase 11/testProject/Phase11kDemo.dhelms**, sheet **Labels 11k**:
   - X80 HDR-6-NG (top left), a 6-way header made with its gender not given,
     wired pin for pin to X81 PLUG-6F (top right, female) — wires W154 to
     W159, no labels yet except:
   - one label put there by hand on W154, right against X81's pins;
   - one label on no wire above the wires, showing "?";
   - X82 HDR-4-NG (gender not given) and X83 HDR-4-M (male) at the bottom,
     listed under each other's Mates with, not mated.
3. Tools → Connect Claude Code…: the first two boxes ticked (read, change).
   Start Claude Code in a terminal.

The tests build on each other in order. To start again, close the project
without saving and open the demo again.

===========================================================================
G. PINS WITHOUT A GENDER
===========================================================================

[ ] G1  Look at X80 and X82.
        Expected: their pin stubs are plain thin lines — no half-circle cup,
        no thick bar at the end.
        Note: →

[ ] G2  Look at X81 and X83.
        Expected: as before — X81 has open half-circles (female), X83 short
        thick bars (male).
        Note: →

[ ] G3  Drag X83 face to face onto X82 (turn it with R or flip it first if
        needed).
        Expected: it snaps on; X83's bars meet X82's line ends pin for pin.
        Ctrl+Z (Cmd+Z) takes it back apart.
        Note: →

[ ] G4  Data → Database Editor, HDR-4-NG, Connector page.
        Expected: Gender shows **unspecified** (not "female"). Close without
        saving.
        Note: →

===========================================================================
L. LABELS WITH CLAUDE CODE
===========================================================================

[ ] L1  Ask Claude Code: "Label all wires on the sheet Labels 11k."
        Expected: W155–W159 get a label each, all at the same spot just right
        of X80 and its pin numbers, in one column: the net names start on one
        line and the wire IDs in a second column. No label covers a pin
        number, a connector name or another label. Its answer says
        "(1 had a label already)".
        Note: →

[ ] L2  Look at W154's label (the one you did not ask to move).
        Expected: still where it was, against X81's pins — labels placed by
        hand are not moved unless asked.
        Note: →

[ ] L3  Ask Claude Code: "Relabel the wires on Labels 11k so the labels
        line up."
        Expected: W154's label moves into the column with the other five;
        the answer says "moved 1 label already there".
        Note: →

[ ] L4  Ask Claude Code: "Move the label of W157 to the middle of its wire."
        Expected: W157's label slides along its own wire to about the middle;
        it still shows W157's net. The other labels stay.
        Note: →

[ ] L5  Ask Claude Code: "Line up the label of W157 with the label of W156."
        Expected: W157's label goes back under W156's, in the column.
        Note: →

[ ] L6  Ask Claude Code: "Delete the labels on no wire on Labels 11k."
        Expected: the "?" label above the wires is gone; all six wire labels
        stay.
        Note: →

[ ] L7  Ask Claude Code: "Delete wire W156."
        Expected: the wire and its label are both gone — no "?" left behind.
        The Claude Code Changes panel says "Deleted wire W156 and its label".
        Note: →

[ ] L8  Edit → Undo (the Claude Code step).
        Expected: W156 and its label are both back.
        Note: →

[ ] L9  Delete W158 yourself (click it, Delete).
        Expected: as before — its label stays and shows "?" (deleting by
        hand is unchanged). Undo.
        Note: →

[ ] L10 File → Export PDF… for Labels 11k.
        Expected: the labels and the plain line ends of X80 / X82 look the
        same in the PDF.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
