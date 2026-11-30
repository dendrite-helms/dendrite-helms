# Phase 11b Revisions — Hand Test List

Covers revisions per sheet: drafts, Release Revision, the revision table,
"changed" (also through changes made elsewhere), the settings for what
counts, numbering patterns and stages, locking, and the bottom strip
layout. Design log sections 160 and 161.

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

Open Phase 11/testProject/Phase11bDemo.dhelms (project "Phase 11b Revisions
Demo": the project of the Phase 10 demos; none of its sheets has been
released). Switch the title block on for "Power & Signals" and "Lighting"
(Sheet → Title Block…), so the Rev. box and the revision table can be
seen. Set your name in Edit → Preferences…. Close without saving at the
end, except in R7.

===========================================================================
R. RELEASING
===========================================================================

[x] R1  Look at the title block of "Power & Signals".
        Expected: Rev. shows "–" (a draft). Above the block an empty
        revision table: a header and three empty rows. The Sheet tree's
        tooltip for the sheet says "Draft — not released yet".
        Note: →

[x] R2  Sheet → Release Revision… (Ctrl+Shift+R).
        Expected: a list of all sheets (all are drafts), "Power & Signals"
        ticked, "Released as" A for each, the change "First release", your
        name in "Released by". Tick "Lighting" as well and Release.
        Note: → Sheet is released, one thing regarding the GUI, it seems that
        the tick boxes are not represented next to the line 
        on the left side where you are supposed to tick which sheets have you
        chosen. I don't know if this is from Dendrite or from macOS, recent
        macOS update Golden Gate 27.2.1 seems to have lot of gliches.
        Fixed 2026-11-16 (§165): it was Dendrite — this list was the only
        one using a tick drawn inside a table cell, which macOS 27 does not
        draw. Now ordinary tick boxes; clicking the sheet's name ticks it
        too. Please look again (R2b).

[x] R3  Look at both sheets.
        Expected: Rev. "A"; the first row of the revision table: A, today's
        date, First release, your name. The table did not get taller.
        Note: →

[x] R4  Release Revision… again at once.
        Expected: the two released sheets are not in the list (unchanged
        sheets cannot be released).
        Note: →

[x] R5  Move an item on "Power & Signals". Wait a moment.
        Expected: Rev. shows "A ●"; the sheet has a dot in the Sheet tree,
        and its tooltip lists what changed ("K1 moved"). Undo: the dot
        goes. Move it again, then drag it back to exactly where it was:
        the dot goes too.
        Note: →

[x] R6  Change something, then Release Revision…
        Expected: the sheet is ticked, "Released as" B, and the box below
        lists what changed since A. Type a description and release: the
        second row is filled. After a fourth release the table shows the
        last three (B, C, D). Edit → Undo takes
        the release back as one step.
        Note: →

[x] R7  On a copy of the demo: release a sheet, edit it, save, close,
        reopen.
        Expected: the edited sheet still shows "A ●" — saving did not
        release it.
        Note: →

===========================================================================
C. WHAT COUNTS AS A CHANGE
===========================================================================

[x] C1  Release "Power & Signals" and "Lighting". Find a wire that runs
        from one to the other through sheet ports (right-click a port → Go
        to Matching Port). Change its wire type on one of the sheets (Wire
        Properties).
        Expected: both sheets show the dot; each tooltip names the wire
        and "wire type … → …".
        Note: →

[x] C2  Rename an item drawn on a released sheet from the Properties panel.
        Expected: every released sheet it is drawn on gets the dot
        ("X14: designation X12 → X14"), harness sheets too.
        Note: → I can not rename an item from the Device Tree.
        The list was wrong: items were renamed in the Properties panel
        only. Added 2026-11-16 (§165): right-click an item in the Device
        Tree → Rename… (test C2b).

[x] C3  Move a sheet port on one sheet into another zone.
        Expected: the released sheet with its matching port gets the dot
        ("Sheet port …: zone reference 4.B2 → 4.C5").
        Note: →

[x] C4  Sheet → Revision Settings… → What Counts as a Change: untick "Zone
        references on sheet ports", OK.
        Expected: the dot from C3 goes at once (if nothing else changed).
        Tick it again: it comes back.
        Note: →

[x] C5  Change the customer in the Title Block dialog; add a new sheet.
        Expected: no released sheet gets a dot (project fields and the
        sheet count are off by default). Tick them in Revision Settings:
        released sheets get the dot.
        Note: → Works, one little thing, when changing project settings in the Undo
        history next to the Line Project Settings wire from the last few
        changes are shown.
        Fixed 2026-11-16 (§165): the step now names the settings you
        changed ("Project Settings — project number, customer"), not the
        wires Dendrite re-checked afterwards. Please look again (C5b).

[x] C6  Database Editor: change the part number of a connector used on a
        released sheet.
        Expected: the sheet gets the dot ("…: part number … → …"). Change
        it back: the dot goes.
        Note: →

===========================================================================
N. NUMBERING
===========================================================================

[x] N1  Revision Settings… → Numbering.
        Expected: one stage "Revisions" with the pattern {L}; "The first
        25" reads A, B, C, D, E, F, G, H, J, K … Y, AA, AB (no I, O, Q, S,
        X, Z).
        Note: →

[x] N2  Type patterns and watch the preview: {N}, {NN}, P{N}, Rev {NN},
        {L}.{N}; set "Counter 1 starts at" 0 for {NN}. Type a pattern
        without a counter.
        Expected: 1, 2, 3 / 01, 02 / P1, P2 / Rev 01 / A.1, A.2; 00, 01
        with the start value; without a counter the preview says in red
        what is missing, and OK refuses it.
        Note: →

[x] N3  Make two stages: "Prototype" P{N} and "Series" {L}.{N}. OK. Release
        a draft sheet, change it, release again.
        Expected: P1, then P2. The Release dialog now has a Stage choice.
        Note: →

[x] N4  Change the sheet, Release Revision…, choose stage "Series".
        Expected: "Released as" A.1. After the next change the dialog
        offers Step: Minor change (A.2) or Major change (B.1).
        Note: →

[!] N5  Overtype "Released as" with your own text (e.g. X9); then with a
        revision the sheet already had.
        Expected: your text is used; the next proposal carries on from the
        scheme. A revision used before on that sheet is refused.
        Note: → I can not tick to mark more sheets.
        Fixed 2026-11-16 (§165): the same cause as R2. Please test again
        (N5b).

===========================================================================
L. LOCKING
===========================================================================

[x] L1  Revision Settings… → Locking: tick "Lock released sheets". Go to a
        released, unchanged sheet.
        Expected: clicking selects items, but nothing can be dragged; the
        tools, Delete and the arrow keys do nothing but say in the status
        bar "… is released as B and locked: Sheet → Start Next Revision to
        change it". Zoom, pan and Ctrl+click navigation still work.
        Note: → There is no obvious way that the sheet is locked,
        Gray out in the sheet tree ir a lock icon of some sort.
        Added 2026-11-16 (§165): a line-drawn lock as the sheet's icon in
        the Sheet tree and on its tab (test L1b).

[x] L2  Right-click on the locked sheet.
        Expected: a short menu with "Start Next Revision". Also in the
        Sheet menu (enabled only on a locked sheet).
        Note: →

[x] L3  Start Next Revision, then edit.
        Expected: editing works; the sheet keeps its revision with the dot
        once changed. Release it: it is locked again.
        Note: →

[x] L4  A draft sheet, with locking on.
        Expected: never locked.
        Note: →

===========================================================================
S. THE BOTTOM STRIP (§161)
===========================================================================

[x] S1  Sheet → Revision Settings… → Title Block Layout: choose "Bottom
        strip". OK.
        Expected: on every sheet that shows a title block, a 20 mm strip
        along the bottom of the drawing area: revision table and project on
        the left, the logo exactly in the middle, title, Drawn / Checked /
        Approved, Scale, Rev. and Sheet on the right. The revision table
        that stood on the block is gone (its rows are in the strip).
        Note: →

[x] S2  On a sheet released four times or more.
        Expected: the strip shows the last three revisions, the oldest of
        them at the top; Revision History has all of them.
        Note: →

[x] S3  A new A4 sheet; a 1:1 harness sheet (e.g. "Test Harness V02") with
        its title block on; an old A4 portrait sheet with its title block
        on.
        Expected: A4: everything fits, long texts drawn smaller. Harness:
        a 1189 mm strip at the bottom right. Old A4 portrait: the standard
        block (the strip does not fit).
        Note: →

[x] S4  Title Block dialog → Layout: back to Standard.
        Expected: every sheet shows the standard block again, with its
        revision table above it. Edit → Undo switches it back.
        Note: →

===========================================================================
F. RETESTS AFTER THE FIXES OF 2026-11-16 (§165)
===========================================================================

[x] R2b Sheet → Release Revision… with several draft sheets.
        Expected: a tick box in front of every sheet's name; click one box,
        then click another sheet's name: both get ticked, and the box below
        shows the changes of the row last clicked.
        "Power & Signals" is written with its "&".
        Note: → When multiple sheets are ticked to be released I can only
        write one change that goes to all the sheets, does it make sense to
        have the option to write different changes when releaseing multiple sheets?
        Often it would be the same change but sometimes it will be different changes.

[x] N5b Tick two sheets. Overtype "Released as" of one with X9, release.
        Then change that sheet and try to release it as X9 again.
        Expected: the first release uses X9 for that sheet and the proposal
        for the other. The second time: refused, "… has been released as
        X9 before — a revision is used once per sheet."
        Note: → 

[x] C2b Device Tree: right-click an item drawn on a released sheet →
        Rename…, type a new designation, OK. Then try the designation of
        another item.
        Expected: the item is renamed on the sheets and in the Properties
        panel; released sheets it is drawn on get the dot; the History
        panel reads "Rename Item — X12 → X14"; one Undo takes it back.
        Another item's designation is refused: "… is the designation of
        another item."
        Note: →

[x] L1b Locking on; release a sheet that is open in a tab.
        Expected: in the Sheet tree the sheet's icon is a small lock drawn
        in thin lines like the other tree icons (in place of the sheet
        icon); its tab carries the same lock, and the tab's tooltip ends
        with "Locked — released; Sheet → Start Next Revision to change
        it." After Start Next Revision the lock is gone from both.
        Is the lock clear enough, and does it suit the other icons?
        (With the Classic look, the row says "(locked)" instead.)
        Note: →

[x] C5b File → Project Settings…: change the customer and the ambient
        temperature, OK. Look at the History panel.
        Expected: the top row reads "Project Settings — ambient
        temperature, customer" (no wire numbers).
        Note: →

===========================================================================
G. A CHANGE TEXT PER SHEET (§166, 2026-11-16)
===========================================================================

[x] R8  Change three released sheets (or use drafts). Release Revision…,
        tick all three. Type "Fuse F3 now 15 A" in the Change box below.
        Double-click the Change cell of one sheet and type "Lamp connector
        moved". Then alter the text in the box below. Release.
        Expected: the list has a Change column; the box's text appears in
        every row as you type; the row you overtyped keeps its own text
        when the box changes. After Release each sheet's revision table
        shows its own text. Emptying an overtyped cell makes it follow the
        box again. With the box empty and only one row overtyped, Release
        is refused, naming a sheet without a text: "‹sheet›: say what
        changed — it goes into the revision table."
        Note: → When I type the change that is the same for all the selected sheets,
        the change appears in all of the sheets that are not selected,
        it should appear only in the selected sheets.
        Changed 2026-11-16 (§166): the text shows only in ticked rows; a
        row gets it when ticked and loses it when unticked (R8b).

[x] R8b Release Revision… with several sheets in the list; tick two, type
        a text in the Change box; then tick a third and untick it again.
        Expected: only ticked rows show the text; the third row gets it
        when ticked and is empty again when unticked. A row you overtyped
        yourself keeps its text, ticked or not.
        Note: →
