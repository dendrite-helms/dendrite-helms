# Phase 11e part 1 Views from STEP — Hand Test List

Covers a connector's or device's views made from its manufacturer's STEP
model (the Views tab in the Database Editor, Import from STEP…), the top
view on the harness block, the pin side view beside it as a second
instance, the 3D Model panel under Properties, and Claude Code importing
views and setting a device's parts. Design log section 163.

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

Open Phase 11/testProject/Phase11e1Demo.dhelms (project "Phase 11e Views
Demo": the project of the 11c part 3 demo, in a new file). In it:

  - the library's DT04-4P has views from your STEP file
    "STEP samples/c-dt04-4p-a-3d.stp": Top, Pin side, Cable side, and its
    3D model;
  - X7 (Engine Harness), X8 (Sheet 9) and X62 (Pump Harness 8c-3) are
    DT04-4P, so they show the top view; X7 also shows its pin side view;
  - every other part has no views and looks as before.

Do the tests in order. To start again: delete Phase11e1Demo.dhelms and
Phase11e1Demo.json and run "python scripts/add_phase11e1_demo.py".

===========================================================================
H. THE HARNESS SHEET
===========================================================================

[ ] H1  Open "Engine Harness".
        Expected: X7 is not a rectangle but the DT04-4P seen from above, at
        real size (about 46 × 21 mm), lying along its segment S3 — the end
        where the wires leave (cable side) is where the segment ends. "X7"
        above the picture, "DT04-4P" below it. X2, X3, X6 are rectangles
        as before.
        Note: →

[ ] H2  Beside X7: "X7 – pin side" with the mating face (wedgelock), a
        dashed line to X7.
        Expected: it can be dragged; selected, a corner handle resizes it
        (e.g. to 200 %); right-click → Reset Size (100 %) / Hide X7 – pin
        side.
        Note: →

[ ] H3  Drag BP1 (the breakout at the other end of S3) around X7 —
        above it, below it, to its left.
        Expected: X7's picture turns so its cable end always faces the
        segment; the dashed line of the pin side view follows X7.
        Note: →

[ ] H4  Right-click X7 → Flip View (other face).
        Expected: the picture is mirrored across the segment (the latch on
        the other side). Undo (Cmd+Z) brings it back.
        Note: →

[ ] H5  Right-click X7 → Hide Pin Side View. Then right-click X7 →
        Show Pin Side View, and Show Cable Side View.
        Expected: hidden; shown again beside X7; the cable side view (the
        rear with the numbered seal holes 1–4) appears below it. Each only
        once — the menu then says "Hide …".
        Note: →

[ ] H6  Select the cable side view, press Delete.
        Expected: only the picture goes; X7, its segment and its wiring
        table stay. Undo brings the picture back.
        Note: →

[ ] H7  Device Tree: find X7 (Engine Harness).
        Expected: under X7 a row "X7  (Engine Harness pin side)" (and
        "… cable side" if still shown). Double-click it: the sheet opens
        and the picture is selected.
        Note: →

[ ] H8  Open "Pump Harness 8c-3" and "Sheet 9".
        Expected: X62 and X8 show the top view too, each turned along its
        own segment. Right-click X62 → Show Pin Side View works there.
        Note: →

[ ] H9  File → Export PDF… → This sheet, on "Engine Harness".
        Expected: the PDF shows X7's top view and pin side view as on
        screen (lines, not a picture: zoom in, they stay sharp).
        Note: →

===========================================================================
L. THE LIBRARY (Data → Database Editor, Ctrl+D)
===========================================================================

[ ] L1  Select DT04-4P. Tab "Views (3)".
        Expected: three small pictures — Top, Pin side, Cable side — each
        with its size in mm; below: "3D model: 14,248 triangles, from
        c-dt04-4p-a-3d.stp …". The tab is there only for connectors and
        devices (look at a wire or a terminal: no Views tab).
        Note: →

[ ] L2  Select DT06-4S (no views). Views tab → Import from STEP…, choose
        "STEP samples/c-dt04-4p-a-3d.stp" (a stand-in: the right STEP for
        DT06-4S is not in the folder).
        Expected: a progress bar for a few seconds (the first time), then
        six pictures, each with a drop-down (Not needed / Top / Pin side
        …) and ↺ ↻ ⇋ buttons. "Model size: 21.7 × 20.4 × 45.9 mm".
        Note: →

[ ] L3  Press Import with nothing named.
        Expected: refused — "Name the Top and Pin side views — a connector
        needs both." Name picture 3 Top and picture 5 Top too → refused,
        "given twice".
        Note: →

[ ] L4  Name picture 3 "Top", turn it ↻ once (it lies long); picture 5 "Pin
        side"; Import.
        Expected: the Views tab shows Top and Pin side; the status bar says
        "… 2 views and its 3D model imported". Undo (Cmd+Z in the main
        window) takes them away again; Redo brings them back.
        Note: →

[ ] L5  Rename… the Pin side view to "Cable side"; Delete it.
        Expected: renamed (only free names offered); deleted after "Delete
        the cable side view of DT06-4S?".
        Note: →

[ ] L6  Select DT06-4S, Copy Views from… → DT04-4P.
        Expected: "DT06-4S's own views are replaced. Go on?" — Yes: it now
        has DT04-4P's three views and 3D model.
        Note: →

[ ] L7  Import from STEP… again on DT04-4P with the same file.
        Expected: "DT04-4P has views already. Importing a STEP model
        replaces its views and its 3D model. Go on?"; the pictures appear at
        once (the file was drawn before). Cancel.
        Note: →

[ ] L8  Import from STEP… with a file that is not a STEP model (rename any
        text file to test.stp).
        Expected: a message that it cannot be read; nothing changes.
        Note: →

[ ] L9  Library → Export Library…, then open a new project and Library →
        Import Library… with that file.
        Expected: DT04-4P in the new project has its views and 3D model.
        Note: →

===========================================================================
M. THE 3D MODEL PANEL (right, under Properties)
===========================================================================

[ ] M1  Click X7 on "Engine Harness" (or X7 in the Device Tree).
        Expected: the 3D Model panel shows the DT04-4P turned three-quarter
        from above; buttons Top, Pin side, Cable side and Fit.
        Note: →

[ ] M2  Drag in the panel; use the mouse wheel; press each button.
        Expected: the model turns and zooms; Top / Pin side / Cable side
        look at it from that side (as the pictures on the Views tab); Fit
        shows it whole again.
        Note: →

[ ] M3  Click X2 (a DT04-2P, no STEP), then a wire, then empty sheet.
        Expected: "DT04-2P: no 3D model — import a STEP file on the part's
        Views tab (Library)."; for the wire and the empty sheet "Select a
        connector or device to see its 3D model."
        Note: →

[ ] M4  In the Database Editor click DT04-4P in the component list.
        Expected: the main window's 3D Model panel shows it.
        Note: →

[ ] M5  Close the panel with its ×; View → Show 3D Model Panel.
        Expected: it comes back under Properties; it can also be dragged
        elsewhere like the other panels.
        Note: →

===========================================================================
C. CLAUDE CODE (Tools → Connect Claude Code…, writing and adding on)
===========================================================================

[ ] C1  Ask Claude Code: "Look at the STEP file STEP samples/c-dt04-4p-a-3d.stp
        and import the views for DT06-4S."
        Expected: it calls step_views (six pictures), then edit with
        import_views (top, pin side, maybe cable side). The Claude Code
        Changes panel shows "DT06-4S: views … and its 3D model, from
        c-dt04-4p-a-3d.stp". One Undo takes it back.
        Note: →

[ ] C2  With "Change existing components" off, ask it to import the views
        for DT04-4P again.
        Expected: refused — DT04-4P has views already and changing is
        switched off.
        Note: →

[ ] C3  Ask: "Add a device EWP-50 (pins +, −, S1, S2) with built-in
        connector X1 = DT04-2P, cable W1 = CABLE-2C 500 mm to a DT06-2S as
        X2 (conductor 1 from + to 1, 2 from − to 2), cable W2 = CABLE-2C
        300 mm with flying leads from S1 and S2." (Use a cable the library
        has.)
        Expected: one change set: the device, then "EWP-50: parts —
        built-in X1; W1 500 mm to X2; W2 300 mm with flying leads". In the
        Database Editor its Parts tab shows them; placed on a logical sheet
        it comes with A?-X1, its cable W1 to X2 and the loose leads of W2.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
