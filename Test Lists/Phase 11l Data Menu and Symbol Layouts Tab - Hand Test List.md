# Phase 11l — Data Menu and Symbol Layouts Tab - Hand Test List

The Database Editor and the Project Navigator now open from a new **Data**
menu. Symbol Layouts is a tab of the Database Editor, and the Library menu's
other items are buttons next to the tabs. Decided in design log §174. Not
covered: how the layouts themselves work (the Symbol Layouts list), and the
icon strip, which is planned but not built.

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

1. Install the new app: quit Dendrite, open `dist/Dendrite-HELMS-0.1.0.dmg`,
   drag Dendrite HELMS onto Applications and choose **Replace**.
2. Open **Phase 11/testProject/Phase11kDemo.dhelms** (any project will do).

To start again, close the project without saving and open it again.

===========================================================================
D. THE DATA MENU
===========================================================================

[ ] D1  Look at the menu bar.
        Expected: File, Edit, View, Draw, Sheet, Project, Tools, **Data** —
        Data is the last one.
        Note: →

[ ] D2  Open the Data menu.
        Expected: two items, **Database Editor** (⌘D) and **Project
        Navigator** (⇧⌘P).
        Note: →

[ ] D3  Click Data → Database Editor, close it; click Data → Project
        Navigator, close it.
        Expected: each window opens. ⌘D and ⇧⌘P still open them too.
        Note: →

[ ] D4  Open the View menu.
        Expected: the two items are no longer at its bottom.
        Note: →

===========================================================================
S. THE DATABASE EDITOR
===========================================================================

[ ] S1  Data → Database Editor.
        Expected: four tabs: Components, Terminal Groups, Module Library,
        **Symbol Layouts**. At the right of the tab row: **New Device…**,
        **Symbols…**, **Import…**, **Export…**, readable, not covering the
        tabs.
        Note: →

[ ] S2  Click each of the four buttons, then Cancel / close what opens.
        Expected: they open what the Library menu opened: the New Device
        steps, the Symbols window, the file choosers for importing and
        exporting a library.
        Note: →

[ ] S3  Click the **Symbol Layouts** tab.
        Expected: the layouts on the left (Connector, Device, Splice, Sheet
        port, Net label), the preview with the sample connector X1 and the
        Text form on the right, as in the old window, without a Close
        button. Everything fits in the window.
        Note: →

[ ] S4  Click the Components tab, then, with the Database Editor in front,
        the menu bar's Library → Symbol Layouts….
        Expected: the editor switches to the Symbol Layouts tab; no extra
        window opens.
        Note: →

[ ] S5  On the Symbol Layouts tab, with the default Connector layout chosen,
        drag the designation's dashed box a little to the right.
        Expected: the connectors on the open sheet move their designation at
        once, as before.
        Note: →

[ ] S6  Change the designation's Size to 150 %.
        Expected: the designations on the sheet grow.
        Note: →

[ ] S7  Click the main window, open Edit.
        Expected: the first item says **Undo Symbol Layout**. Click it: the
        size goes back to 100 % on the sheet and in the tab's form, and the
        move from S5 stays. Undo once more: the designation goes back to its
        old place.
        Note: →

[ ] S8  On the Components tab, pick a connector and choose another layout in
        its **Symbol layout** drop-down (make one first with New… on the
        Symbol Layouts tab if there is only Standard). Go back to the Symbol
        Layouts tab.
        Expected: the count after the layout's name ("(1 component)") is up
        to date.
        Note: →

===========================================================================
M. MOVING TEXTS TOGETHER, AND THE BUTTONS (added 2026-11-19)
===========================================================================

[ ] M1  Look at New Device…, Symbols…, Import…, Export… at the right of the
        tab row.
        Expected: they look exactly like the tabs (Components, Terminal
        Groups …): the same rounded strip, font and height; none of them is
        shown blue. Clicking one opens what it opened before, and the page
        shown (tab) stays the same.
        Note: →

[ ] M2  Symbol Layouts tab, the connector layout. Click the designation's
        dashed box, then ⌘-click the part number's box.
        Expected: both boxes are chosen (highlighted). ⌘-click one again
        unchooses it.
        Note: →

[ ] M3  Instead, drag a box from an empty spot of the preview around both
        texts.
        Expected: both are chosen.
        Note: →

[ ] M4  With both chosen, drag one of them.
        Expected: both move together and stay lined up; the connectors on
        the sheet follow. Both stay chosen afterwards.
        Note: →

[ ] M5  With both still chosen after M4, press the arrow keys.
        Expected: each press moves both by 0.5 mm; with Shift by 0.1 mm.
        Note: →

[ ] M6  Click the main window, Edit → Undo Symbol Layout.
        Expected: the last move is taken back for both texts at once.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
