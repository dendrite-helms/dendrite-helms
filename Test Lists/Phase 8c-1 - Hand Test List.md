# Phase 8c-1 — Hand Test List

Covers busbars and Infrastructure: the Busbar library type (holes with stud
sizes), its symbol, its assignment to a section (never a harness), the
Infrastructure group in the Device Tree, the BOMs, "Also in harness BOM",
and the two busbar checks. Design log section 136.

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

Phase 8/testProject/Phase8cDemo.dhelms (schema version 24) is your Phase 8b
demo with everything in it, plus: busbars BB-CU-6H and BB-CU-2H-M6 in the
library, a section "Battery Box" with BB1 and BB2, the sheet "Busbars 8c"
(BB1 wired to X40 / X41 of the new "Power Harness 8c"; on purpose 300 A on
hole 3 and a wire on hole 6 without a ring terminal), and the harness sheet
"Power Harness 8c". Close without saving if you want to repeat a test.


===========================================================================
L. LIBRARY
===========================================================================

[ ] L1  Database Editor → New component → type Busbar.
        Expected: "Busbar" is offered; its Attributes page asks for number
        of holes, stud size (new holes), current rating, material, cross
        section. Make one with 5 holes, M10.
        Note: →

[ ] L2  Its Pin Table.
        Expected: columns Hole # / Hole Name / Stud / Type / Terminal Group;
        Hole 1 … 5, each M10 in a drop-down. "Stud for selected holes"
        changes several at once; saved.
        Note: →

[ ] L3  BB-CU-6H's Pin Table.
        Expected: holes 1–5 M8 with Terminal Group BUSBAR-RINGS-M8, hole 6
        M10 without one.
        Note: →


===========================================================================
D. ON THE SHEETS AND IN THE DEVICE TREE
===========================================================================

[ ] D1  Open "Busbars 8c".
        Expected: BB1 and BB2 drawn as copper-coloured bars with their holes;
        the designation above, the name to the right; wires attach at the
        hole centres.
        Note: →

[ ] D2  Place your new busbar (I).
        Expected: the dialog offers only vehicle sections (and Unassigned),
        no harnesses. Wires can be drawn to its holes.
        Note: →

[ ] D3  Device Tree.
        Expected: a group "Infrastructure" with "Battery Box (2)" and BB1,
        BB2 under it; they are not listed again under the section row.
        Note: →

[ ] D4  Select BB1 → Properties.
        Expected: Assigned to lists sections only; "Also in harness BOM"
        is there (— no — by default). Try Device Tree → Move to Harness on
        BB1: refused, "BB1 is a busbar …".
        Note: →

[ ] D5  Harness sheet "Power Harness 8c".
        Expected: BB1 is a dashed reference box; segments to X40 / X41
        through BP1 route the wires.
        Note: →

[ ] D6  Symbol Layouts (Library → Symbol Layouts…) → Device: move the name
        or designation.
        Expected: the busbars follow (they use the device layout).
        Note: →


===========================================================================
B. BOMS AND CHECKS
===========================================================================

[ ] B1  Project Navigator → Infrastructure BOM.
        Expected: a "Busbars" category (BB-6H-250, BB-2H-80, each with its
        section) before "Devices".
        Note: →

[ ] B2  Power Harness 8c's BOM.
        Expected: Busbars: BB2 "(delivered with this harness)"; Terminals:
        RING-M8-16to25mm² × 4 (chosen by the Terminal Group). Set BB1's
        "Also in harness BOM" to it too: BB1 appears as well.
        Note: →

[ ] B3  Run the design rule check on "Busbars 8c".
        Expected: BUSBAR_CURRENT "Busbar BB1 hole 3: 300 A … the 250 A it is
        rated for"; BUSBAR_TERMINAL for the wire on hole 6. Give that wire a
        ring terminal (Wire Properties → Terminal): the warning goes.
        Note: →


===========================================================================
I. LIBRARY EXPORT / IMPORT
===========================================================================

[ ] I1  Library → Export, then Import into a new project.
        Expected: the busbars come with their holes and stud sizes.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — the bar's look, anything missing for busbars
---------------------------------------------------------------------------

→
