# Phase 7c — Hand Test List: Exports

Covers File → Export Reports… and the Navigator's Export… buttons: the BOM
and Manufacturing workbooks per harness, the Infrastructure workbook, Excel /
CSV / PDF, the company name and logo, and the new NOT_IN_HARNESS design rule.
Design log sections 105 (decisions) and 106.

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

Test project: Phase 7/testProject/Phase7cDemo.dhelms (a NEW file; your
Phase7bDemo.dhelms is untouched and can be exported too). It is the 7b demo
built fresh, plus: the project is named "Phase 7c Demo", and a demo company
name ("Dendrite Demo Engineering (demo)") and logo are already set, so the
exports show them straight away.

Exports go to an "Exports" folder next to the project file unless you
choose another one. Have a logo file ready (PNG, JPEG or SVG) for A2.


===========================================================================
A. COMPANY NAME AND LOGO (per project)
===========================================================================

[ ] A1  File → Project Settings…
        Expected: a "Company (shown on exported BOMs and reports)" group with
        Company name ("Dendrite Demo Engineering (demo)"), the demo logo,
        Choose Logo…, Remove.
        Note: →

[ ] A0  Project Settings → Project name (top): it says "Phase 7c Demo".
        Change it, e.g. to "Phase 7 Demo" → OK. (In Phase7bDemo it still says
        "Phase 6 Demo" — rename it the same way.)
        Expected: the window title shows the new name at once; exports use it
        (file names, "Project: …" in the headers). Save, reopen: kept. An
        empty name is refused.
        Note: →

[ ] A2  Type a company name; Choose Logo… → your logo (try an SVG too) → OK.
        Reopen Project Settings.
        Expected: name and logo preview kept. Save the project, close and
        reopen it: still there (the logo is stored in the project file).
        Note: →


===========================================================================
B. THE EXPORT DIALOG
===========================================================================

[ ] B1  Open the Engine Harness sheet; File → Export Reports… (Cmd+E).
        Expected: "Harness — Engine Harness" ticked; BOM and Manufacturing
        ticked; Excel chosen; "Include what each BOM line counts" ticked;
        Folder …/Exports; "2 files will be written."
        Note: →

[ ] B2  Tick Body Harness too; switch to CSV, then PDF, then Excel.
        Expected: the file count follows (4 Excel; 18 CSV — one per
        worksheet; 4 PDF). With CSV the "Include …" box unticks itself,
        with Excel / PDF it ticks again.
        Note: →

[ ] B3  Navigator → BOM tab → choose "Harness — Lighting Harness" → Export….
        Then choose "Infrastructure — all devices" → Export….
        Expected: the dialog opens with Lighting Harness ticked; then with
        Infrastructure ticked. Wire List and Segments tabs have Export… too.
        Note: →

[ ] B4  Export Engine Harness as Excel.
        Expected: "2 files written to …" with Open Folder (opens Finder):
        "‹Project› – Engine Harness – BOM – ‹date›.xlsx" and
        "… – Manufacturing – ‹date›.xlsx".
        Note: →

[ ] B5  Export the same again.
        Expected: asked "2 of these files already exist … Replace them?";
        Cancel writes nothing.
        Note: →


===========================================================================
C. THE BOM WORKBOOK (open in Excel)
===========================================================================

[ ] C1  Open the BOM workbook.
        Expected: worksheets Components and Wire List. At the top: company
        name, "Harness BOM — Engine Harness", "Project: … Exported: …",
        your logo top right. Row 5 is the header and stays visible when
        scrolling.
        Note: →

[ ] C2  Components.
        Expected: bold shaded category rows (Connectors, Wires, Terminals,
        Seals, Cavity plugs, Accessories); the counted pieces under each line
        can be folded with the +/− at the left. Wire lines give the total
        length per wire type (e.g. FLRY-B-0.5-BK 1150 mm). Lines with a note
        are amber.
        Note: →

[ ] C3  Wire List.
        Expected: one row per wire (W001 …) with From, To, Kind (Jumper),
        Wire type, mm², Colour, Length, Length source, Capacity, Current,
        Voltage drop. Numbers are numbers (you can sum the Length column).
        Note: →

[ ] C4  Print preview of a worksheet.
        Expected: landscape, fitting the page width, the header row repeated
        on every page.
        Note: →


===========================================================================
D. THE MANUFACTURING WORKBOOK
===========================================================================

[ ] D1  Open the Manufacturing workbook (Engine Harness).
        Expected: Wire List, Connector Pin Table, Unconnected Pins,
        Unassigned, Connections, Design Rules, Segments.
        Note: →

[ ] D2  Connector Pin Table.
        Expected: every cavity of X1 and X7: wire, net, mm², colour,
        terminal, seal (SEAL-DT-GN (demo)), To (e.g. A1:3), length; X7:2
        "empty — cavity plug PLUG-DT-SZ16 (demo)"; the X7 jumper "200
        (verify)" noted in amber. (A loose wire end shows "not connected".)
        Note: →

[ ] D3  Body Harness: Connector Pin Table, Unconnected Pins and Unassigned.
        Expected: W004 noted "no wire type; no terminal; seal: wire diameter
        missing"; X2:2 "empty — cavity plug PLUG-DT-SZ16 (demo)"; Unassigned
        lists the wire without type, the ends without terminal and the seal
        that cannot be chosen.
        Note: →

[ ] D4  Connections and Design Rules.
        Expected: Connections: each net of the harness with all its pins (on
        any sheet), its wires and sheets. Design Rules: the findings of this
        harness's sheet and the logical-sheet findings naming its nets or
        connectors — not those of other harnesses.
        Note: →

[ ] D5  Segments.
        Expected: each segment with From, To, Length, the wire count and the
        wire IDs; a segment without length in amber ("not set").
        Note: →


===========================================================================
E. INFRASTRUCTURE, CSV, PDF
===========================================================================

[ ] E1  Export Infrastructure (Excel).
        Expected: one workbook "‹Project› – Infrastructure – ‹date›.xlsx" with
        All Devices plus Engine Bay and Dashboard (empty sections left out);
        designations nested under each device line, e.g. K1 (Engine Bay).
        Note: →

[ ] E2  Export Engine Harness as CSV; open "… – BOM – Components – ….csv" in
        Excel (double-click).
        Expected: columns split correctly (semicolons), Ø and ² shown right,
        decimals with a comma (e.g. 1,15 with the BOM length unit set to m), a Category
        column first; only the totals (no pieces) unless "Include …" was
        ticked (then a Level column: line / piece).
        Note: →

[ ] E3  Export Engine Harness as PDF; open both PDFs.
        Expected: A4 landscape; logo, company name, workbook title and
        project at the top; "Exported ‹date›" and "page x of y" at the
        bottom; one section per worksheet; amber lines; pieces indented;
        nothing cut off (long text wraps).
        Note: →


===========================================================================
F. DESIGN RULE — IN NO HARNESS
===========================================================================

[ ] F1  Navigator → Warnings → Run DRC (or Sheet → Run Design Rule Check)
        on Power & Signals.
        Expected: NOT_IN_HARNESS: "5 wires (W006, W007, W008, W009, W010) in
        no harness — not counted in any harness BOM …". (W005, between two
        harnesses, is a HARNESS warning instead.)
        Note: →

[ ] F2  Assign one of those wires / connectors to a harness; run DRC again.
        Expected: it is no longer listed (the warning goes once none is
        left).
        Note: →

[ ] F3  (Fix found while exporting) Open your Phase7bDemo.dhelms and look at
        the wires on Lighting (the ones split when a port was disconnected).
        Expected: no two different wires have the same ID any more (one of
        the former W016 parts has a new number).
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — layout of the workbooks and PDFs, what manufacturing or
purchasing would want differently
---------------------------------------------------------------------------

→
