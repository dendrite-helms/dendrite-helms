# Phase 11j — Built-in Connector Pin Names - Hand Test List

A device can show its built-in connectors' pin names inside its box, beside
each pin: "IO23" instead of only "H2:5". Switched on per device in the
library; long names are cut at the box's middle. Decided in design log §172
(from `Dendrite_improvements.md`, the E30 bench test). Harness sheets are not
covered: a device there is a reference box without pins.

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

Install the new app (`dist/Dendrite-HELMS-0.1.0.dmg`, Replace). Open
**Phase 11/testProject/Phase11jDemo.dhelms**, sheet **Bench test**. A20
(CLUSTER-DEMO) has the built-in connector A20-C2 (CL-AUX-4) on its right edge,
whose pins are named 1 GND, 2 IO23 TACH OUT, 3 +12V KL15 SWITCHED SUPPLY, and
4 "Pin 4". CLUSTER-DEMO is not ticked yet.

===========================================================================
N. PIN NAMES
===========================================================================

[ ] N1  Look at A20 before changing anything.
        Expected: as before — only the pin numbers 1–4 on C2's stubs, nothing
        inside the box beside them.
        Note: →

[ ] N2  Data → Database Editor, CLUSTER-DEMO, Attributes tab: tick
        **Show built-in connector pin names**, Save.
        Expected: inside A20's box, beside C2's pins, "GND", then "IO23 …" and
        "+12V…" (cut at the box's middle). Pin 4 shows nothing (its name is only
        "Pin 4"). The names end at the connector, right-aligned.
        Note: →

[ ] N3  Hover over A20-C2.
        Expected: the tooltip lists the full names: "1  GND", "2  IO23 TACH
        OUT", "3  +12V KL15 SWITCHED SUPPLY".
        Note: →

[ ] N4  Drag A20's box wider with its grip.
        Expected: the names get more room and show more of each name.
        Note: →

[ ] N5  Drag A20-C2 along A20's border to the left edge.
        Expected: the names follow, now left-aligned, starting at the
        connector, still inside the box and readable (not mirrored).
        Note: →

[ ] N6  File → Export PDF… for Bench test.
        Expected: the names are in the PDF too.
        Note: →

[ ] N7  Untick it again in the Database Editor.
        Expected: the names are gone, and A20 looks as in N1.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
