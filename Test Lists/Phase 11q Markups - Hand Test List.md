# Phase 11q — Markups: Shapes and Text on Sheets - Hand Test List

Built on 2026-11-26 (design log §182, part 1). Markups are shapes and text drawn
on a logical or harness sheet to point things out: Line, Arrow, Rectangle, Circle
and Text in eight colours. They are moved, reshaped and restyled by hand, print
with the sheet, can be hidden per sheet, and count as a change on a released
sheet. Not covered here: Claude Code adding or removing markups (part 2, built
after this list). Claude Code can already read them.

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

1. Install the new app (dist/Dendrite-HELMS-0.1.0.dmg, Replace). The file
   version is now 41: files saved with it do not open in the app installed before.
2. Open Phase 11/testProject/Phase11qDemo.dhelms. It already has:
   - "Power & Signals": a red circle around F1, a red arrow at it, the red
     text "Check fuse rating: 15 A?";
   - "Lighting": the violet text "DRAFT" at the top right;
   - "Lighting Harness": a blue dashed rectangle with a light fill around
     X10 and its wiring table, and the green text "Board drawing: table beside X10".
3. Within each section, the tests build on each other.

===========================================================================
D. DRAWING (on "Power & Signals")
===========================================================================

[ ] D1  Look at the tool strip.
        Expected: after the drawing tools, a separate group with Line, Arrow,
        Rectangle, Circle and Text (a "T"), then a colour button showing a red
        square. Draw → Markup ▸ has the same five, plus Colour ▸.
        Note: →

[ ] D2  Click Arrow on the strip. Press on an empty spot, drag and release.
        Expected: a red arrow from where you pressed to where you let go,
        with its head at the release point. The Arrow button stays pressed and
        the tool stays on, so you can draw another. Esc ends the tool.
        Note: →

[ ] D3  Choose Line and drag while holding Shift.
        Expected: the line snaps to 45° steps (straight across, straight up
        and down, or diagonal).
        Note: →

[ ] D4  Choose Rectangle and drag it around X1. Then choose Circle and drag
        while holding Shift.
        Expected: an oblong around X1; with Shift, a true circle.
        Note: →

[ ] D5  With a tool on, just click without dragging.
        Expected: nothing is drawn; the status bar says to drag it out.
        Note: →

[ ] D6  Choose Text, click on an empty spot and type "Check X1", press
        Enter, type "pin 3", then click elsewhere.
        Expected: a two-line red text where you clicked. While typing, the
        letters W, L, P … do not start other tools.
        Note: →

[ ] D7  Edit → Undo, several times.
        Expected: each undo takes back one markup ("Undo Draw Text", "Undo
        Draw Circle" …). Redo brings them back.
        Note: →

===========================================================================
C. COLOUR AND STYLE
===========================================================================

[ ] C1  Click the colour button and choose Blue. Draw a line.
        Expected: the button shows blue; the new line is blue.
        Note: →

[ ] C2  Select the red arrow (click on its line), then choose Green on the
        colour button.
        Expected: the arrow turns green (and new markups will be green).
        Note: →

[ ] C3  Right-click the rectangle → Line ▸ Thick, then Line ▸ Dashed, then
        Fill ▸ Light Fill.
        Expected: a thicker dashed outline with a light see-through fill; X1
        still shows clearly through it.
        Note: →

[ ] C4  Right-click your text → Text Size ▸ 7 mm, then Text Size ▸ Bold.
        Expected: the text grows and turns bold.
        Note: →

[ ] C5  Select the text and press R.
        Expected: it turns 90° clockwise (R again: further).
        Note: →

[ ] C6  Double-click the text, change it, click elsewhere.
        Expected: the new text is kept. Doing it again and deleting all the
        letters removes the text.
        Note: →

===========================================================================
M. MOVING, RESHAPING, SELECTING
===========================================================================

[ ] M1  Drag the circle around F1 somewhere else, also over the title block
        and outside the frame.
        Expected: it moves freely and snaps to the grid.
        Note: →

[ ] M2  Select the rectangle. Drag one of its corner grips, then a middle
        grip; with Shift on a corner grip.
        Expected: it reshapes from that corner or side; with Shift it becomes square.
        Note: →

[ ] M3  Select a line and drag one of its end grips.
        Expected: that end moves; the other stays.
        Note: →

[ ] M4  Click inside the rectangle (not on its line), on X1.
        Expected: X1 is selected, not the rectangle. Only the outline picks the
        rectangle, even with a fill.
        Note: →

[ ] M5  Shift + drag a box around X1 and the rectangle around it, then drag X1.
        Expected: both move together, X1's wires follow, and a single Undo
        puts both back.
        Note: →

[ ] M6  Select a markup and press the arrow keys.
        Expected: it moves one grid step per press.
        Note: →

[ ] M7  Right-click a markup → Send to Back / Bring to Front where two overlap.
        Expected: their order on the sheet changes.
        Note: →

[ ] M8  Select a markup and press Delete; also right-click another → Delete.
        Expected: both go; Undo brings them back.
        Note: →

===========================================================================
H. HARNESS SHEET ("Lighting Harness")
===========================================================================

[ ] H1  Open "Lighting Harness".
        Expected: the blue dashed box with a light fill around X10 and its table;
        the table is still readable through it.
        Note: →

[ ] H2  Draw an arrow and a text here, move them and restyle them.
        Expected: the same as on a logical sheet.
        Note: →

[ ] H3  Drag X10.
        Expected: the box stays where it is (markups are fixed to the sheet).
        Note: →

===========================================================================
V. SHOWING, PRINTING, SAVING
===========================================================================

[ ] V1  On "Power & Signals", View → Markups (untick).
        Expected: this sheet's markups disappear; the other sheets keep theirs.
        Note: →

[ ] V2  With them hidden, File → Export PDF… for this sheet.
        Expected: no markups in the PDF. Tick View → Markups again and export:
        they are in it, in colour.
        Note: →

[ ] V3  Print or export in black and white (if your output offers it).
        Expected: markups come out black; light fills come out white.
        Note: →

[ ] V4  Hide the markups, then choose a markup tool and draw.
        Expected: the markups are shown again, and the status bar says so.
        Note: →

[ ] V5  Save, close and reopen the project.
        Expected: every markup is back with its colour, line, fill, text and
        size; View → Markups is remembered per sheet.
        Note: →

===========================================================================
R. RELEASED SHEETS, CLAUDE CODE
===========================================================================

[ ] R1  Release "Lighting" (Sheet → Release Revision…), then move or recolour
        "DRAFT".
        Expected: the sheet counts as changed, and the change is listed as the
        markup moved or its look changed.
        Note: →

[ ] R2  File → Project Settings → What counts as a change: untick "Markups: …".
        Expected: the change from R1 no longer counts.
        Note: →

[ ] R3  Ask Claude Code: "What notes are on the sheets?"
        Expected: it reads the texts ("Check fuse rating: 15 A?", "DRAFT" …)
        and names the shapes by colour.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
