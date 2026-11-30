# Phase 11o — Harness Turning by Hand, Tool Strip, Settings and Templates - Hand Test List

Three parts built together on 2026-11-23: turning items by hand on a harness
sheet (design log §177), the tool strip under the title bar (§178), and
settings files and project templates (§179). Not covered: a tool strip in
the Database Editor (decided for later, not built).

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

1. Install the new app (dist/Dendrite-HELMS-0.1.0.dmg, Replace). File
   version 40: files saved with it do not open in the app installed before.
2. Work on a COPY of a project of yours with a harness sheet, or on
   Phase 11/testProject/Phase11n1bDemo.dhelms.

===========================================================================
H. TURNING ITEMS BY HAND ON A HARNESS SHEET (§177)
===========================================================================

[ ] H1  On a harness sheet, select a connector shown by its top view (or a
        test contact) and press R.
        Expected: nothing turns; the status bar says Sheet → Orient Items by
        Hand lets you turn them with R, Y and X.
        Note: →

[ ] H2  Sheet → Orient Items by Hand (tick it).
        Expected: nothing moves or turns — every item keeps its look.
        Note: →

[ ] H3  Select the item, press R, then Y, then X.
        Expected: R turns it 90° clockwise; Y mirrors it left / right; X top /
        bottom (a top view also shows its other face). Edit → Undo takes back
        one press at a time ("Rotate" / "Mirror").
        Note: →

[ ] H4  Right-click the item.
        Expected: Rotate (R), Mirror Left / Right (Y), Mirror Top / Bottom (X).
        Note: →

[ ] H5  Drag the node at the far end of its segment.
        Expected: the item does NOT turn any more — it stays as you turned it.
        Note: →

[ ] H6  Untick Orient Items by Hand; tick it again.
        Expected: unticked, items face their segments again; ticked again,
        your hand turns come back.
        Note: →

[ ] H7  Save, close, reopen.
        Expected: the tick and every hand turn are kept.
        Note: →

[ ] H8  On a harness sheet, hold Shift and left-drag a box around a few
        connectors / breakout points; then Shift+click one of them.
        Expected: the box selects everything inside it; Shift+click takes one
        out (or adds one). Dragging one of the selected moves them all;
        segments stretch along.
        Note: →

[ ] H9  Open your E30 project, sheet "e30 Test Harness" (the sets TP1 … TP6
        are on it).
        Expected: the segments now carry wires (select one: the status bar
        lists them); TP1's wiring table lists TP1.1 … TP1.4 with their wires
        and what each sits on; the sets are drawn as boxes. The wire list no
        longer says "TP1.2 not on the harness sheet".
        Note: →

===========================================================================
T. THE TOOL STRIP (§178)
===========================================================================

[ ] T1  Look under the menu bar.
        Expected: one row of icons: New, Open, Save | Undo, Redo | the
        drawing tools | Rule Check, Export PDF | Database Editor, Project
        Navigator. Hovering shows the name and key ("Wire (W)").
        Note: →

[ ] T2  Open a logical sheet, then a harness sheet.
        Expected: the drawing tools swap (Wire, Net Label … ↔ Segment,
        Breakout Point …).
        Note: →

[ ] T3  Click the Wire icon (or press W).
        Expected: the Wire button stays pressed while drawing; Esc / Select
        pops it back up.
        Note: →

[ ] T4  Are the icons clear? Note any that should look different.
        Note: →

[ ] T5  Right-click the strip → Customize Tool Strip…; add "Print…" and
        "Project Settings…", move them with ▲▼, add a separator, OK.
        Expected: Print shows a printer icon; Project Settings… shows as a
        text button. Reset to Standard brings back the standard set.
        Note: →

[ ] T6  Right-click a button → Remove from Tool Strip; quit and restart.
        Expected: it is gone, also after the restart (kept per user).
        Note: →

[ ] T7  View → Show Tool Strip (untick, tick).
        Expected: the strip hides and comes back; kept after a restart.
        Note: →

===========================================================================
S. SETTINGS FILES AND TEMPLATES (§179)
===========================================================================

[ ] S1  File → Export Settings…, all three groups ticked, save it.
        Expected: a file "<project> settings.dhsettings". (Open it in a text
        editor: no Claude Code key and not your name in it.)
        Note: →

[ ] S2  Open another project (a copy), File → Import Settings…, choose it.
        Expected: a window lists, per group, what would change ("Wire grid
        (mm): 2.5 → 2.0" …); Personal preferences is unticked.
        Note: →

[ ] S3  OK, then Edit → Undo.
        Expected: the settings are applied; Undo takes the project part back
        in one step ("Import Settings").
        Note: →

[ ] S4  Save a project, then File → Save as Template….
        Expected: a template file; opening it shows the library and settings,
        no sheets, no items.
        Note: →

[ ] S5  File → New Project from Template…: choose the template, then a new
        file name.
        Expected: a new project with that library, standards and company
        frame, and one empty logical sheet.
        Note: →

===========================================================================
D. DATABASE EDITOR (added 2026-11-24)
===========================================================================

[ ] D1  Data → Database Editor, choose a device, Edit…, then Save. Again with
        Cancel; also Edit Pin Table… and Edit Parts….
        Expected: each time the Database Editor stays in front with the same
        component chosen (it no longer goes behind the main window).
        Note: →

[ ] D2  Data → Database Editor.
        Expected: Device, Connector, Wire … are collapsed. Open Connectors,
        switch to another tab and back (or close and reopen the editor):
        Connectors is still open. Type a name in the search: its group opens;
        clear the search: back as you had it.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
