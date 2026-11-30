# Phase 11a Title Block — Hand Test List

Covers the standard title block: where it is shown, its fields and the
dialog, the frame switch, your name in Preferences, landscape sheets and
Make Landscape, and Claude Code filling the fields. Design log sections 156
and 159.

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

Open Phase 11/testProject/Phase11aDemo.dhelms (project "Phase 11a Title
Block Demo": the project of the Phase 10 demos; all its sheets were made
before title blocks existed). Close without saving at the end, except
where a test says to save a copy.

===========================================================================
T. THE TITLE BLOCK
===========================================================================

[x] T1  Open "Power & Signals" and a few other sheets.
        Expected: no title block on any of them; the frame's bottom strip
        still shows the sheet number and name, as before.
        Note: →

[x] T2  Edit → Preferences… (macOS: Dendrite menu → Preferences…): type
        your name, OK. Then Sheet → New Sheet…, logical, A3.
        Expected: the new sheet shows a title block in the bottom right
        corner, 180 × 40 mm, touching the frame. Drawn: your name and
        today's date. Title: the sheet's name. Scale NTS, Rev. A, Sheet:
        its number, with "(20 of 20)" in the caption. The strip under the
        frame no longer repeats the sheet's name.
        Note: →

[x] T3  Double-click the title block.
        Expected: the Title Block dialog: "This sheet" (title, drawn /
        checked / approved by, each with a date, two ticks) and "Project"
        (company, project number, customer, vehicle type, standard, logo).
        Note: →

[x] T4  Fill in company, project number, customer, vehicle type, standard,
        choose a logo, type a title and a checked-by name with a date. OK.
        Expected: all of it appears in the block; the logo fits its box.
        Empty boxes (Approved) stay as empty boxes. Edit → Undo takes the
        whole edit back as one step ("Edit Title Block").
        Note: →

[!] T5  Type a very long title (60+ characters).
        Expected: it is drawn smaller to fit its box, not cut off.
        Note: → No, it stops me from entering more characters when it come to the end of the box.
        Decided 2026-11-16 (§165): the limit of 80 characters stays (a
        longer title would be drawn too small to read); an 80-character
        title is drawn at about 2.4 mm and fits. The dialog now says so
        under the Title box (test T5b).

[x] T5b Sheet → Title Block…: look under the Title box, then type a title
        of 80 characters. OK.
        Expected: a grey line "At most 80 characters — a long title is
        drawn smaller to fit its box."; typing stops at 80; the title is
        drawn smaller in the block, on one line, not cut off.
        Note: →

[x] T6  Add another sheet, then go back to the first new one. Rename it and
        give it another number in the Sheet tree.
        Expected: "(20 of 21)"; the block shows the new number; the title
        follows the name as long as no title was typed.
        Note: →

[x] T7  File → Project Settings…
        Expected: project number, customer, vehicle type and standard are
        there too, with the values from T4; changing one changes every
        sheet's title block.
        Note: →

===========================================================================
E. EXISTING SHEETS, THE FRAME
===========================================================================

[x] E1  "Lighting": Sheet → Title Block…, tick "Show the title block on
        this sheet", OK.
        Expected: the block appears. If something is drawn in that corner,
        nothing is moved and the status bar names what the block covers.
        Note: →

[x] E2  With something under the block (drag an item there if nothing is):
        Sheet → Run Design Rule Check.
        Expected: a warning TITLE_BLOCK naming the item(s) under it.
        Note: →

[x] E3  Title Block…, untick "Show the frame and its zones".
        Expected: the frame lines and zone letters are gone, the title
        block stays; sheet ports still show zone references. Tick it again.
        Note: →

[x] E4  Open a harness sheet drawn at 1:1 (e.g. "Test Harness V02") and
        switch its title block on.
        Expected: the block is 180 mm wide there too (small when zoomed
        out), Scale "1:1".
        Note: →

===========================================================================
L. LANDSCAPE
===========================================================================

[x] L1  Sheet → New Sheet…: look at the page sizes.
        Expected: every size is wider than tall (A4 297 × 210 …).
        Note: →

[x] L2  Choose Custom…, width 300, height 800.
        Expected: a grey note "Sheets are landscape: created as 800 × 300
        mm."; the sheet is created 800 × 300.
        Note: →

[x] L3  Sheet tree: right-click "Architecture" (empty, portrait) → Make
        Landscape.
        Expected: it becomes 297 × 210. The entry is only offered on
        portrait sheets. Undo turns it back.
        Note: →

[x] L4  Put an item on "Sheet 11" (portrait), then Sheet → Make Landscape.
        Expected: refused in the status bar: "Sheet 11 has 1 item — move
        them to another sheet first …". Move the item to another sheet
        (Move to Sheet), try again: it turns.
        Note: →

===========================================================================
A. CLAUDE CODE
===========================================================================

[-] A1  Ask: "Set the project number to P-2026-014 and the customer to
        Contoso, and give the sheet Lighting the title 'Exterior lamps'."
        Expected: one change set with two lines ("Project fields: …",
        "Title block of Lighting: …"); the open sheets show it; one undo.
        Note: →

[-] A2  With a title block shown on a sheet: "Place a DT04-2P on <that
        sheet>" a few times.
        Expected: none is placed on the title block.
        Note: →
