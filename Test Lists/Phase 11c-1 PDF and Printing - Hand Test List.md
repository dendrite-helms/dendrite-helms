# Phase 11c part 1 PDF and Printing — Hand Test List

Covers File → Export PDF… and File → Print…: this sheet or chosen sheets,
1:1 at sheet size, Fit to page, 1:1 tiles with the tile map, the 100 mm
check bar, the "Printed at … %" and "NOT RELEASED" margin notes, black and
white, and pages longer than 5.08 m (UserUnit or real size). The drawing
package, publications and release outputs come in parts 2 and 3. Design log
section 162.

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

Open Phase 11/testProject/Phase11cDemo.dhelms (project "Phase 11c PDF
Demo": the project of the Phase 10 demos, with the title block switched on
wherever nothing lies under it). In it:

  - "Power & Signals" is released as A and unchanged (its title block is
    off: drawing lies where it would go);
  - "Lighting" is released as A and changed since (Rev. shows "A ●");
  - every other sheet is a draft ("–");
  - "Test Harness V02" is 2000 × 800 mm at 1:1;
  - "Dashboard Harness" (new, empty) is 8000 × 1500 mm at 1:1 — longer than
    5.08 m.

The PDFs go to "Phase 11/testProject/Exports". Close without saving at the
end.

===========================================================================
E. EXPORT PDF — THE BASICS
===========================================================================

[x] E1  Open "Lighting". File menu.
        Expected: "Export PDF…" (Cmd+Shift+E) and "Print…" (Cmd+P) below
        "Export Reports…".
        Note: →

[x] E2  File → Export PDF….
        Expected: "This sheet" chosen; the table lists every sheet with No.,
        Title, Size (A3, "2000 × 800 mm" …), Rev. ("A", "A ●", "–") and
        Output; only "Lighting" is ticked and the ticks are greyed out.
        Standard sizes say "At sheet size"; "Test Harness V02" and
        "Dashboard Harness" have a drop-down. Below: "1 file, 1 page:
        Phase 11c PDF Demo – 4  Lighting … – ‹today›.pdf".
        Note: →

[x] E3  Export, then Open PDF.
        Expected: one A3 landscape page: the sheet as drawn — no grid, no
        selection colour, no grey round the page. Frame, zones and title
        block as on screen. Zoom far in: lines and text stay sharp, and
        text can be selected and searched (Cmd+F "Lighting").
        Note: → I like the auto generated name for the export, but I need to be able
        to change it if needed.
        Added 2026-11-16 (§167): a "File name:" box under the folder (E7).

[x] E4  Look at the bottom margin, below the frame.
        Expected: left a black-and-white bar "check: this bar is 100 mm"
        (measure it on a print: 100 mm); right in red "CHANGED SINCE A —
        NOT RELEASED".
        Note: →

[x] E5  Select some items on "Lighting", then export again (Replace: Yes).
        Expected: the PDF shows nothing selected; on screen the selection
        is still there afterwards.
        Note: →

[x] E6  Export "Power & Signals" (open it first).
        Expected: no red note (released as A, unchanged); the check bar is
        there. A draft sheet (e.g. "HV_01") says "NOT RELEASED".
        Note: →

[x] E7  Export PDF… → "Chosen sheets — one PDF" ("Lighting" stays ticked);
        also tick "Architecture" and "HV_01", then untick "Lighting".
        Expected: the summary counts the pages ("1 file, 2 pages …") and
        the name says "… – 2 Sheets – ‹today›.pdf". Export: one PDF with
        both sheets, each on its own paper size (Architecture's A4 portrait
        as it is).
        Note: →
[x] E8  Export a sheet that is not open (e.g. "Busbars 8c" — make sure its
        tab is closed).
        Expected: it is drawn like an open sheet; no tab opens for it.
        Note: →

===========================================================================
F. FIT TO PAGE
===========================================================================

[x] F1  Chosen sheets: tick "Test Harness V02", Output "Fit to page";
        "Fit to page on:" A3. Export.
        Expected: one A3 landscape page with the whole harness sheet
        scaled down and centred; under it "Printed at 20 % — do not
        measure" (and "NOT RELEASED" right). No check bar. The title
        block's Scale box still says "1:1".
        Note: → (a note left by mistake — the test passed; the user, 2026-11-16)

[x] F2  Same with "Fit to page on:" A0.
        Expected: an A0 page, a higher percentage. The dialog remembers A0
        next time.
        Note: → (a note left by mistake — the test passed; the user, 2026-11-16)

===========================================================================
T. 1:1 TILES
===========================================================================

[x] T1  "Test Harness V02", Output "1:1 tiles", "1:1 tiles on:" A4.
        Expected: the summary says 41 pages. Export.
        Note: →

[x] T2  Page 1 (the tile map).
        Expected: "7  Test Harness V02 — 1:1 tiles on A4: 5 rows × 8
        columns, 40 pages", the instructions, the whole sheet small with a
        blue grid of tiles named A1 … E8, "Printed at 14 % — do not measure".
        Note: →

[x] T3  Page 3 (tile A2).
        Expected: "A2" large top left with "row A of 5, column 2 of 8 · A4 ·
        overlap 10 mm"; "← A1" left, "A3 →" right, "↓ B2" below; corner
        marks; dashed lines 10 mm in from each side that has a neighbour;
        alignment crosses (circle with cross) in those overlaps; the 100 mm
        check bar bottom left; "NOT RELEASED" bottom right.
        Note: →

[-] T4  Print two neighbouring tiles (e.g. A1 and A2) on A4 at 100 % ("Actual
        size" in the print dialog — not "Fit"). Measure the check bar; lay
        A2 over A1 so the crosses meet.
        Expected: the bar is 100 mm; the crosses meet and the drawing (frame
        line, zone numbers) continues across the join.
        Note: →

[x] T5  Same with "1:1 tiles on:" A3.
        Expected: fewer pages (the summary says how many); tiles named the
        same way.
        Note: →

===========================================================================
L. PAGES LONGER THAN 5.08 m (please test both and tell me which works)
===========================================================================

[x] L1  Chosen sheets: tick "Dashboard Harness" (Output "1:1 at sheet size").
        Expected: "Pages longer than 5.08 m:" can now be chosen (it is
        greyed out while no such page is ticked).
        Note: →

[x] L2  Choose "UserUnit (PDF standard …)", Export. Open the PDF in each
        viewer you have — Preview (Tools → Show Inspector → page size), Adobe
        Acrobat / Reader (File → Properties → Page Size), Chrome or Edge —
        and in your plotter software if you can.
        Expected: Acrobat says 8000 × 1500 mm. Write down what each other
        viewer says: some show it at half size (4000 × 750 mm) — Chrome's
        does here.
        Note: → Opened with Skim, it says 500cm x 50cm, it shows the 
        entire harness.
        (Tested on a 10 m × 1 m sheet: Skim shows a UserUnit page at half
        size, as Chrome does — recorded in §167.)

[x] L3  Choose "Real size (Preview, browsers …)", Export (Replace: Yes), and
        open it in the same viewers.
        Expected: Preview and Chrome say 8000 × 1500 mm; Acrobat may refuse
        the page or cut it off. Write down what each says.
        Note: → Opened with Skim, it says 1000cm x 100cm, it shows the entire harness
        (Skim shows the real-size page true to size: 10 m × 1 m.)

[-] L4  If you can, send one of the two to the plotter at 100 % and measure
        the check bar at the bottom left of the page.
        Expected: 100 mm. Which of the two files printed true to size?
        Note: →

===========================================================================
M. BLACK AND WHITE
===========================================================================

[x] M1  Export "Devices 8c-3" with "Black and white" ticked.
        Expected: every line and text black, no colour anywhere (the red
        note too is black). The pre-wired cable conductors (A10-W1, A10-W2)
        still show as double lines, not solid bars. The logo is grey.
        Note: →

[x] M2  Untick "Mark sheets that are not released", export "HV_01".
        Expected: no "NOT RELEASED" in the margin. Both ticks are
        remembered next time.
        Note: →

===========================================================================
P. PRINT
===========================================================================

[x] P1  File → Print… on "Lighting".
        Expected: the same dialog titled Print; every sheet has an Output
        drop-down, "Fit to paper" by default; no folder; the button says
        "Print…". "Fit to paper and tiles use the paper chosen in the print
        dialog."
        Note: →

[x] P2  Print… → the macOS print dialog. Choose A4 and print (or "Save as
        PDF" in its PDF menu).
        Expected: the sheet fitted onto A4 landscape with "Printed at 65 % —
        do not measure" under it.
        Note: →

[-] P3  Print "Test Harness V02" as "1:1 tiles" on A4.
        Expected: a tile map and the tiles, as in T2–T3, on the printer's
        paper.
        Note: →

===========================================================================
N. THE FILE NAME (§167, 2026-11-16)
===========================================================================

[x] E7  File → Export PDF…: look at "File name:" under the folder. Tick
        another sheet, then type a name of your own (e.g. "Offer 12"),
        tick or untick a sheet, Export. Open the dialog again, type a
        name, then press "Automatic".
        Expected: the box shows the proposed name and follows your choices
        until you type; your own name stays when the choices change, ".pdf"
        is added, and the line "1 file, … page: …" shows it. The file is
        written under your name. "Automatic" (or emptying the box) brings
        the proposed name back. The next time the dialog opens, the name is
        the proposed one again.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
