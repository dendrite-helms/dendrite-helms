# Device Box Layout — Hand Test List

Covers a device's box on a logical sheet: its pin layout (the library's
Side, this drawing's own), the eight resize grips, built-in connectors on
the border, and the attached cables with their conductors in the Device
Tree. Design log section 142.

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

Use Phase 8/testProject/Phase8c3bDemo.dhelms (schema version 28), sheet
"Devices 8c-3": A10 (PUMP-KIT) and A11 (PUMP-CTRL). Your Phase8c3Demo is
unchanged (opening it, its A10-X1 moves onto A10's border and comes off
X60). Close without saving if you want to repeat a test.


[x] G1  Select A10.
        Expected: eight grips (corners and edge middles); hovering each shows
        a resize cursor. Drag the left-middle grip outward: the box grows to
        the left, its right edge (with A10-X1) stays.
        Note: →

[!] G2  Drag the top-right corner up and right.
        Expected: grows that way; A10-X1 stays on the right edge, the
        conductors follow their pins.
        Note: → resizing from the top grips moves the built-in connector and the pin squares with it (2026-11-08). Fixed — see R2.

[!] P1  With A10 selected, drag pin square 1 (top left) along the left edge,
        then round the corner onto the top edge.
        Expected: it slides along the border and turns the corner; its
        conductor follows. Drop it onto another pin: it goes back.
        Note: → wires on a pin square moved to another side sometimes stay "underneath" the component instead of following it (2026-11-08). Fixed — see R1.

[x] P1b Without selecting A10 first, move the mouse near a pin square.
        Expected: it is drawn larger and blue a little before the mouse is
        exactly on it; press and drag picks it up (A10 gets selected). Drop
        it: it lands on the grid (Grid Settings → wire snap grid), so a wire
        drawn straight from it on the grid runs level.
        Note: →

[x] P2  Right-click A10 → Reset Pin Layout.
        Expected: the pins back where the library has them (all on the left
        for PUMP-CTRL).
        Note: →

[x] P3  Database Editor → PUMP-CTRL → Edit Pin Table.
        Expected: a "Side" column (left / right / top / bottom). Put pin 1
        on the top, Save; a new PUMP-CTRL placed (or A11 after Reset Pin
        Layout) has pin 1 on the top.
        Note: →

[x] B1  A10-X1 (built-in).
        Expected: its vertical line on A10's right edge, facing out; its
        designation and name to the right, off the box. A10-X2 / X3 (cable
        ends) stay away from the box.
        Note: →

[x] B2  Drag A10-X1 alone: down the edge, then round onto the bottom edge
        and the left edge.
        Expected: it slides along the border, turned to face out on each
        side; it never leaves the border. (X60 comes off it, as any
        connector pulled apart.)
        Note: →

[x] B3  Rotate A10 (R) and resize it.
        Expected: A10-X1 stays on the border at its spot.
        Note: →

[x] W1  A pre-wired conductor: select one leg and drag it.
        Expected: the route changes, its ends stay on their pins; Delete,
        Split Wire Here and the knife still do nothing to it.
        Note: →

[x] T1  Device Tree → Engine Bay → A10.
        Expected: under it A10-W1 / A10-W2 (cable, length) with their
        conductors; W20 under Pump Harness 8c-3 → Cable Assemblies has its
        cable too.
        Note: →

[x] T2  Cmd+click a pre-wired conductor on the sheet.
        Expected: its row under its cable is selected (the cable opened).
        Note: →


===========================================================================
R. RE-TEST AFTER THE FIXES (2026-11-08, design log §144)
===========================================================================

Use the new Phase 8/testProject/Phase8c3cDemo.dhelms — a fresh build of
the same demo. Your saved Phase8c3bDemo has the broken A10 → A10-X3 routes
from before the fixes stored in it (they are not repaired on opening).

[x] R1  Drag a pin square of A10 that has a wire from the left edge round
        onto the top edge, then onto the right edge.
        Expected: each time the wire leaves the pin straight out of its new
        side and goes round the box (with a little clearance, corners on the
        grid) to where it went before; it never runs across or along the box.
        A pin moved along the same side keeps its wire's route as before.
        Note: → works (2026-11-08).

[x] R2  Select A10 and drag the top-middle grip up, then the top-left
        corner up and left.
        Expected: only the top (and left) edge moves; A10-X1 and the pin
        squares on the other edges stay where they are on the sheet. Drag
        the top grip down: the box stops at its highest pin / A10-X1, it
        cannot shrink past them.
        Note: → works (2026-11-08).

[x] R4  A10's pins 1 and 2 (their conductors go to A10-X3): move them onto
        the bottom edge, back to the left, onto the top edge, back to the
        left again.
        Expected: the conductors stay on their pins every time (Cmd+click
        still finds them under A10's cable), go round the box, and end up
        with their first route again — no loops, no lines doubling back,
        no slanted legs.
        Note: → works (2026-11-08).

[x] R5  Drag a pin square onto the right edge where A10-X1 sits.
        Expected: it goes back (like onto another pin). A pin square that
        A10-X1's texts lie over can still be picked up.
        Note: → works (2026-11-08). Minor: a pin under A10-X1's text label is still hard to pick up (workaround: move the connector, rearrange, put it back). Then: the device's pin now lights up blue through the label too, and pins are drawn as circles so they no longer look like the square resize grips (§144).

[x] R3  After R2, drag the bottom grip down.
        Expected: the pins stay where they are (they are no longer spread
        over the new height). Right-click A10 → Reset Pin Layout: the
        library's layout again, spread over the box as it is now.
        Note: → works (2026-11-08).


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

→
