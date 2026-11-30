# Workflow Requests — Hand Test List

Covers the requests of 2026-10-09: sheet folders, multi-selection in the
Device Tree, the start window with recent projects, and Clear Highlight.
Design log sections 86–89.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting
(e.g. "S3 failed").

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Any project works; Phase 6/testProject/Phase6cDemo.dhelms has several
sheets and harnesses. Nothing here changes the file format.


===========================================================================
S. SHEET FOLDERS (section 86)
===========================================================================

[ ] S1  Sheets panel: click "＋ Folder", name it "Harness Sheets".
        Expected: a bold 📁 Harness Sheets row.
        Note: →

[ ] S2  Drag "Engine Harness" onto the folder, then "Body Harness".
        Expected: both now sit inside it (indented). Dropping ON a sheet is
        not possible, only above / below it.
        Note: →

[ ] S3  Right-click "Lighting Harness" → Move to Folder ▸ Harness Sheets.
        Expected: it moves in, last.
        Note: →

[ ] S4  Drag sheets up and down inside the folder, and the folder itself
        above the logical sheets.
        Expected: the order is kept exactly as dropped.
        Note: →

[ ] S5  Collapse the folder (its arrow). Do something that refreshes the
        list (e.g. rename a sheet). Then double-click a wire in the Device
        Tree whose sheet is inside the folder.
        Expected: the folder stays collapsed after the refresh; jumping to
        a sheet inside it opens the folder.
        Note: →

[ ] S6  Right-click the folder → New Folder Inside…, then drag a sheet into
        the new sub-folder.
        Expected: nested folders. Move to Folder shows "Harness Sheets /
        <sub-folder>".
        Note: →

[ ] S7  Select the folder and click "＋ New Sheet" (or right-click → New
        Sheet in This Folder…).
        Expected: the new sheet appears inside that folder.
        Note: →

[ ] S8  Right-click the folder → Rename Folder…, then Delete Folder.
        Expected: renamed; on delete only the folder goes — its sheets and
        sub-folders move up a level.
        Note: →

[ ] S9  Save, close and reopen the project.
        Expected: folders, nesting and order as you left them.
        Note: →

[ ] S10 Cmd+click (or Shift+click) three sheets.
        Expected: all three selected; none of them opens while selecting.
        A plain click still opens a sheet.
        Note: →

[ ] S11 With the three selected: drag them onto a folder. Then select them
        again → right-click one → Move 3 Sheets to Folder ▸ (top level).
        Expected: all three move each time, in the same order, and stay
        selected. Rename / Delete Sheet are greyed out for a multi-selection.
        Note: →


===========================================================================
M. MULTI-SELECTION IN THE DEVICE TREE (section 87)
===========================================================================

[ ] M1  Device Tree → a harness → Wires. Click one wire, Shift+click
        another (or Cmd+click several).
        Expected: several rows selected.
        Note: →

[ ] M2  Right-click one of the selected wires → Loom (all n) ▸ New Loom…,
        name it.
        Expected: all selected wires move into the new loom. The rows stay
        selected.
        Note: →

[ ] M3  With them still selected → Loom (all n) ▸ Not in a loom; then
        Harness (all n) ▸ another harness, and back to Automatic.
        Expected: applied to every selected wire.
        Note: →

[ ] M4  Select wires from two different harnesses → right-click.
        Expected: "Loom (the wires must all be in one harness)", disabled.
        Note: →

[ ] M5  Select two or three connectors (Cmd+click) → right-click → Delete n
        instances….
        Expected: one question listing them; on Yes they disappear from the
        tree AND from the open sheet.
        Note: →

[ ] M6  Select some connectors and press Delete (or Backspace) in the
        Device Tree.
        Expected: the same question.
        Note: →

[ ] M7  Select a wire and a connector together → right-click.
        Expected: only a greyed note "Select only wires, or only components…".
        Note: →


===========================================================================
R. START WINDOW AND RECENT PROJECTS (section 88)
===========================================================================

[ ] R1  Open two or three projects one after the other, then quit and
        start Dendrite again.
        Expected: the start window lists them, newest first, with their
        folder and last-modified time.
        Note: →

[ ] R2  Double-click one (or select + Open).
        Expected: it opens.
        Note: →

[ ] R3  File → Open Recent ▸.
        Expected: the same list; choosing one opens it (asks to save the
        current one first if it has changes). "Clear List" empties it.
        Note: →

[ ] R4  Rename or move a listed project in Finder, then File → Start
        Window….
        Expected: that entry is grey "not found"; Open is disabled for it;
        Remove from List takes it out.
        Note: →

[ ] R5  In the start window untick "Show this window when Dendrite starts",
        restart.
        Expected: no start window. File → Start Window… still shows it;
        tick the box again there.
        Note: →

[ ] R6  Start window → New Project… / Open Other… / Continue without a
        Project.
        Expected: the New Project dialog / a file dialog / an empty window.
        Note: →


===========================================================================
H. CLEAR HIGHLIGHT (section 89)
===========================================================================

[ ] H1  Double-click a wire in the Device Tree (it is selected on its
        sheet). Now left-drag the sheet to move it, and zoom with the
        wheel.
        Expected: the wire stays highlighted.
        Note: →

[ ] H2  Cmd+click a connector on the sheet (it lights up yellow in the
        Device Tree). Drag the sheet.
        Expected: the yellow highlight stays.
        Note: →

[ ] H3  Press Escape (or View → Clear Highlight).
        Expected: nothing selected on the sheet, no yellow row, no selected
        row in the Device Tree. Status bar: "Highlight cleared."
        Note: →

[ ] H4  Click in the Device Tree (to give it focus), then Escape.
        Expected: also clears the highlight.
        Note: →

[ ] H5  Press W and start a wire, then Escape.
        Expected: Escape ends the wire tool (as before) — it does not act as
        Clear Highlight.
        Note: →

[ ] H6  A plain click (no drag) on empty canvas.
        Expected: still clears the selection, as before.
        Note: →


===========================================================================
I. TRACKPAD AND MOUSE WHEEL (section 108)
===========================================================================

[ ] I1  Zoom into a sheet. Two fingers up / down, then left / right on the
        trackpad.
        Expected: the sheet moves in the direction you scroll (as in any
        document, following your macOS scroll direction setting); the zoom
        stays.
        Note: →

[ ] I2  Hold Shift and scroll up / down with two fingers.
        Expected: zooms in / out smoothly, around the pointer.
        Note: →

[ ] I3  (If you have a mouse with a wheel) roll the wheel.
        Expected: zooms one step per notch, as before.
        Note: →

[ ] I4  Harness sheets and every area of a split view.
        Expected: the same behaviour everywhere.
        Note: →


===========================================================================
J. WIRE IDS AND LOOMS (section 110)
===========================================================================

[ ] J1  Double-click a wire → Wire Properties: change "W001" in the Wire
        field to e.g. W020A → OK.
        Expected: the new ID shows on the wire's label, in the Device Tree,
        the wiring table, the Navigator (Nets, Wire List, BOM pieces) and
        the exports.
        Note: →

[ ] J2  Give another wire the same ID, or the automatic ID of a third wire
        (e.g. W002).
        Expected: refused: "Another wire is already called …".
        Note: →

[ ] J3  Clear the Wire field → OK.
        Expected: the wire gets its automatic ID (W001) back.
        Note: →

[ ] J4  Device Tree: right-click a wire → Rename Wire….
        Expected: the same as J1, from the tree.
        Note: →

[ ] J5  Device Tree, a harness with a loom (right-click a wire → Loom → New
        Loom… if needed): select two wires of that harness and drag them
        onto the loom.
        Expected: they move under the loom. Drag one onto the harness's
        "Wires" group: it leaves the loom.
        Note: →

[ ] J6  Try dragging a wire onto a loom of another harness, or onto a
        connector; try dragging a connector row, or a cable's conductor.
        Expected: no drop is possible (forbidden cursor); nothing changes.
        Note: →

[ ] J7  (section 112) Drag a wire slowly over a loom and over the wires
        already in it, then over the harness's Wires group.
        Expected: a blue line shows where it goes and the loom (or Wires
        group) it joins is lit; dropping between a loom's wires puts it in
        that loom. Over a connector or another harness: no line.
        Note: →

[ ] J8  (section 113) Device Tree → "Wires not in a harness": drag W006
        (K1 → F1) onto Engine Harness (its row, Wires group or a loom). Then
        drag W012 there.
        Expected: W006 joins the Engine Harness (into the loom if dropped on
        one). W012 is not moved; a message explains: its ends are X7 (Engine
        Harness) and X6 (Dashboard Harness) — put both connectors in one
        harness, or join the harnesses through inline connectors.
        Note: →


===========================================================================
K. IDS PER HARNESS; RENAME / RENUMBER (section 111)
===========================================================================

[ ] K1  Give a Body Harness wire the ID of an Engine Harness wire (e.g.
        W001) in Wire Properties.
        Expected: allowed — IDs are unique per harness. The same within one
        harness is refused ("Another wire in … is already called …").
        Note: →

[ ] K2  Device Tree → right-click "Body Harness" → Rename Wires….
        Expected: the dialog lists its wires (not cable conductors), order
        "as they are now": W003, W004, W012 → W001, W002, W003. Rename.
        Note: →

[ ] K3  In the dialog try: by connector and cavity; by net; Start with a
        connector; drag a row in the preview; prefix "ENG-", start 100,
        step 10.
        Expected: the New ID column follows each change; Rename gives
        exactly the preview.
        Note: →

[ ] K4  Draw a new wire in a renumbered harness, then Rename Wires… again.
        Expected: the renumbered wires are left out (IDs of their own) and
        the start is the next free number: the new wire becomes W004.
        Note: →

[ ] K5  Choose a pattern that would repeat a kept ID of the same harness.
        Expected: those rows are red, the note says so, Rename is greyed.
        Note: →

[ ] K6  Select two wires → right-click → Rename 2 Wires….
        Expected: only those two, even if they have IDs of their own.
        Note: →

[ ] K7  Assign a connector (with renamed wires) to another harness that has
        the same IDs; run DRC.
        Expected: WIRE_ID_DUPLICATE names both wires; nothing is renamed by
        itself. Messages covering several harnesses show "W001 (Engine
        Harness)" where IDs repeat.
        Note: →

[ ] K8  Right-click a harness → Rename Cables… (or a cable row → Rename
        Cable…).
        Expected: the same dialog for cables (prefix C); a cable ID may repeat
        in another harness; CABLE_ID_DUPLICATE within one.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------
Anything else you noticed (looks, speed, wording, ideas):

→
