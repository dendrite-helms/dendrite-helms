# Phase 7a — Hand Test List: Harness Accessories

Covers accessories in the library and on harness sheets: conduit, sleeve,
tape (along a stretch, also across breakout points), clamps, grommets,
labels (at a point), TPU splitters (at breakout points), their lengths,
the Accessory Properties dialog and the checks. Design log section 94.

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

Test project: Phase 7/testProject/Phase7aDemo.dhelms
(a NEW file — the Phase 6 demos are untouched)

It contains everything from the 6c demo, plus:
  - Engine Harness: conduit NW13 from 50 mm after A1 across BP1 to 30 mm
    before X1 (one piece, 870 mm, no splitter); conduit NW10 on S3; 2 layers
    of PVC tape on the first 120 mm of S1; a P-clamp halfway along S1; a
    grommet on S2; a label "X7 FEED" near X7. S3 now has 200 mm.
  - Lighting Harness: a conduit NW13 piece on S1 (across SP1), S2 and S3,
    joined at BP1 by a TPU Y-splitter (SPL-Y-16-16-16).
Pictures of how it should look: "UI Proposal/6 …" and "7 …".


===========================================================================
A. LIBRARY (Database Editor, Ctrl+D)
===========================================================================

[ ] A1  Look at the component browser.
        Expected: a "Harness Accessories" group with Conduit, Corrugated
        Sleeve, Tape, Clamp, Grommet, Label, TPU Splitter Y / T / 3-Axis,
        and the seed parts in them (e.g. CONDUIT-NW13-PA6, TAPE-PVC-19-BK).
        Note: →

[ ] A2  New Component… → type "Conduit".
        Expected: the Attributes tab shows Inner / Outer diameter, Catalogue
        length, Bend radius, Type. Switch to Tape: Width, Thickness, Overlap,
        Type. To TPU Splitter Y: ports A/B/C inner Ø and insertion lengths,
        wall, divergence angle, Shore, colour, print reference, and a note
        about one part per configuration.
        Note: →

[ ] A3  Create a tape "TAPE-TEST-25" with width 25 mm; reopen it (Edit).
        Expected: the values are kept.
        Note: →

[ ] A4  In an OLDER project: Library → Import Library….
        Expected: the 11 accessories are added (existing parts skipped).
        Note: →


===========================================================================
B. ON THE HARNESS SHEET (demo)
===========================================================================

[ ] B1  Open "Engine Harness".
        Expected: translucent bands — blue conduit from just after A1
        through BP1 to just before X1, conduit on S3, an ochre tape band
        beside S1 near A1; labels like "Conduit Ø13 · 870 mm", "Tape 19 ×2
        · 120 mm" on the side away from the segment labels; a clamp, a
        grommet and a tag "X7 FEED".
        Note: →

[ ] B2  Hover each accessory.
        Expected: tooltip with the part, where it runs ("S1 → BP1 → S2"),
        applied length (tape: layers and tape needed).
        Note: →

[ ] B3  Open "Lighting Harness".
        Expected: three conduit pieces ending at BP1 with a "Y" badge on
        BP1; the S1 conduit runs past SP1 without a break.
        Note: →

[ ] B4  Drag A1 (Engine Harness) and drag BP1.
        Expected: bands, ticks and symbols follow live.
        Note: →

[ ] B5  Change S1's length (double-click S1).
        Expected: the conduit's and tape's lengths in their labels change;
        positions measured in mm stay the same distance from their node.
        Note: →

[ ] B6  Sheet → Text Size… → 200 % on Engine Harness.
        Expected: bands, symbols and their labels grow with the rest.
        Note: →


===========================================================================
C. PLACING (Draw → Place Accessory…, or A)
===========================================================================

[ ] C1  Press A, pick CONDUIT-NW10-PA6; click on S2 near BP1, then on S2
        near X1.
        Expected: after the first click a small ring marks the start and the
        status bar asks for the end; after the second a band appears, the
        status bar gives its length.
        Note: →

[ ] C2  Press A, pick a conduit; click on S1, then on S3.
        Expected: one band from the first point through BP1 onto S3
        ("S1 → BP1 → S3").
        Note: →

[ ] C3  Press A, pick a conduit, click once, press Escape, then Escape again.
        Expected: the first Escape drops the start point (still in the
        tool), the second leaves the tool.
        Note: →

[ ] C4  Press A, pick a tape; click right next to A1 on S1, then further on.
        Expected: it starts exactly at A1 (0 mm) — clicks next to a node snap
        to it.
        Note: →

[ ] C5  Press A, pick CLAMP-P-13; click on a segment.
        Expected: a clamp symbol across the bundle. Same with the grommet.
        Note: →

[ ] C6  Press A, pick LABEL-HS-9x25; click on a segment.
        Expected: it asks for the text; a tag with that text appears.
        Note: →

[ ] C7  Press A, pick SPL-T-16-16-13; click BP1 on Engine Harness.
        Expected: a "T" badge. Click a connector or a 2-way breakout instead:
        refused with a message (a splitter joins exactly 3 branches).
        Note: →

[ ] C8  Database Editor → select an accessory → Place on Sheet, with a
        harness sheet open.
        Expected: the Place Accessory tool starts with that part. On a
        logical sheet: a message that accessories go on harness sheets.
        Note: →


===========================================================================
D. PROPERTIES AND DELETE
===========================================================================

[ ] D1  Double-click the long conduit (Engine Harness).
        Expected: Accessory Properties: part, "Runs along S1 → BP1 → S2",
        "Starts after A1: 50 mm", "Ends before X1: 30 mm", applied length
        870 mm. Change 50 to 100: the length shows 820 mm; OK: the band
        moves.
        Note: →

[ ] D2  Double-click the tape.
        Expected: a Layers field (2); set 3: "tape needed" updates
        (length × 1.5 × 3); OK: the label shows ×3.
        Note: →

[ ] D3  Double-click the clamp; switch "Measured from" to the other node.
        Expected: the distance changes to the distance from that node (the
        clamp stays where it is).
        Note: →

[ ] D4  Double-click the label: change its text.
        Note: →

[ ] D5  Type a start distance past the end (e.g. 2000 mm).
        Expected: refused with a message.
        Note: →

[ ] D6  Right-click an accessory → Delete Accessory; select another and
        press Delete.
        Expected: removed; the segment and the rest stay.
        Note: →


===========================================================================
E. CHECKS (Sheet → Run Design Rule Check)
===========================================================================

[ ] E1  Engine Harness, demo as built.
        Expected: no accessory warnings (the seed wires have outer
        diameters, the conduits are big enough).
        Note: →

[ ] E2  On Lighting Harness: delete the Y-splitter, place SPL-T-16-16-13 on
        BP1 instead, run DRC.
        Expected: ACC_SPLITTER_PORT — one NW13 conduit (OD 16) fits none of
        the free ports (the 13 mm one is left).
        Note: →

[ ] E3  Give a wire on a conduit's segment a wire type with no outer
        diameter (e.g. one you create with Outer diameter 0), run DRC.
        Expected: ACC_WIRE_OD naming that wire.
        Note: →

[ ] E4  Clear a segment's length under a conduit, run DRC.
        Expected: ACC_LENGTH; the band's label reads "length ?".
        Note: →


===========================================================================
F. SAVING
===========================================================================

[ ] F1  Place, edit and delete a few accessories, Save, close, reopen.
        Expected: all as you left them.
        Note: →

[ ] F2  Open the Phase6cDemo.dhelms.
        Expected: opens (upgraded, a ".v13.bak" backup next to it); no
        accessories, Place Accessory works there too (after importing the
        library, A4).
        Note: →


===========================================================================
G. DEVICE TREE (design log section 95)
===========================================================================

[ ] G1  Device Tree → Engine Harness.
        Expected: after Wires an "Accessories (6)" group: two conduits, the
        tape ("Tape 19 ×2 … 120 mm (tape 360 mm)"), clamp, grommet, label
        (with “X7 FEED”) — each with its part and where it runs.
        Note: →

[ ] G2  Double-click the long conduit row (from a logical sheet).
        Expected: Engine Harness opens with the conduit selected and centred.
        Note: →

[ ] G3  Right-click a row → Accessory Properties…; change a distance.
        Expected: the dialog of D1; afterwards the row shows the new length.
        Note: →

[ ] G4  Select two accessory rows → right-click → Delete 2 Accessories (or
        the Delete key).
        Expected: gone from the tree and from the sheet.
        Note: →

[ ] G5  Cmd+click an accessory on the harness sheet; place a new one (A).
        Expected: its row lights up yellow; a newly placed one appears in
        the tree at once.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — the look of the accessories (bands, symbols, labels)
---------------------------------------------------------------------------

→
