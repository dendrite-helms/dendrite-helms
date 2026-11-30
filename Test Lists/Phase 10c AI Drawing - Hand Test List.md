# Phase 10c AI Drawing — Hand Test List

Covers Claude Code placing items and drawing wires on logical sheets: new
items in free space beside what they connect to, automatic wire routes (or
a refusal when there is no clean path), sheet port pairs across sheets, new
sheets, and finding what was added from the Claude Code Changes panel.
Design log sections 153 and 154.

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

Open Phase 10/testProject/Phase10cDemo.dhelms (project "Phase 10c AI
Drawing Demo": the same project as the 10a and 10b demos, under its own
name). Claude Code is connected as in the 10a list; restart it (or /mcp)
after restarting Dendrite. Allow the tool "edit" when it asks. Close without
saving at the end. The layout is meant to be rough — you tidy by dragging;
what matters is that nothing lands on top of anything and the wires are
right.

===========================================================================
P. PLACING
===========================================================================

[ ] P1  Ask: "On the sheet Devices 8c-3, add a DT04-2P beside A10 and wire
        its pins 1 and 2 to A10's pins 3 and 4, in one change set."
        Expected: a new connector (the next free number, e.g. X17) appears
        in free space near A10 — not on top of any item, wire or label,
        inside the frame; two wires from it to A10's pins 3 and 4, at right
        angles, leaving each pin outward (never through A10's box). One row
        in the Claude Code Changes panel with three lines; one History
        step.
        Note: →

[ ] P2  Ask the same for A11 ("beside A11 … to A11's pins 3 and 4").
        Expected: placed and wired; where the direct way is blocked (A11's
        cables, its header) the wires go round, crossing other wires only
        at right angles, not running along inside a cable.
        Note: →

[ ] P3  "Add a PUMP-KIT beside X62."
        Expected: the device with its header, cables and fitted connector,
        all in free space, nothing overlapping.
        Note: →

[ ] P4  "Add a DT04-2P called X100 on Devices 8c-3." Then ask for another
        one called X100.
        Expected: the first is X100; the second is refused — X100 is the
        designation of another item.
        Note: →

[ ] P5  In the Claude Code Changes panel, double-click the line "Placed …".
        Expected: Dendrite shows it — its sheet, selected, zoomed to.
        Note: →

===========================================================================
W. WIRES
===========================================================================

[ ] W1  "Connect X61:1 to X16:2." (both on Devices 8c-3)
        Expected: a wire, routed round the items in between; or refused
        with "No clean path from … — move an item to make room, or connect
        through sheet ports", nothing drawn.
        Note: →

[ ] W2  Ask for a wire that is there already (e.g. the one from P1 again).
        Expected: nothing changes ("nothing changed").
        Note: →

[ ] W3  "Connect A10:3 to X1:2." (X1 is on Power & Signals)
        Expected: Claude Code is told they are not on one sheet and uses
        connect_across_sheets instead (or asks you): a sheet port beside
        each pin, with the same name (e.g. "A10.3-X1.2"), each showing the
        other's zone; get_net shows both pins on one net.
        Note: →

===========================================================================
S. SHEETS
===========================================================================

[ ] S1  "Make a new sheet 'Pump Control', put a DT04-2P and a DT06-2S on it
        and wire them pin to pin."
        Expected: the sheet in the Sheets list; the two connectors near the
        top left, side by side; two straight wires.
        Note: →

[ ] S2  "Place a DT04-2P on the sheet Engine Harness."
        Expected: refused — a harness sheet; drawing on harness sheets
        comes later.
        Note: →

===========================================================================
U. UNDO
===========================================================================

[ ] U1  Undo the change set from S1 (panel → Undo).
        Expected: the sheet's two connectors and wires are gone (the sheet
        too, if it was made in that change set).
        Note: →

[ ] U2  Close without saving and open again.
        Expected: nothing Claude Code added is in the file.
        Note: →
