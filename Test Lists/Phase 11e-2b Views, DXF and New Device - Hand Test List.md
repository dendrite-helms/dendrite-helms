# Phase 11e part 2b Views, DXF and New Device — Hand Test List

Covers correcting a view in the editor (Views tab → Edit…), Import DXF… in
the editor, the guided Library → New Device… flow, and the pictures beside
Claude Code's changes. Design log section 163 ("Built — part 2b").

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

Use Phase 11/testProject/Phase11e2Demo.dhelms (the demo of the 2a list; these
tests can follow those, or start from a fresh demo). You need one DXF file
of any part for section D — e.g. a connector drawing downloaded from a
manufacturer, or any small DXF you have.

===========================================================================
V. CORRECTING A VIEW (Database Editor → DT04-4P → Views)
===========================================================================

[ ] V1  Select the Top view → Edit… (or double-click it).
        Expected: the editor opens as "View Editor — DT04-4P — Top" with the
        view's lines; only Select, Line, Polyline, Rectangle, Circle, Arc
        (no Text, Field, Pin, Connector Spot). On the right: the number of
        lines, the size in mm, and "segment": where the harness segment
        ends. An orange point "segment" sits on the cable-side edge.
        Note: →

[ ] V2  Delete a few small lines (click, Delete; or drag a box round them);
        draw a line. Save.
        Expected: the Views tab shows the corrected picture; on "Engine
        Harness" X7 shows it at once. Undo (main window) brings the old
        view back.
        Note: →

[ ] V3  Edit… again: drag "segment" to another edge; double-click it → "The
        segment leaves the view: Up". Try to delete it. Save.
        Expected: it cannot be deleted. On "Engine Harness" X7's segment now
        ends at that point, and the picture is turned so that edge faces
        the segment.
        Note: →

[ ] V4  Edit… the Pin side view.
        Expected: no "segment" point (only a top view has one); lines can be
        corrected the same way; X7's pin side view on the sheet follows.
        Note: →

[ ] V5  In a view: delete every line, Save.
        Expected: refused — "A view needs at least one line."
        Note: →

===========================================================================
D. IMPORT DXF… (in the editor)
===========================================================================

[ ] D1  Library → Symbols… → New… → "From DXF" → Import DXF… → your file.
        Expected: its lines, arcs, circles and texts appear, selected, with
        a note "n shapes imported (w × h mm), selected — drag them into
        place" and what was left out (hatches, dimensions, pictures). The
        drawing is the right way up and the right size in mm.
        Note: →

[ ] D2  Drag the imported shapes; Undo.
        Expected: they move together; one Undo takes the whole import away.
        Note: →

[ ] D3  Import DXF… with a file that is not a DXF.
        Expected: a message that it cannot be read; nothing changes.
        Note: →

[ ] D4  In a View Editor (V1): Import DXF….
        Expected: lines come in, texts are left out (a view has none).
        Note: →

===========================================================================
N. LIBRARY → NEW DEVICE…
===========================================================================

[ ] N1  Database Editor → Library → New Device….
        Expected: a window with the steps 1 General … 6 Symbol on the left,
        "General" open; Next and Finish greyed; clicking a later step jumps
        back to General ("Start with the device's name.").
        Note: →

[ ] N2  Name, Part Number… → name "EWP-50", OK.
        Expected: the summary shows EWP-50; Next and Finish work; the button
        now says "Edit…".
        Note: →

[ ] N3  Next → Pins → Pin Table…: add pins +, −, S1, S2.
        Expected: "4 pins: +, −, S1, S2".
        Note: →

[ ] N4  Next → Built-in connectors → Parts…: slot X1 = DT04-2P; OK.
        Expected: "X1  DT04-2P". New Connector… makes a connector (and asks
        for its pin table) without leaving the flow; it can then be chosen
        under Parts….
        Note: →

[ ] N5  Next → Attached cables → Parts…: W1 = a cable of the library,
        500 mm, end DT06-2S as X2, conductors from + and −; W2 = 300 mm,
        flying leads, from S1 and S2.
        Expected: both listed with their lengths, ends and pins. New Cable
        Type… makes a cable type in place.
        Note: →

[ ] N6  Next → Views → Import from STEP… (the DT04 file as a stand-in; name
        Top).
        Expected: "Top" and "3D model stored." Skipping the step is fine.
        Note: →

[ ] N7  Next → Symbol → Draw… → "EWP-50": the editor opens with the box, the
        four pins and the X1 spot — Save.
        Expected: 'Drawn with "EWP-50".' Choosing "Box, as today" in the
        drop-down goes back; choosing "Fuse" is refused (pins have no place).
        Note: →

[ ] N8  Finish. Place EWP-50 on a logical sheet.
        Expected: it is selected in the Database Editor; on the sheet it
        comes with its built-in X1, cable W1 to X2 and W2's loose leads.
        Note: →

[ ] N9  Edit → Undo (main window), once.
        Expected: "Undone: New Device" — EWP-50 and everything made in the
        flow is gone in one step (place it first only after trying this).
        Note: →

===========================================================================
C. PICTURES IN THE CLAUDE CODE CHANGES PANEL
===========================================================================

[ ] C1  Let Claude Code import views for a connector (2a / 11e-1 lists) or
        create / choose a symbol.
        Expected: in the Claude Code Changes panel the line of that change
        has a small picture beside it — the part's top view, or the symbol.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
