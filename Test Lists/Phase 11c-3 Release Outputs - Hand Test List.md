# Phase 11c part 3 Release Outputs — Hand Test List

Covers what a release writes: a PDF of a released sheet (Sheet → Release
Revision…), project versions (Project → Release Project Version…, Project →
Project History…) with the drawing package and a file set for each harness,
and File → Export Harness File Sets…. A release's files are drawn at the
release and written to "Exports/Released" when the project is saved. Design
log section 162, point 8 and "Built — part 3".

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

Open Phase 11/testProject/Phase11c3Demo.dhelms (project "Phase 11c Release
Demo": the project of the part 2 demo, in a new file). In it:

  - 20 sheets; "Power & Signals" is released as A; "Lighting" is released as
    A and changed since ("A ●"); the other 18 are drafts;
  - 10 harnesses, each with a harness sheet;
  - no project version yet; "Write a PDF when releasing a single sheet" is
    off.

The files go to "Phase 11/testProject/Exports" and "…/Exports/Released".
Do the tests in order — they build on each other, and they save the demo
(section S onwards). To start again: delete Phase11c3Demo.dhelms and
Phase11c3Demo.json and run "python scripts/add_phase11c3_demo.py".

===========================================================================
S. A RELEASED SHEET'S PDF
===========================================================================

[ ] S1  Open "Lighting". Sheet → Release Revision….
        Expected: "Lighting" ticked, "Released as" B. Below "Released by" a
        tick "Write a PDF of each released sheet — into Exports/Released
        when the project is saved", not ticked.
        Note: →

[ ] S2  Tick it; Change: "Indicators rewired"; Release.
        Expected: the Rev. box says B. Status bar: "Released Lighting as B.
        1 PDF will be written to Exports/Released when the project is
        saved." The window's title says "Edited". In Finder: no "Lighting –
        Rev B" file yet (the "Released" folder may not exist yet).
        Note: →

[ ] S3  File → Save (Cmd+S). Look in Exports/Released.
        Expected: status bar "Saved. Written to Exports/Released: Phase 11c
        Release Demo – 4  Lighting – Rev B.pdf". The PDF: one A3 page, Rev.
        "B" in the title block, a row B "Indicators rewired" in the revision
        table, no red "NOT RELEASED" line in the margin.
        Note: →

[ ] S4  Open "HV_01". Release Revision… ("First release"), leave the PDF
        tick off; Release; Save.
        Expected: HV_01 is A; no new file in Exports/Released.
        Note: →

[ ] S5  Open "Sheet 11". Release Revision…, tick the PDF tick, Release.
        Then Edit → Undo Release Revision. Then Save.
        Expected: "Sheet 11" is a draft again ("–"); after the save there
        is no "… Sheet 11 – Rev A.pdf" in Exports/Released — a release
        undone before the save writes nothing.
        Note: →

[ ] S6  Sheet → Revision Settings… → tab "Release Outputs": tick "Write a
        PDF when releasing a single sheet"; OK. Then Sheet → Release
        Revision….
        Expected: the dialog's PDF tick is now on to begin with. Cancel.
        Note: →

===========================================================================
V. PROJECT VERSIONS
===========================================================================

[ ] V1  Project → Release Project Version….
        Expected: Version "V1", beside it "The project's first version".
        All 20 sheets in the Sheet tree's order: "Power & Signals" (A),
        "Lighting" (B) and "HV_01" (A) in grey, "unchanged"; the other 17
        "– (draft)", Released as "A", "first release". Below: "17 sheets
        will be released …, 3 unchanged sheets keep their revision."
        "Written for this version": the drawing package ticked; a file set
        for each harness ticked, with Reports as PDF and Excel, the
        Manufacturing workbook, not joined, "1:1 at sheet size". The grey
        line names "Exports/Released/V1 – ‹today›/".
        Note: →

[ ] V2  Press "Release Version" with the description empty.
        Expected: "Say what this version is: …" — nothing is released.
        Note: →

[ ] V3  Description: "End of day". Release Version.
        Expected: a wait of some seconds (20 sheets and ten file sets are
        drawn). Status bar: "Released project version V1: 17 sheets
        released. 51 files will be written to Exports/Released/V1 – ‹today›
        when the project is saved." Every sheet's Rev. box now shows a
        letter, no sheet has a dot in the Sheet tree. Edit → Undo is called
        "Undo Release Project Version".
        Note: →

[ ] V4  Save. Look in Exports/Released/V1 – ‹today›.
        Expected: "Phase 11c Release Demo – Drawing Package – V1.pdf" and
        ten folders "Phase 11c Release Demo – ‹harness›" (Body Harness,
        Dashboard Harness, Engine Harness, HV Harness, HV Harness 02, HV
        Harness 8b, Lighting Harness, Power Harness 8c, Pump Harness 8c-3,
        Test Harness V02). In each: "… – Harness Sheet – ‹today›.pdf", "… –
        BOM – ‹today›.pdf" and ".xlsx", "… – Manufacturing – ‹today›.pdf"
        and ".xlsx".
        Note: →

[ ] V5  Open the Drawing Package PDF.
        Expected: 55 pages. The cover says "Drawing Package", "Project
        version V1", "Released ‹today›" and "20 sheets · 11 reports · 20
        released". The sheet index's top line ends "… — Project version V1
        — ‹today›"; every sheet "Released". No sheet carries a red "NOT
        RELEASED" line. The sheets' title blocks do not mention V1.
        Note: →

[ ] V6  Open "… – Dashboard Harness – Harness Sheet – ‹today›.pdf" (in its
        folder).
        Expected: one page of 8000 × 1500 mm (or shown smaller, by the
        long-page method last chosen in Export PDF… — tests L2–L4 of part
        1), Rev. A, with the 100 mm check bar.
        Note: →

[ ] V7  Project → Project History….
        Expected: one line: V1, today, your name, "End of day", "17 of 20".
        Below "The baseline of V1 — every sheet's revision then:" all 20
        sheets with their revision; "released" for the 17, "unchanged" in
        grey for Power & Signals (A), Lighting (B), HV_01 (A). "Open
        Folder" shows the V1 folder in Finder.
        Note: →

[ ] V8  On "Lighting" move a lamp a little (the tree shows a dot, the Rev.
        box "B ●"). Project → Release Project Version….
        Expected: Version "V2", "The last version: V1 of ‹today›". Only
        "Lighting" is due: "B ●" → "C", with the number of changes; select
        it: the box below lists what changed. The other 19 are grey.
        Note: →

[ ] V9  Overtype Lighting's "Released as" with "C1". Description "Lamp
        moved". Untick "A file set for each harness". Release Version;
        Save.
        Expected: Lighting is "C1". Exports/Released/V2 – ‹today› holds
        only "… – Drawing Package – V2.pdf". Project History: V2 on top,
        "1 of 20"; its baseline says Lighting C1 "released", the rest
        "unchanged". V1's folder and baseline are as before.
        Note: →

[ ] V10 Move an item on "HV_01" (it shows "A ●"). Release Project
        Version… ("V3"), description "Test", Release Version. Then Edit →
        Undo Release Project Version. Save.
        Expected: no "V3 – …" folder; Project History still shows V2 and
        V1; "HV_01" is "A ●" again.
        Note: →

[ ] V11 Sheet → Revision Settings… → "Release Outputs": Pattern
        "{N}.{N}".
        Expected: "The first 25" shows 1.1, 1.2, 1.3 …; a second "Counter 2
        starts at" box appears. A pattern without a counter (e.g.
        "Version") shows the reason in red and OK refuses it.
        Note: →

[ ] V12 With "{N}.{N}": OK. Project → Release Project Version….
        Expected: Version "2.2" and a "Step:" choice — "Minor change"
        (2.2) / "Major change" (3.1). Cancel. (Put the pattern back to
        "V{N}" if you like: the next version is then V3.)
        Note: →

===========================================================================
F. HARNESS FILE SETS
===========================================================================

[ ] F1  File → Export Harness File Sets….
        Expected: the ten harnesses, all ticked; "Each file set holds the
        harness sheet's PDF and": Reports as PDF / Excel / CSV, the
        Manufacturing tick, the join tick, "A harness sheet of no standard
        size:"; Folder: …/Exports. Below: "10 folders, 50 files: Phase 11c
        Release Demo – ‹a harness›/ and 9 more" (with PDF, Excel and
        Manufacturing ticked, not joined).
        Note: →

[ ] F2  "None"; tick "Harness — Lighting Harness"; untick Excel; tick
        "Join the PDF reports onto the drawing — one PDF per harness".
        Export; Open Folder.
        Expected: "1 folder, 1 file". In Exports/"Phase 11c Release Demo –
        Lighting Harness": "Phase 11c Release Demo – Lighting Harness –
        ‹today›.pdf" — the harness sheet (A3), then "Harness BOM — Lighting
        Harness", then "Manufacturing Specification — Lighting Harness";
        bookmarks for the sheet and, under "Reports", the two reports.
        Note: →

[ ] F3  Untick PDF.
        Expected: the join tick turns grey (there are no PDF reports to
        join); "1 folder, 1 file" — the harness sheet alone.
        Note: →

[ ] F4  "None"; tick "Harness — Test Harness V02"; no format ticked;
        "1:1 tiles (A4)". Export.
        Expected: "… – Test Harness V02 – Harness Sheet – ‹today›.pdf": a
        map page and the A4 tiles of the 2000 × 800 mm sheet, as in part
        1 (T tests).
        Note: →

[ ] F5  Export the same again.
        Expected: "1 of these files already exist: … Replace them?" —
        Cancel writes nothing.
        Note: →

[ ] F6  Tick CSV only, untick Manufacturing; Export (Yes).
        Expected: beside the Harness Sheet PDF: "… – BOM – Components –
        ‹today›.csv" and "… – BOM – Wire List – ‹today›.csv".
        Note: →

===========================================================================
C. CLOSING WITHOUT SAVING
===========================================================================

[ ] C1  Open "HV_01" ("A ●" after V10). Sheet → Release Revision…,
        Change "Moved", the PDF tick on; Release. Then File → Close
        Project.
        Expected: "Save the changes …?" with the line "… The releases
        since then are lost with them, and their 1 file for
        Exports/Released is not written."
        Note: →

[ ] C2  Don't Save. Open the project again.
        Expected: "HV_01" is "A ●" as before the release; there is no
        "… HV_01 – Rev B.pdf" in Exports/Released.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
