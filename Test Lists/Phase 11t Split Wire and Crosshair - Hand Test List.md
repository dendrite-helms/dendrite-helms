# Phase 11t — Split Wire Here and the Crosshair - Hand Test List

Built on 2026-12-16 (design log §187). Split Wire Here now works wherever you
right-click a wire, not only exactly on its centre line. New: a crosshair that
follows the mouse pointer. Project files are not affected (file version 41
stays).

Result (2026-12-16): passed by hand, reported as a whole ("what was added today
works"); not marked test by test.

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

The installed app must be rebuilt first, or run the program from the source
folder. Then Help → Open Example Project → Trailer Lighting: it opens a copy,
so you can change anything.

===========================================================================
W. SPLIT WIRE HERE
===========================================================================

[ ] W1  On the sheet "Trailer lighting", press F (whole page). Right-click a
        wire → Split Wire Here. Undo (Cmd+Z). Repeat about ten times, on
        different wires, without aiming carefully.
        Expected: it splits every time, with a 2 mm gap where you clicked.
        Note: →

[ ] W2  Zoom in closely on a wire. Right-click slightly beside the line,
        where the wire still lights up under the pointer → Split Wire Here.
        Expected: it splits; both pieces stay on the old line.
        Note: →

[ ] W3  Click a wire so that one leg is selected, then right-click that leg →
        Split Wire Here. Undo. Do the same on another leg of the same wire.
        Expected: the gap is on the leg you right-clicked.
        Note: →

[ ] W4  Right-click a wire close to a connector pin → Split Wire Here.
        Expected: it splits; a short piece stays on the pin.
        Note: →

[ ] W5  Press K and drag a line across several wires.
        Expected: as before: each is split where the line crosses it.
        Note: →

===========================================================================
C. THE CROSSHAIR
===========================================================================

[ ] C1  Open the View menu.
        Expected: "Crosshair" with the key C, not ticked.
        Note: →

[ ] C2  Click into the sheet and press C. Move the mouse.
        Expected: two thin blue lines (orange in the Classic look) across the
        whole sheet window follow the pointer, smoothly.
        Note: →

[ ] C3  Put the crosshair on a pin of one connector and look along the line to
        another connector.
        Expected: the line runs exactly through pins at the same height.
        Note: →

[ ] C4  Zoom, scroll, and drag the sheet with the Space bar held.
        Expected: the lines stay with the pointer; no lines left behind.
        Note: →

[ ] C5  Move the mouse out of the sheet, e.g. onto the Device Tree.
        Expected: the lines disappear, and come back on the sheet.
        Note: →

[ ] C6  Press W and draw a wire with the crosshair on. Then drag a connector.
        Expected: both work as before; while dragging, the lines follow the
        pointer, not the connector's pins.
        Note: →

[ ] C7  Click the crosshair button on the tool strip (after the markup tools).
        Expected: it switches the crosshair; the button is pressed while on.
        Note: →

[ ] C8  With the crosshair on, open the sheet "Trailer harness".
        Expected: it is there too. With View → Sheet Layout showing two
        sheets, it is on the sheet the pointer is over.
        Note: →

[ ] C9  With the crosshair on, File → Export PDF….
        Expected: no crosshair in the PDF.
        Note: →

[ ] C10 Leave it on, quit and start Dendrite again.
        Expected: still on. Press C: off.
        Note: →

===========================================================================
L. THE CROSSHAIR'S COLOUR AND THICKNESS (§188)
===========================================================================

[ ] L1  With the crosshair on: View → Crosshair Look → Colour.
        Expected: Standard (ticked) and eight colours, each with a colour
        square. Choose Violet: the lines turn violet; Violet is now ticked.
        Note: →

[ ] L2  View → Crosshair Look → Thickness → Medium, then Thick. Zoom in and
        out.
        Expected: the lines get thicker, and stay as thick on the screen at
        every zoom. Wires and texts under them can still be read. Moving the
        mouse leaves no traces.
        Note: →

[ ] L3  Open the harness sheet; quit Dendrite and start it again.
        Expected: the same colour and thickness everywhere.
        Note: →

[ ] L4  Choose Colour → Standard, then switch View → Appearance between
        Refined and Classic.
        Expected: blue in Refined, orange in Classic.
        Note: →

[ ] L5  Switch the crosshair off (C) and choose another colour.
        Expected: the status bar says that C shows the crosshair.
        Note: →

===========================================================================
F. TWO OLDER FAULTS, FIXED
===========================================================================

[ ] F1  Draw → Markup → Text, click on the sheet and type: fuse box g c
        Expected: exactly that text, spaces included. The page does not jump,
        the grid and the crosshair stay as they were.
        Note: →

[ ] F2  Click on an empty place to finish the text, then press G twice.
        Expected: the grid goes off and on again.
        Note: →

[ ] F3  View → Customize Tool Strip… → Reset to Standard → OK. Then right-click
        the Arrow button on the strip → Remove from Tool Strip.
        Expected: all markup tools leave the strip and stay away, also after
        quitting and starting again. (Reset to Standard brings them back.)
        Note: →

===========================================================================
END
===========================================================================
