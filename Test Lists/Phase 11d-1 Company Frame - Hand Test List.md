# Phase 11d part 1 Company Frame — Hand Test List

Covers company frames: Project → Company Frames…, the title block drawn in
the editor with fields, a border per paper size with its own zones, using a
frame in the project, the default for new projects, and the output in PDF.
Design log section 164. (11d part 2, the DXF export, is not decided and not
built.)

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

Open Phase 11/testProject/Phase11d1Demo.dhelms (project "Phase 11d Company
Frame Demo": the 11e-2 demo in a new file). Added in it: the company frame
"ACME" — the standard title block as a drawing with a line "ACME GmbH ·
Harness Engineering" above it, and a border for A3 with 10 × 6 zones
(Dendrite's own A3 border has 8 × 6). It is not in use yet: the sheets
still show the standard title block.

To start again: delete Phase11d1Demo.dhelms and Phase11d1Demo.json and run
"python scripts/add_phase11d1_demo.py".

===========================================================================
U. USING A COMPANY FRAME
===========================================================================

[ ] U1  Open "Lighting" (A3, title block shown). Project → Company Frames….
        Expected: "ACME" in the list, a picture of its title block ("Title
        block 180 × 72 mm"), under Borders "A3 (420 × 297 mm) — 10 × 6
        zones". Below: "This project uses a built-in layout."
        Note: →

[ ] U2  Use for This Project; Close.
        Expected: "Lighting" shows ACME's title block bottom right — the
        line "ACME GmbH · Harness Engineering" on top, below it the cells
        filled as before (company, project, customer, title "Lighting …",
        Rev. "A ●", sheet number, the logo, the revision table with row A).
        The border now has 10 columns numbered 1–10.
        Note: →

[ ] U3  Look at a sheet port on "Lighting" that shows zones, and at its
        partner's reference on the other sheet.
        Expected: references to ports on A3 sheets use the 10-column grid
        (a port near the right edge is "…10", not "…8").
        Note: →

[ ] U4  Open a harness sheet of another size (e.g. "Dashboard Harness",
        8000 × 1500) with its title block on.
        Expected: ACME's title block bottom right; the border is Dendrite's
        own (no ACME border for that size).
        Note: →

[ ] U5  Sheet → Title Block… : change the sheet's title and "Checked by".
        Expected: the company title block shows them at once. The Layout
        drop-down lists Standard, Bottom strip and "Company frame: ACME"
        (chosen). Sheet → Revision Settings… → the layout tab lists the
        same three.
        Note: →

[ ] U6  Sheet → Title Block… → untick "Show the title block" for this sheet;
        then the frame.
        Expected: the block goes, the ACME border stays; frame off: the
        border goes too. Tick both again.
        Note: →

[ ] U7  Release Revision… on "Lighting" (B, "Indicators rewired").
        Expected: the revision table in ACME's block shows B in its lowest
        row and A above it; Rev. says B.
        Note: →

[ ] U8  File → Export PDF… → This sheet.
        Expected: the PDF shows the ACME title block and border as on
        screen, text sharp when zoomed.
        Note: →

[ ] U9  Layout → Standard (Sheet → Title Block…); then Edit → Undo.
        Expected: the standard block and Dendrite's 8-column border are
        back; Undo returns to ACME.
        Note: →

===========================================================================
E. DRAWING THE TITLE BLOCK (Project → Company Frames… → Edit Title Block…)
===========================================================================

[ ] E1  Edit Title Block….
        Expected: "Frame Editor — ACME — Title Block": the block as a
        drawing, its fields in braces ({PROJECT}, {TITLE} …). Tools: no Pin,
        no Connector Spot. On the right the fields it uses, all green.
        Note: →

[ ] E2  Change the text "ACME GmbH · Harness Engineering" (double-click).
        Delete the "Vehicle" cell's field; Field tool → click → "Sheet
        size". Save.
        Expected: the sheets show the new text, no vehicle, and "A3".
        Note: →

[ ] E3  Double-click the {TITLE} field: "Fits into: 30 mm". Save. Give
        "Lighting" a very long title (Sheet → Title Block…).
        Expected: the title is squeezed narrower, and if still too long cut
        with "…" — it never runs out of its cell.
        Note: →

[ ] E4  Text tool → type "{DRAWING_NO}". Save.
        Expected: the right panel lists it first, red, "(not a field
        Dendrite fills)"; Save asks "Dendrite does not fill {DRAWING_NO} …
        Save anyway?". Yes: the sheet shows {DRAWING_NO} as typed.
        Note: →

[ ] E5  Double-click the logo's rectangle: untick "The project's logo goes
        into this rectangle"; draw another rectangle elsewhere and tick it.
        Expected: the logo moves to the new rectangle on the sheets.
        Note: →

[ ] E6  Draw the block smaller: delete the revision table rows (drag a box
        round them, Delete). Save.
        Expected: "Title block 180 × … mm" is lower; on the sheets it still
        sits in the bottom right corner.
        Note: →

[ ] E7  New… → "Mine": a second frame starting from the standard block.
        Import DXF… in its editor with any DXF.
        Expected: the DXF's lines come in, selected, to build a block from.
        Note: →

===========================================================================
B. BORDERS
===========================================================================

[ ] B1  ACME → Add Border… → A4.
        Expected: the editor opens with Dendrite's own A4 frame as a
        drawing (lines, ticks, numbers, letters). Change something (e.g. add
        a text "Do not scale" in the margin), Save.
        Note: →

[ ] B2  The Zones dialog follows: columns 6, rows 4, the drawing area in
        mm. OK.
        Expected: "A4 (297 × 210 mm) — 6 × 4 zones" in the list. Open an A4
        landscape sheet: it shows that border.
        Note: →

[ ] B3  Zones… on the A3 border: a drawing area smaller than the title
        block (e.g. right = 100).
        Expected: refused — "The drawing area is smaller than the title
        block …".
        Note: →

[ ] B4  Remove Border (A4).
        Expected: A4 sheets show Dendrite's border again.
        Note: →

===========================================================================
F. FRAMES AND FILES
===========================================================================

[ ] F1  Duplicate… ACME → "ACME customer"; Rename…; Delete it.
        Expected: as named. Deleting the frame in use asks, and the sheets
        go back to the standard title block.
        Note: →

[ ] F2  Export… ACME to a .dhframe file. In another project: Project →
        Company Frames… → Import… that file → Use for This Project.
        Expected: the frame with its border arrives and works there.
        Note: →

[ ] F3  Default for New Projects (with ACME selected). File → New Project….
        Expected: "New projects start with “ACME”." The new project has
        ACME and uses it. Click Default for New Projects again on ACME: the
        default is cleared.
        Note: →

===========================================================================
C. CUSTOM FIELDS (added 2026-11-16)
===========================================================================

[ ] C1  Sheet → Title Block… → at the bottom "Custom fields" → Define
        Fields…: Add "DRAWING_NO", label "Drawing no.", tick "A value per
        sheet"; Add "DEPARTMENT", label "Department", not ticked. OK.
        Expected: the Title Block dialog now has "Drawing no. (this sheet):"
        and "Department:". A name like "PROJECT" or "9X" is refused.
        Note: →

[ ] C2  Type a drawing number and a department; OK. Project → Company
        Frames… → Edit Title Block… → Field tool.
        Expected: the Field list ends with "Drawing no. (per sheet)
        {DRAWING_NO}" and "Department (project) {DEPARTMENT}". Place both,
        Save: the sheet shows the values.
        Note: →

[ ] C3  On another sheet: Sheet → Title Block….
        Expected: Department is filled (one for the project); Drawing no. is
        empty there — each sheet has its own.
        Note: →

===========================================================================
S. BORDERS FOR ANY PAGE SIZE (added 2026-11-16)
===========================================================================

[ ] S1  Project → Company Frames… → ACME → Add Border….
        Expected: the list offers A4 … A0, the same portrait ("A3 portrait
        (297 × 420 mm)"), and every other size a sheet of the project has —
        "8000 × 1500 mm", "2000 × 800 mm" ….
        Note: →

[ ] S2  Choose "8000 × 1500 mm" (the Dashboard Harness sheet's size). The
        editor opens with Dendrite's frame for that size; zoom out with the
        wheel, Fit. Save; accept the zones.
        Expected: the border is listed; "Dashboard Harness" shows it. A
        harness sheet of another size keeps Dendrite's border.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
