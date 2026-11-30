# Harness Moves — Hand Test List

Covers moving items to another harness under the strict rules, several
items in Properties, Move to Harness and dragging in the Device Tree,
Split Wire Here, Split Wires Along a Line, Rename / Delete Harness and
Move Everything. Design log sections 134 (decisions) and 135 (built).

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

Phase 8/testProject/Phase8aDemo.dhelms, or your own project with X14 / X15
and Test Harness. Close without saving if you want to repeat a test.


===========================================================================
M. THE RULES
===========================================================================

[ ] M1  Select one connector whose wires run to connectors of its harness
        → Properties → Assigned to: another harness → Apply.
        Expected: refused, "Not moved to …", listing each wire
        ("W007 (X14:2 → X3:1) runs to X3 in Body Harness") and the way out.
        Nothing changes.
        Note: →

[ ] M2  Put that connector on its harness sheet, then try again.
        Expected: also listed: "X14 on '<harness sheet>'" — delete it there
        first. Its drawings on logical sheets do not count.
        Note: →

[ ] M3  Select it together with every connector its wires run to (Cmd /
        Shift-click on the sheet or in the Device Tree) → Assigned to → the
        other harness → Apply.
        Expected: a question listing the wires going along; OK moves them
        all; the Device Tree shows them under the new harness, the wires
        too.
        Note: →

[ ] M4  A wire from a moving connector to a device, and one to a connector
        already in the target harness.
        Expected: neither refuses the move.
        Note: →

[ ] M5  A moved wire that was in a loom, and one with an ID you gave it that
        a wire of the target harness has too.
        Expected: the question says the loom is left and the ID falls back
        to W0xx; afterwards it is so.
        Note: →


===========================================================================
S. SPLITTING WIRES
===========================================================================

[ ] S1  Right-click a straight wire (e.g. X10 → SP1) → Split Wire Here.
        Expected: a small gap where you clicked; two wires, the same net
        name (if it has a real one) and wire type; the second piece has a
        new wire ID.
        Note: →

[ ] S2  Draw → Split Wires Along a Line (or K). Drag a line across the
        bundle of wires leaving a connector.
        Expected: a dashed red line while dragging; every wire it crosses is
        split there; the status bar says how many. Esc leaves the tool.
        Note: →

[ ] S3  After S2, move the connector (with M3's way).
        Expected: allowed — its wires now end loose; the pieces left behind
        stay in the old harness with the same net names, ready for an
        interface connector.
        Note: →


===========================================================================
P. SEVERAL ITEMS AND THE DEVICE TREE
===========================================================================

[ ] P1  Select two connectors in different harnesses.
        Expected: Properties shows "2 items selected", their designations,
        Designation and Location greyed out, Assigned to "— several —";
        Apply with "— several —" changes nothing.
        Note: →

[ ] P2  Device Tree → right-click a connector, then a selection of several
        → Move to Harness ▸.
        Expected: the other harnesses are listed; choosing one moves them
        under the rules (refused or asked as in M1–M3).
        Note: →

[ ] P3  Drag connectors in the Device Tree onto another harness (its row or
        anything inside it).
        Expected: the harness row lights up while dragging; dropping moves
        them under the rules.
        Note: →


===========================================================================
H. RENAME, MOVE EVERYTHING, DELETE
===========================================================================

[ ] H1  Right-click a harness → Rename Harness….
        Expected: asks for the name, then whether its harness sheet should
        get it too; only names change, nothing moves. A name another harness
        has is refused.
        Note: →

[ ] H2  Right-click a harness whose harness sheet shows nothing → Move
        Everything to Harness ▸ another one.
        Expected: everything moves (the question lists the wires); the
        harness is left empty.
        Note: →

[ ] H3  Same with a harness whose sheet still shows connectors.
        Expected: refused — they are on its harness sheet.
        Note: →

[ ] H4  Right-click the empty harness → Delete Harness.
        Expected: deleted; its empty harness sheet stays, showing no harness
        (Sheet → Assign Harness…). A harness with items, or whose sheet has
        something drawn, is refused, saying why.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — too strict anywhere? messages clear?
---------------------------------------------------------------------------

→
