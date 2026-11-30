# Phase 11c part 2 Package and Publications — Hand Test List

Covers what a PDF of several sheets gains — sheet ports as links, bookmarks —
the drawing package (cover, sheet index, reports) in File → Export PDF… and
File → Print…, and named publications (saved in the project, made again from
File → Export Publication). Release outputs and project versions come in
part 3. Design log section 162, "Built — part 2".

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

Open Phase 11/testProject/Phase11c2Demo.dhelms (project "Phase 11c Package
Demo": the same project as the part 1 demo, in a new file). In it:

  - 20 sheets in three folders (Architecture, Schematics, Harnesses) and
    eight below them at the top level;
  - "Power & Signals" is released as A; "Lighting" is released as A and
    changed since; every other sheet is a draft;
  - "Power & Signals" and "Lighting" share four sheet ports (TL, PortRadar,
    TO_Indicators, TO_LIGHTS); "Power & Signals" and "HV_01" share one
    (TestPort01);
  - one saved publication: "Service manual – lighting".

Use a viewer that shows links and bookmarks: Adobe Acrobat / Reader, Preview
(View → Table of Contents) or Chrome. The PDFs go to
"Phase 11/testProject/Exports". Close without saving at the end.

===========================================================================
K. SHEET PORTS AS LINKS, BOOKMARKS (Chosen sheets — one PDF)
===========================================================================

[x] K1  Open "Power & Signals". File → Export PDF… → "Chosen sheets — one
        PDF"; tick "Lighting" and "HV_01" as well ("Power & Signals" is
        ticked already). Export, Open PDF.
        Expected: "… – 3 Sheets – ‹today›.pdf" with three A3 pages: Power &
        Signals, Lighting, HV_01. No cover, no index.
        Note: →

[x] K2  On page 1 (Power & Signals) move the pointer over the sheet port
        "TO_LIGHTS" (its arrow and texts), then click it.
        Expected: the pointer shows a link; the click shows page 2
        (Lighting), the whole page. No box or underline is drawn round the
        port.
        Note: →

[x] K3  On page 2 click the port "TO_LIGHTS" there.
        Expected: back to page 1. The same there and back for TL, PortRadar
        and TO_Indicators.
        Note: →

[x] K4  On page 1 click the port "TestPort01".
        Expected: page 3 (HV_01).
        Note: →

[x] K5  Open the bookmarks (Acrobat: the bookmark panel; Preview: View →
        Table of Contents; Chrome: the sidebar's outline).
        Expected: "Schematics" with below it "3  Power & Signals",
        "4  Lighting", "6A  HV_01"; a click shows that page. In Acrobat the
        panel is open when the file opens.
        Note: →

[x] K6  Export PDF… → Chosen sheets: only "Power & Signals" and "HV_01".
        Expected: in this PDF "TestPort01" is a link (to page 2); the four
        ports to "Lighting" are not links — their sheet is not in the PDF.
        Note: →

[x] K7  Export PDF… → Chosen sheets: "Engine Harness", "Architecture",
        "Sheet 11" (tick them in any order).
        Expected: the pages come in the Sheet tree's order — Architecture,
        Sheet 11, Engine Harness — and the bookmarks show them under
        "Architecture", "Schematics" and "Harnesses".
        Note: →

===========================================================================
I. THE PACKAGE: COVER, SHEET INDEX, REPORTS
===========================================================================

[x] I1  File → Export PDF… → "Package — with cover, sheet index and
        reports".
        Expected: every sheet becomes ticked; a "Package" box appears beside
        "Pages": Cover page and Sheet index ticked, every harness and
        Infrastructure ticked, "BOM for each harness" ticked, "Manufacturing
        for each harness" not, "Include what each BOM line counts" ticked.
        Below: "1 file, 20 pages of sheets, plus cover, sheet index, 11
        reports: Phase 11c Package Demo – Drawing Package – ‹today›.pdf".
        Note: →

[x] I2  Export, Open PDF. Page 1.
        Expected: an A4 landscape cover: the logo, "Dendrite Test GmbH",
        "Phase 11c Package Demo", "Drawing Package"; Project number P-11C,
        Customer "Test Customer", Vehicle type "Utility Van", Standard
        "ISO 7200"; "Exported ‹today›"; "20 sheets · 11 reports · 1
        released, 1 changed since release, 18 drafts".
        Note: →

[x] I3  Pages 2 and 3 (the sheet index).
        Expected: "Sheet Index", columns No., Title, Type, Size, Rev., Rev.
        date, Status, Page. "Architecture", "Schematics" and "Harnesses" in
        bold with their sheets indented under them, then the eight sheets
        outside folders, then "Reports" with ten "Harness BOM — …" and
        "Infrastructure BOM", each with its page count. "Power & Signals":
        Rev. A, its release date, "Released"; "Lighting — front and rear" (its
        title block title): "A ●", "Changed since A"; the others "–" and
        "Draft". "Test Harness V02" says 2000 × 800 mm. Bottom right "Sheet
        Index — page 1 of 2" / "page 2 of 2".
        Note: →

[x] I4  Click a few index lines (a sheet on page 2, a report on page 3);
        compare the "Page" column with the page the viewer shows.
        Expected: each line shows its sheet or its report's first page, and
        the number in "Page" is that page's number in the PDF. The sheets
        come in the index's order; the reports after the last sheet, as
        Export Reports writes them (logo header, "page x of y" of the
        report itself).
        Note: →

===========================================================================
B. PACKAGE: BOOKMARKS, LARGE SHEETS, CHOICES
===========================================================================

[x] B1  The bookmarks of the package from I2.
        Expected: Cover, Sheet Index, Architecture ▸ (its two sheets),
        Schematics ▸, Harnesses ▸, the eight sheets outside folders, Reports
        ▸ (the eleven reports).
        Note: →

[x] B2  Export PDF… → Package; "None", then tick only "Lighting" and
        "Lighting Harness"; untick "Cover page"; under the reports press
        "None" and tick "Harness — Lighting Harness"; untick Infrastructure;
        tick "Manufacturing for each harness". Export (Replace: Yes).
        Expected: the summary says "… 2 pages of sheets, plus sheet index, 2
        reports". The PDF starts with the index (no cover); after the two
        sheets come "Harness BOM — Lighting Harness" and "Manufacturing
        Specification — Lighting Harness". "Lighting" carries "CHANGED SINCE
        A — NOT RELEASED" in red as in part 1.
        Note: →

===========================================================================
N. PUBLICATIONS
===========================================================================

[x] N1  File → Export Publication.
        Expected: a submenu with "Service manual – lighting".
        Note: →

[x] N2  Choose it.
        Expected: no dialog — the PDF is written at once and a box says
        where, with Open PDF / Open Folder. "Phase 11c Package Demo –
        Service manual – lighting – ‹today›.pdf", 7 pages: a cover saying
        "Service manual – lighting" (where a package says "Drawing Package")
        and "3 sheets · 1 report · 1 released, 1 changed since release, 1
        draft"; the index; Power & Signals, Lighting, Lighting Harness; the
        Lighting Harness BOM (2 pages). The four ports between the two
        logical sheets are links.
        Note: →

[x] N3  Choose it again.
        Expected: "… already exists. Replace it?" — Cancel writes nothing.
        Note: →

[x] N4  File → Export PDF…; in "Publication:" at the top choose "Service
        manual – lighting".
        Expected: the dialog takes its choices: Package, the three sheets
        ticked, only "Harness — Lighting Harness" ticked, Infrastructure not.
        The file name below carries the publication's name. "Delete" is now
        enabled.
        Note: →

[x] N5  Choose "(none — the choices below)" again; "Chosen sheets — one
        PDF"; "None", then tick "HV_01" and "HV Harness"; tick "Black and
        white"; "Save As…", name "HV review". Close the dialog; File →
        Export Publication → "HV review".
        Expected: after Save As… the "Publication:" list shows "HV review".
        After Close the window's title says "Edited" (the publication is
        kept in the project and saved with it). The submenu lists both
        publications, by name. The PDF "… – HV review – ‹today›.pdf" has
        the two sheets in black and white, no cover or index.
        Note: →

[x] N6  Delete the sheet "HV Harness" (Sheet tree → Delete), then File →
        Export Publication → "HV review". Then File → Export PDF… →
        Publication "HV review" → Delete → Yes.
        Expected: the PDF now has "HV_01" alone — a deleted sheet is left
        out. After Delete the list shows "(none …)" and "Service manual –
        lighting" only; files already exported stay in the folder.
        Note: →

===========================================================================
R. PRINTING A PACKAGE
===========================================================================

[x] R1  File → Print… → "Package — with cover, sheet index and reports".
        Expected: the same Package box; no "Publication:" row and no folder.
        Note: →

[x] R2  "None", tick "Lighting" and "Lighting Harness"; of the reports
        only "Harness — Lighting Harness", no Infrastructure; Print… → in the macOS
        dialog choose A4 and "Save as PDF" (or print).
        Expected: cover, index, the two sheets fitted onto A4 ("Printed at
        65 % — do not measure"), then the BOM's pages. The index's "Page"
        numbers match. The report pages are pictures of the report (sharp
        at normal size; their text cannot be selected).
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
