# Sheet Tabs and Split View — Hand Test List

Covers sheets opened as tabs, the open-sheet marks in the Sheet tree, the
layouts (one sheet, left | right, top / bottom, four quadrants), moving tabs
between areas, other sheets following a change, and found items shown in
every visible area. Design log sections 101 (decisions) and 102.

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

Test project: Phase 7/testProject/Phase7bDemo.dhelms
(any project works; nothing here changes the project unless you edit)

Sheets in the demo: Power & Signals, Lighting (logical); Engine Harness,
Body Harness, Lighting Harness (harness sheets).


===========================================================================
A. OPENING AND TABS
===========================================================================

[ ] A1  Open the project.
        Expected: no sheet is open; the drawing area says "Open a sheet from
        the Sheet tree". The Draw menu tools are greyed out.
        Note: →

[ ] A2  Click "Power & Signals", then "Engine Harness" in the Sheet tree.
        Expected: two tabs above the drawing, "Power & Signals" (with its &)
        and "Engine Harness", the second in front. In the Sheet tree both end
        in "•"; Engine Harness is also bold.
        Note: →

[ ] A3  Zoom into a corner of Power & Signals, switch to Engine Harness and
        back (tab or Sheet tree).
        Expected: Power & Signals is still zoomed into that corner.
        Note: →

[ ] A4  Click "Power & Signals" in the Sheet tree again.
        Expected: its tab comes to the front; no second tab.
        Note: →

[ ] A5  Drag a tab left / right along the tab bar.
        Expected: the tabs change order.
        Note: →

[ ] A6  Close the front tab with its ×, then the other with Cmd+W.
        Expected: after the first, the other tab is active. After the last,
        the hint is back, the "•" marks are gone and nothing was deleted (the
        sheets are still in the tree; reopen one to check).
        Note: →

[ ] A7  Rename an open sheet in the Sheet tree; delete another open sheet.
        Expected: the tab shows the new name; the deleted sheet's tab closes.
        Note: →


===========================================================================
B. AREAS
===========================================================================

[ ] B1  Open Power & Signals and Engine Harness. Right-click the Engine
        Harness tab → Move to Right.
        Expected: two areas side by side: Power & Signals on the left,
        Engine Harness on the right. The active area has a blue outline.
        View → Sheet Layout shows "Left | Right" ticked.
        Note: →

[ ] B2  Click into the left drawing, then the right one.
        Expected: the blue outline moves with the click; the status bar and
        the Draw menu follow (logical tools left, harness tools right).
        Note: →

[ ] B3  Open "Lighting" from the Sheet tree while the right area is active.
        Expected: it opens as a new tab in the right area.
        Note: →

[ ] B4  Drag the Lighting tab down out of its bar and drop it on the left
        area.
        Expected: it moves to the left area and becomes the active sheet.
        Note: →

[ ] B5  View → Sheet Layout → Top / Bottom, then Four Quadrants. Move a tab
        to Bottom Right (right-click → Move to Bottom Right).
        Expected: the areas rearrange; empty areas show the hint. In small
        areas the minimap (bottom right) is smaller than before.
        Note: →

[ ] B6  View → Sheet Layout → Left | Right, then One Sheet.
        Expected: tabs of areas that go away move into the remaining ones
        (bottom right → right); with One Sheet all tabs are together.
        Note: →

[ ] B7  One Sheet layout, right-click a tab → Move to Left.
        Expected: Left | Right with that tab on the left and all other tabs
        on the right.
        Note: →

[ ] B8  Quit and start the program again; open the project.
        Expected: no sheet is open; the last layout is kept (empty areas).
        Note: →


===========================================================================
C. THE OTHER SHEETS FOLLOW A CHANGE
===========================================================================

[ ] C1  Power & Signals left, Engine Harness right. On the left, set a
        different wire type on W001 (Draw → Wire Type, T).
        Expected: within about half a second the harness sheet on the right
        shows it: the wiring tables of X1 and A1 list the new type.
        Note: →

[ ] C2  On the right (Engine Harness), type a new length for S1 (segment
        properties).
        Expected: the left sheet is unaffected; the Wire List / wiring
        tables show the new length.
        Note: →

[ ] C3  With Body Harness in a hidden tab (behind another tab), change
        something it shows (e.g. a wire type of W003 on the logical sheet).
        Then bring the Body Harness tab to the front.
        Expected: it shows the change.
        Note: →

[ ] C4  Open two sheets without changing anything, close the project.
        Expected: no "Save changes?" question (just looking is not an edit).
        Note: →


===========================================================================
D. FOUND ITEMS IN EVERY VISIBLE AREA
===========================================================================

[ ] D1  Power & Signals left, Engine Harness right. Device Tree: double-
        click X1's own row.
        Expected: X1 selected and centred on the left (its target sheet,
        now active) AND on the right harness sheet.
        Note: →

[ ] D2  Device Tree: double-click X1's row under Engine Harness; then a
        wire row (W001).
        Expected: X1 on the harness sheet (target) and on the logical sheet;
        W001 as its route (S1 + S2) on the right and the wire on the left.
        Note: →

[ ] D3  Cmd+click X1 on the left sheet.
        Expected: the Device Tree highlight as before, and X1 selected on
        the right sheet as well.
        Note: →

[ ] D4  Navigator → BOM → Engine Harness → double-click the X1 piece.
        Expected: X1 on the harness sheet and on the logical sheet.
        Note: →

[ ] D5  Press Escape.
        Expected: the selection is gone on both sheets.
        Note: →

[ ] D6  View → Show Found Items in → Target Sheet Only; repeat D1.
        Expected: only the target sheet shows X1; the right one stays as it
        was. Switch back to All Visible Areas.
        Note: →

[ ] D7  Put a third sheet in front of Engine Harness in the right area
        (Engine Harness hidden behind it); repeat D1.
        Expected: the hidden Engine Harness tab is not touched (bring it
        forward: no new selection, not re-centred).
        Note: →

[ ] D8  With Power & Signals visible in one area, Navigator → Nets → double-
        click a net on it while another sheet is active.
        Expected: the visible Power & Signals is used (no new tab).
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — look of the tabs, outline, marks; anything clumsy
---------------------------------------------------------------------------

→
