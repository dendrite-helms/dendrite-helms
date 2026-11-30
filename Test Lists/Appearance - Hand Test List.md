# Appearance — Hand Test List

Covers the Refined style and rolling back to Classic (View → Appearance).
Design log section 91. Comparison pictures: the "UI Proposal" folder.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting.

Test project: Phase 6/testProject/Phase6cDemo.dhelms (nothing is changed in
the file by switching styles — it is a preference of the app).


===========================================================================
U. REFINED STYLE
===========================================================================

[ ] U1  Start the app.
        Expected: Refined is on (View → Appearance ▸ Refined ticked): slate
        component outlines on white, dark-slate wires, a light grid.
        Note: →

[ ] U2  "Power & Signals": look at IGN_FEED, Net2, GND.
        Expected: no green boxes — one line just above the wire: the net name
        in teal, then in grey the wire ID and type ("W001 · 1.0mm²-RD", no
        "WIRE-"); a short "/" tick across the wire where the label sits. A
        wire passing behind the text does not run through it. Net2-style
        names (shown, not named) are italic.
        Note: →

[ ] U3  Click a label, a wire and a component.
        Expected: selection shows in blue (soft blue background on labels).
        Drag a label: it moves as before; double-click renames it.
        Note: →

[ ] U4  The TO_LIGHTS port (bottom right).
        Expected: a slim outlined connector with "TO_LIGHTS" inside and
        "LIGHT_FEED" in grey; pointed end away from the wire (direction out).
        Edit it (double-click) to direction In / Both: the point moves to the
        wire side / both ends. Rotate it (R): text stays upright.
        Note: →

[ ] U5  Sheets panel and Device Tree.
        Expected: small line icons instead of emoji (folders, sheets, harness
        sheets, harnesses, connectors, wires, looms…); "New Sheet", "Folder",
        "Section", "Harness" buttons without "＋". Connectors on a harness
        with a sheet show a small green / blue dot on their icon.
        Note: →

[ ] U6  Harness sheets (Engine, Body, Lighting).
        Expected: slate boxes and segments; amber dashed unset segments,
        green / red scale check, amber jumper loops — unchanged meanings.
        Note: →

[ ] U7  Dark mode (macOS): the panels' icons readable; the sheet stays white.
        Note: →


===========================================================================
R. ROLL BACK
===========================================================================

[ ] R1  View → Appearance ▸ Classic while a sheet is open and zoomed in.
        Expected: the original look at once — blue boxes, green label boxes,
        purple port arrows, orange selection, emoji in the trees — the zoom
        and position unchanged.
        Note: →

[ ] R2  Quit and restart.
        Expected: it starts in the style you chose last.
        Note: →

[ ] R3  Switch back to Refined.
        Expected: as in U1–U6.
        Note: →


===========================================================================
T. TEXT SIZE (design log section 92)
===========================================================================

The first time you open the demo with this version it is upgraded (schema
12) and a backup "Phase6cDemo.dhelms.v11.bak" is written next to it.

[ ] T1  Open "Body Harness" (1:1). Sheet → Text Size….
        Expected: Project default 100 %; "Use the project default" ticked.
        Note: →

[ ] T2  Untick it, set 300 %, OK.
        Expected: X2, X3, BP1, the segment labels and the jumper loop are 3×
        larger at once; segment lines keep their width; the wiring table
        keeps its own size. Nothing moves. Status bar: "Text size on this
        sheet: 300 %".
        Note: →

[ ] T3  Open "Power & Signals".
        Expected: still 100 % (the 300 % is Body Harness's own).
        Note: →

[ ] T4  Right-click IGN_FEED → Text Size ▸ 150 %.
        Expected: only that label grows, still sitting on its wire.
        Note: →

[ ] T5  Select GND, BATT_+ and the TO_LIGHTS port (Cmd+click), right-click
        one of them → Text Size (3 selected) ▸ 200 %.
        Expected: all three change. Right-click again: 200 % is ticked.
        Then → Sheet Size: back to the sheet's size.
        Note: →

[ ] T6  Sheet → Text Size… → Project default 125 %.
        Expected: every sheet without its own size (and every label without
        its own) grows to 125 %; Body Harness stays at 300 %; IGN_FEED stays
        at 150 %.
        Note: →

[ ] T7  Draw a new label (L) on a sheet with 125 %, then save, close and
        reopen.
        Expected: the new label comes in at 125 %; all sizes are kept.
        Note: →


===========================================================================
L. LABEL COLUMNS, ROTATION, ALIGN, WIRE INFO (design log section 93)
===========================================================================

The first time you open the demo with this version it is upgraded (schema
13) and a backup "...v12.bak" is written next to it.

[ ] L1  Draw three or four parallel horizontal wires one above the other
        (e.g. connector to connector) and give them wire types. Put a label
        on each at the same x (the grid helps), with names of different
        lengths.
        Expected: the names start at the slash; the grey wire info of all of
        them starts in one column, just after the longest name.
        Note: →

[ ] L2  Put the labels at different x, select them all, right-click one →
        Align n Labels to This One.
        Expected: they slide along their wires to its x and line up as in L1.
        Status bar: "n labels aligned."
        Note: →

[ ] L3  Select a label and press R (or right-click → Rotate).
        Expected: it turns vertical, reading upwards, to the left of the wire
        — useful on vertical wires. R again: horizontal. Kept after save /
        reopen.
        Note: →

[ ] L4  Vertical wires side by side (also drawn far apart, e.g. 10–30 mm),
        a rotated label on each; select them → right-click → Align n Labels
        to This One.
        Expected: the slashes AND the wire info line up (re-test of the
        reported "only the / aligned").
        Note: →

[ ] L5  Right-click a label (or several selected) → Wire Info ▸ Hide.
        Expected: only the net name shows; the others in the column still
        line up. Show brings it back.
        Note: →

[ ] L6  Give one label of a column another Text Size.
        Expected: it leaves the column (different size); the others stay
        lined up.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — what you like / don't like in the Refined style
---------------------------------------------------------------------------

→
