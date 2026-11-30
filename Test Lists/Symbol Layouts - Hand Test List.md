# Symbol Layouts — Hand Test List

Covers Symbol Layouts: where the texts of connectors, devices, splices,
sheet ports and net labels go, as named layouts in the library, a default
per type, a component's choice, and the open sheets following at once.
Design log sections 125 (decisions) and 129 (built).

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

Phase 8/testProject/Phase8aDemo.dhelms is a good project. Opening it
migrates it to schema version 22 and leaves a backup next to it
(Phase8aDemo.dhelms.v21.bak). Close without saving if you want to repeat a
test. Keep a logical sheet with connectors, a device, a splice, sheet
ports and net labels open while you work in the Database Editor.


===========================================================================
S. NOTHING CHANGES BY ITSELF
===========================================================================

[ ] S1  Open the demo and look at its sheets, in both appearance styles.
        Expected: every symbol, port and label looks exactly as before.
        Note: →

[ ] S2  Database Editor → Library → Symbol Layouts….
        Expected: Connector, Device, Splice, Sheet port, Net label, each
        with one layout "Standard ★ default".
        Note: →


===========================================================================
E. EDITING A LAYOUT
===========================================================================

[ ] E1  Choose Connector → Standard.
        Expected: a preview of a 4-pin connector X1 (DT06-4S) with a dashed
        box on the designation, the name and the first pin number.
        Note: →

[ ] E2  Drag the X1 box up a few mm.
        Expected: X1 moves in the preview; Move down (Y) shows the
        negative value; the open sheet's connectors follow within a moment.
        Note: →

[ ] E3  Text: Part number / name → untick Shown.
        Expected: it disappears from the preview (its box turns dotted grey)
        and from every connector on the sheet. Tick it again: back.
        Note: →

[ ] E4  Designation: Size 150 %, then Alignment "Left end at the anchor".
        Expected: X1 grows upwards from the symbol's top (not down into the
        pins); then it starts at the middle of the connector, reading to the
        right. Connectors with 2 and 12 pins on the sheet look the same way.
        Note: →

[ ] E5  Pin numbers: Move right −2.5 mm, Size 80 %.
        Expected: every pin number moves to the other side of the spine,
        smaller, on every connector.
        Note: →

[ ] E6  Reset This Text on each changed text.
        Expected: each goes back to its standard place.
        Note: →

[ ] E7  A rotated and a mirrored connector on the sheet (R, X, Y).
        Expected: the moved texts move with the symbol, and still read the
        right way round.
        Note: →

[ ] E8  Sheet port → Standard: move the net name 2 mm up (Y −2).
        Expected: on the sheet, ports pointing right and ports pointing left
        (turned 180°) both have their net name further from the wire, on
        the same side as before.
        Note: →

[ ] E9  Net label → Standard: hide the wire info; then show it and drag it
        a few mm right.
        Expected: refined style — labels show only the net name, then the
        info moved. Classic style — the wire type line goes and comes back
        (the box itself moves only with the net name's settings).
        Note: →

[ ] E10 Device and Splice → move and size their designation.
        Expected: devices' and splices' designations follow; a splice's
        still sits in its corner, moved from there.
        Note: →


===========================================================================
A. ANCHORS — THE SAME PLACE ON EVERY CONNECTOR (design log §130)
===========================================================================

[ ] A1  Have connectors with 2, 4 and 8 pins on the open sheet (e.g. X1,
        X7, X3 of the demo). Connector → Standard: drag the part number
        above the designation.
        Expected: "Placed from" says Top centre; on the sheet the part
        number is above the designation on every connector, the same
        distance above it (reported: Images/SymbolLayouts.png).
        Note: →

[ ] A2  Drag it below the pins again.
        Expected: Placed from: Bottom centre; it sits the same distance
        under the last pin of every connector.
        Note: →

[ ] A3  Choose another point in "Placed from" (e.g. Top left).
        Expected: the text does not jump in the preview; the X / Y values
        change to measure from the new point.
        Note: →

[ ] A4  With the part number above the designation: Size 200 %.
        Expected: it grows upwards; its bottom stays where it was.
        Note: →

[ ] A5  Device → Standard: drag the name below the box. Resize a device on
        the sheet (its corner handle).
        Expected: the name stays the same distance under the box, whatever
        its size.
        Note: →

[ ] A6  A layout changed before this fix (if you saved one): open it in
        Symbol Layouts….
        Expected: its moved texts are placed where the preview showed them,
        now the same on every connector.
        Note: →


===========================================================================
L. NAMED LAYOUTS AND A COMPONENT'S CHOICE
===========================================================================

[ ] L1  Connector → New… → "Compact". Hide the name, make the designation
        80 %.
        Expected: the sheet does not change (Standard is still the
        default).
        Note: →

[ ] L2  Close the dialog. Choose a connector (e.g. DT06-2S) in the
        Database Editor.
        Expected: under its name, "Symbol layout: Default (Standard)", with
        Standard and Compact in the list. Choose Compact.
        Expected: only the connectors of that component change on the
        sheet.
        Note: →

[ ] L3  A wire or terminal component in the Database Editor.
        Expected: no Symbol layout drop-down.
        Note: →

[ ] L4  Symbol Layouts… → Compact → Set as Default.
        Expected: "★ default" moves to Compact; every connector without its
        own choice now uses Compact; the drop-down says "Default (Compact)".
        Note: →

[ ] L5  Delete Compact while DT06-2S uses it.
        Expected: refused, naming DT06-2S. Choose Default for DT06-2S, then
        Delete Compact: it goes, and Standard is the default again.
        Note: →

[ ] L6  Delete a type's last layout.
        Expected: refused — a type always keeps one.
        Note: →

[ ] L7  Duplicate… and Rename… a layout; try a name that exists
        (any case).
        Expected: duplicates keep the texts; a taken name is refused.
        Note: →


===========================================================================
I. EXPORT / IMPORT
===========================================================================

[ ] I1  Make a layout "Compact" (default) used by a component; Library →
        Export Library…. Open the JSON.
        Expected: "symbol_layouts" lists every layout; the component has
        "symbol_layout": "Compact".
        Note: →

[ ] I2  A new project → Import Library… that file.
        Expected: the summary counts Symbol layouts (Compact imported,
        Standard skipped); Compact is the default; the component uses it.
        Note: →

[ ] I3  Save, close and reopen the project.
        Expected: layouts and choices are kept.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — is anything hard to place, or missing from a layout?
---------------------------------------------------------------------------

→
