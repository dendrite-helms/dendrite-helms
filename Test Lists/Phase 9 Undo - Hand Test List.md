# Phase 9 — Undo and Redo — Hand Test List

Covers Edit → Undo / Redo / History: one user action is one step, the
drawing and the library share one history, Save keeps it, closing the
project ends it. Design log section 147.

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

Use Phase 9/testProject/Phase9UndoDemo.dhelms (project "Phase 9 Undo
Demo": a copy of Phase8c3cDemo, which stays unchanged), sheet "Devices
8c-3". Close without saving when you are done (or to repeat a test). On a Mac the keys
are Cmd+Z and Shift+Cmd+Z.

If a step in the menu reads just "Undo Edit", please note what you had done:
that action has no name of its own yet.

===========================================================================
B. BASICS
===========================================================================

[x] B1  Open the project and the sheet; do nothing else. Look at Edit.
        Expected: "Undo" and "Redo" are grey, History is grey; the title
        shows no unsaved mark.
        Note: →

[x] B2  Draw a wire between two free pins. Edit menu.
        Expected: "Undo Draw Wire". Ctrl+Z: the wire is gone, status bar
        "Undone: Draw Wire", the menu now offers "Redo Draw Wire".
        Ctrl+Shift+Z: the wire is back, same route.
        Note: →

[x] B3  Drag A10 somewhere else (its connectors, cables and the wires on
        X60 / X61 follow). Undo.
        Expected: ONE step "Undo Move" puts everything back exactly — the
        device, its parts, every wire route.
        Note: →

[x] B4  Select a wire and a connector together, Delete. Undo.
        Expected: one step "Undo Delete"; both are back, the wire still
        attached, its net name and wire ID as before.
        Note: →

[x] B5  Place a new PUMP-KIT from the library (it comes with its parts).
        Undo, then look at the Device Tree.
        Expected: "Undo Place Item" removes the device and all its parts
        from the sheet and from the Device Tree. Redo brings all back.
        Note: →

[x] B6  Rotate a connector (R), resize a device box by a grip, drag a pin
        circle to another side. Undo three times.
        Expected: "Rotate / Flip", "Resize", "Move Pin" — each undone on
        its own, wires following back.
        Note: →

===========================================================================
H. HISTORY, SAVE, CLOSE
===========================================================================

[x] H1  Do four different things. Edit → History.
        Expected: the four steps by name below "— now —", the latest on
        top. Choose the third from the top: three steps are undone at
        once; History now shows them as "Redo: …" above "— now —".
        Choosing the top Redo entry brings all three back.
        Note: →

[x] H2  Undo two steps, then draw a new wire.
        Expected: Redo is grey — what was undone cannot be redone after a
        new edit.
        Note: →

[x] H3  Make an edit, Save (the unsaved mark goes), then Undo.
        Expected: the edit is taken back although it was saved; the title
        shows the unsaved mark again. (Save now to keep it undone, or Redo.)
        Note: → I don't see an unsaved mark at all even when saved or not saved.
        (Fixed 2026-11-10: on a Mac the mark was only the small dot in the
        red close button. The title now also says "— Edited". Re-test R1.)

[x] H4  Make edits, switch between sheet tabs, open another sheet, wait a
        few seconds, come back.
        Expected: no extra steps appear in History from looking around.
        Note: →

[x] H5  With two sheets side by side (View → Sheet Layout), edit one sheet
        and undo.
        Expected: both sheets show the undone state.
        Note: →

[x] H6  Close the project and open it again.
        Expected: Undo is grey — the history ended with closing.
        Note: →

===========================================================================
P. PANELS, DIALOGS, LIBRARY
===========================================================================

[x] P1  Properties panel: change a designation (X62 → X99), press Enter.
        Undo.
        Expected: one step; sheet, Device Tree and panel show X62 again
        (the panel empties — click the item to see it).
        Note: → Undo works, but changing a designation from properties 
        does not reflect the change on the sheet. Only when I press undo
        and the propreties closes the name changes even though I applied
        the changes.
        (Fixed 2026-11-10: the sheet now shows the new designation as soon
        as it is applied, the item's parts too. Re-test R2.)

[x] P2  Wire Properties…: change type and colour, OK. Undo.
        Expected: one step "Undo Wire Properties" restores both.
        Note: →

[x] P3  Device Tree: rename a wire ID; delete an item there. Undo each.
        Expected: each is one step and comes back complete.
        Note: →

[x] P4  Sheets: New Sheet, Rename Sheet, Delete Sheet (one with content).
        Undo each.
        Expected: an undone New Sheet closes its tab and leaves the sheet
        list; an undone Delete brings the sheet back with everything on it.
        Note: →

[x] P5  Move to Harness ▸ … for a connector with wires. Undo.
        Expected: one step "Undo Move to Harness"; the connector and its
        wires are in the old harness again (Device Tree).
        Note: →

[x] P6  Database Editor: edit a component (rename it), then add a pin in
        the Pin Table. Undo twice from the main window's Edit menu.
        Expected: "Pin Table" and "Edit Component" undone; the Database
        Editor shows the old state; placed items of that component on the
        sheet redraw.
        Note: →

[x] P7  Harness sheet "Pump Harness 8c-3": move a node, add a segment.
        Undo.
        Expected: each undone ("Edit Harness Sheet" or "Edit"); lengths
        in the Segment Report follow.
        Note: →

[x] P8  Undo inside a text field (rewritten 2026-11-10). Ctrl+Z means two
        things: while the cursor is in a text field it should take back
        your typing in that field; otherwise it takes back a project step.
        Steps: draw a wire (so there is a step to undo). Click an item,
        click into its Designation field in the Properties panel and type
        "abc" behind the name — do NOT press Enter or Apply. Press Ctrl+Z
        while the cursor is still in the field.
        Expected: "abc" disappears from the field; the wire you drew is
        still on the sheet.
        Note: →

===========================================================================
S. SPEED AND SAFETY
===========================================================================

[x] S1  Undo of a big selection (rewritten 2026-11-10). A selection box
        exists: hold Shift and drag over empty sheet (a plain drag pans the
        sheet). Shift+click adds or removes single items.
        Steps: Shift+drag a box round A10, its connectors and the wires
        there; drag the selection somewhere else; Undo.
        Expected: everything is back in one step, in well under a second;
        say so if the redraw is noticeably slow or flickers.
        Note: →

[x] S2  Undo and Redo twenty steps back and forth, then run the design
        rule check and look at the BOM.
        Expected: no new warnings, the same BOM as before.
        Note: →

===========================================================================
R. RE-TESTS (fixes of 2026-11-10)
===========================================================================

[x] R1  The unsaved mark. Open the project: the title reads "Phase 9 Undo
        Demo — Dendrite HELMS…". Draw a wire.
        Expected: within a second the title reads "Phase 9 Undo Demo —
        Edited — …". Save: "— Edited" goes. Undo: it is back.
        Note: →

[x] R2  Properties panel: change a designation (X62 → X99), Apply. Then
        the same for A10 (→ A12).
        Expected: the sheet shows X99 at once; for A12 its parts read
        A12-X1, A12-X2, A12-X3 at once. Undo puts the old names back.
        Note: → It seems like the text box is no longer highlighted when
        I click on it. Still works normally but not highlighted.

===========================================================================
N. HISTORY PANEL, WHAT WAS CHANGED, ENTER (added 2026-11-10)
===========================================================================

[ ] N1  Look below the Properties panel.
        Expected: a panel "History" with one row, "Project opened", in
        bold. (If it is not there: Edit → Show History Panel. If it sits
        somewhere odd, drag it by its title under Properties.)
        Note: →

[ ] N2  Drag A10; draw a wire between two free pins; rename X62 to X99 in
        Properties; delete a connector.
        Expected: four rows above "Project opened", the latest on top and
        bold, each saying what was changed — "Move — A10", "Draw Wire —
        W…" (the new wire's ID), "Edit Properties — X99", "Delete — X…".
        A10's parts (A10-X1 …) are not listed separately.
        Note: →

[ ] N3  Click the row "Move — A10".
        Expected: the three steps above it are undone at once; they stay
        in the list in grey italics; "Move — A10" is bold. Click the top
        grey row: all three are redone. Click "Project opened": everything
        is undone.
        Note: →

[ ] N4  Do other things — sheets (new, rename, delete), Move to Harness,
        Wire Properties, a library edit, a harness sheet edit — and read
        the rows.
        Expected: each row names the right thing. Please note rows that
        say only "Edit", name the wrong thing, or name nothing where you
        would expect a name.
        Note: →

[ ] N5  Properties panel: type a new designation and press Enter (not the
        button). Same for the Location note; on a selected wire, type a
        Load current and press Enter.
        Expected: applied at once, as with the Apply button; the sheet
        shows the new designation.
        Note: →
