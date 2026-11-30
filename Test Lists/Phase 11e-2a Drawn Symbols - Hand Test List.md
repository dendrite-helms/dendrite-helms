# Phase 11e part 2a Drawn Symbols — Hand Test List

Covers drawn symbols for devices: Library → Symbols… and the starter set,
the symbol editor, the "Symbol:" choice on a device's page, a device drawn
from a symbol on a logical sheet (fixed pins, Size in steps, built-in
connectors on their spots), and Claude Code drawing and choosing symbols.
Design log section 163 ("Built — part 2a").

Correcting a connector's views in the editor, Import DXF into the editor, the
guided New Device flow and the pictures in the Changes panel are in the
part 2b list.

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

Open Phase 11/testProject/Phase11e2Demo.dhelms (project "Phase 11e Symbols
Demo": the 11e-1 demo in a new file). Added in it:

  - the starter set of 15 symbols in the library;
  - devices RELAY-5P (pins 30, 85, 86, 87, 87a — drawn with the 5-pin relay
    symbol), FUSE-10A (pins 1, 2 — the fuse symbol), RELAY-NUM (pins 1 … 5 —
    still a box);
  - the logical sheet "Symbols 11e" with K1 (RELAY-5P), F1 (FUSE-10A) and
    K2 (RELAY-NUM);
  - PUMP-CTRL (built-in connector X1, cables W1 and W2) keeps its box; A10
    on "Devices 8c-3" is one.

Do the tests in order. To start again: delete Phase11e2Demo.dhelms and
Phase11e2Demo.json and run "python scripts/add_phase11e2_demo.py".

===========================================================================
S. ON THE SHEET
===========================================================================

[ ] S1  Open "Symbols 11e".
        Expected: K1 is a relay symbol — the coil with 86 above and 85
        below, the changeover contact with 87, 87a above and 30 below, "K1"
        left of the coil; no box round it. F1 is a fuse (a rectangle with
        the line through it), "F1" above. K2 is a box as before.
        Note: →

[ ] S2  Draw wires (W) from K1's 30 and 87 to F1's two ends.
        Expected: the wire snaps onto the small circles at the ends of the
        symbol's lines and leaves the way the line points (up from 87, down
        from 30).
        Note: →

[ ] S3  Select K1. Try to drag its pin circles and look for grips.
        Expected: no grips; the pins cannot be dragged (on K2, a box, they
        can). Dragging K1 moves it, its wires follow.
        Note: →

[ ] S4  Right-click K1 → Size ▸.
        Expected: 50 %, 100 % (ticked), 150 %, 200 %, 250 %, 300 %, 400 % —
        no 25 %, 75 % or 125 % (the pins would leave the grid). Choose
        200 %: the relay is twice as large, pin 86 stays where it was, the
        wires follow and stay straight. Undo brings 100 % back.
        Note: →

[ ] S5  Select K1: R (rotate), then X and Y (flip).
        Expected: the symbol turns and mirrors like any item; the wires
        stay on their pins.
        Note: →

[ ] S6  File → Export PDF… → This sheet.
        Expected: K1 and F1 in the PDF as on screen.
        Note: →

===========================================================================
L. LIBRARY → SYMBOLS… (Data → Database Editor)
===========================================================================

[ ] L1  Library → Symbols….
        Expected: 15 pictures: Battery, Diode, Fuse, Ground (31), Horn, Lamp,
        LED, Motor, Push button, the two relays, Resistor, Solenoid, the two
        switches. Clicking one shows its pins and the parts using it ("Used
        by 1 part: RELAY-5P").
        Note: →

[ ] L2  Are the symbols drawn right? Look at each (double-click opens it).
        Expected: recognisable IEC-style symbols; note any that should look
        different (and how).
        Note: →

[ ] L3  Select "Fuse" → Duplicate… → "Fuse with holder"; Rename… it; then
        Delete it. Try to Delete "Fuse".
        Expected: copy made, renamed, deleted. "Fuse" is refused: "used by 1
        part (FUSE-10A) …".
        Note: →

[ ] L4  Delete "Lamp", then Add Starter Set.
        Expected: "1 symbols added: Lamp." A second time: "The library has
        every starter symbol already."
        Note: →

===========================================================================
E. THE SYMBOL EDITOR
===========================================================================

[ ] E1  Library → Symbols… → New… → "Test". Draw with each tool: Line (two
        clicks), Rectangle (two corners), Circle (centre, a point on it),
        Arc (centre, start, end), Polyline (several clicks, double-click to
        end; ending on its first point closes it).
        Expected: a dashed preview follows the mouse; points land on a
        0.5 mm grid; the status line shows x / y in mm. Esc gives up a half
        drawn shape; Esc again goes back to Select. Enter never saves.
        Note: →

[ ] E2  Text tool: click, type "M", height 4. Field tool: click, choose
        Designation.
        Expected: "M" and "{DESIGNATION}" on the drawing; the checklist's
        "A {DESIGNATION} field" turns green.
        Note: →

[ ] E3  Pin tool: click at the end of a line, name "1", "The wire leaves:
        Up". Add pin "2".
        Expected: an orange circle with a short stub showing the direction
        and its name; pins land on the 2.5 mm pin grid. A second pin named
        "1" is refused.
        Note: →

[ ] E4  Select: click a shape, Shift+click another, drag a box round
        several; drag them; double-click one (Properties: line width,
        colour, fill for a rectangle / circle / closed polyline).
        Expected: as described; "Filled like a symbol's body" fills white,
        "Filled solid" in the line's colour.
        Note: →

[ ] E5  Select everything (drag a box): Turn 90° (R), Mirror (M), Duplicate
        (Cmd+D), Delete; Undo (Cmd+Z) several times, Redo.
        Expected: pins turn their direction with the drawing and stay on
        the pin grid; Duplicate copies shapes only (a pin is on a symbol
        once); undo / redo step through every change.
        Note: →

[ ] E6  Mouse wheel; Fit; Cancel with changes.
        Expected: zooms about the mouse; Fit shows the whole symbol; Cancel
        asks "Close the editor without saving …?". Save stores "Test".
        Note: →

===========================================================================
P. A PART'S SYMBOL (Database Editor, a device's page)
===========================================================================

[ ] P1  Select RELAY-5P.
        Expected: under "Symbol layout" a row "Symbol:" showing "Relay 5-pin
        changeover …", with Pins…, Edit…, Draw…. A connector (DT04-4P) has
        no Symbol row.
        Note: →

[ ] P2  Select RELAY-NUM (pins 1 … 5). Symbol: → "Relay 5-pin changeover …".
        Expected: the Symbol Pins table opens (the names differ): symbol
        pins 30, 85, 86, 87, 87a each with a drop-down; "No place yet: 1, 2,
        3, 4, 5", OK greyed. Choose 30 → 3, 85 → 1, 86 → 2, 87 → 5, 87a → 4:
        "Every pin has its place", OK. On "Symbols 11e" K2 is now a relay
        with the names 30, 85 … shown; a wire on its 30 is on the part's
        pin 3 (see Properties).
        Note: →

[ ] P3  RELAY-NUM → Symbol: → "Fuse".
        Expected: refused — "RELAY-NUM cannot use "Fuse": Pins … have no
        place on the symbol." It keeps the relay symbol.
        Note: →

[ ] P4  RELAY-NUM → Symbol: → "Box, as today".
        Expected: K2 is a box again, its wires still on their pins.
        Note: →

[ ] P5  Select PUMP-CTRL → Draw… → name "Pump".
        Expected: the editor opens with a starting drawing: a box, pins 1 …
        6 down its left edge, the spot of built-in connector X1 on the right
        (a green line with an arrow), {DESIGNATION} above. The checklist "To
        place for PUMP-CTRL" lists the six pins — 5 and 6 "(cable W1 starts
        here)", 1 and 2 "(cable W2 …)" — and "Built-in connector X1
        (PUMP-HDR-4)", all green: "Complete — it can be used."
        Note: →

[ ] P6  In it: delete the box, draw a circle with "M", move pins 5 and 6 to
        its bottom (double-click: the wire leaves Down), move the X1 spot
        to the top (double-click: it faces Up). Delete pin 2.
        Expected: the checklist turns "Pin 2" red — "Not complete yet …".
        Save asks "The symbol is not complete yet: Pin 2 has no place …
        Save it anyway?". Say No, Undo the delete, Save.
        Note: →

[ ] P7  Open "Devices 8c-3".
        Expected: A10 and A11 (PUMP-CTRL) are drawn with the new symbol:
        their built-in connector X1 sits on its spot facing up, the grey
        cables W1 / W2 start at their pins. Dragging A10-X1 alone: it stays
        on its spot.
        Note: →

[ ] P8  RELAY-5P → Edit… ; delete pin 87a; Save (confirm).
        Expected: a note that RELAY-5P no longer fits and shows the box;
        K1 on "Symbols 11e" is a box with all five pins — never a relay with
        a pin missing. Undo (main window) brings the symbol back.
        Note: →

[ ] P9  Library → Export Library…, new project, Library → Import Library….
        Expected: the symbols are there, and RELAY-5P and FUSE-10A use
        theirs.
        Note: →

===========================================================================
C. CLAUDE CODE (Tools → Connect Claude Code…, writing and adding on)
===========================================================================

[ ] C1  Ask: "Which drawn symbols does the library have? Show me the 4-pin
        relay."
        Expected: it lists them (get_symbol) and describes / shows the
        relay with pins 30, 85, 86, 87.
        Note: →

[ ] C2  Ask: "Add a device HORN-12V with pins 1 and 2 and draw it with the
        horn symbol."
        Expected: one change set: the device and "HORN-12V: drawn with the
        symbol "Horn"". One Undo takes both back.
        Note: →

[ ] C3  Ask: "Draw a new symbol for a heater element — a rectangle with
        three vertical lines inside, pins 1 and 2 at its ends — and use it
        for a new device HEATER-1."
        Expected: create_symbol (it should look at its picture afterwards
        with get_symbol) and use_symbol; the symbol appears in Library →
        Symbols…; a refusal if a pin has no place.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
