# Glossary Wording — Hand Test List

Covers the glossary decisions built into the UI: item / instance wording
(D1, D2), the pin type and gender drop-downs (D11), the Label accessory renamed ID Tag
(D16) and orphaned items in grey italics (D17). Design log section 127;
`docs/Terminology.md`.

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

Any project works; Phase 8/testProject/Phase8aDemo.dhelms is a good one.
Nothing in the file changes (no migration), so close without saving
afterwards if you don't want to keep the deletions you make here.


===========================================================================
I. ITEMS AND INSTANCES (D2)
===========================================================================

[ ] I1  Right-click a connector (e.g. X1) in the Device Tree.
        Expected: the menu reads "Place on current sheet", "Show all
        instances…", "Delete item…". No "placement" or "instance…" anywhere.
        Note: →

[ ] I2  Click "Show all instances…".
        Expected: a box titled "Instances": "This item is placed on:" and
        the sheets.
        Note: →

[ ] I3  Select two connectors in the Device Tree → right-click.
        Expected: "Delete 2 items…". Click it: the question is titled
        "Delete Items" and reads "Delete these 2 items and ALL their
        instances?". Cancel.
        Note: →

[ ] I4  With one connector: "Delete item…".
        Expected: "Delete this item and ALL its instances?". Cancel.
        Note: →

[ ] I5  Select a connector and a wire in the Device Tree → right-click.
        Expected: a greyed-out note "Select only wires, only items or only
        accessories, to act on several".
        Note: →

[ ] I6  Click a connector on a logical sheet and look at the Properties
        panel.
        Expected: the boxes are titled "Item Properties" and "Instances".
        Note: →

[ ] I7  On a logical sheet, select one connector drawing → Delete.
        Expected: status bar "Deleted 1 instance — item kept in the Device
        Tree." With two selected: "Deleted 2 instances — items kept in the
        Device Tree."
        Note: →


===========================================================================
O. ORPHANED ITEMS (D17)
===========================================================================

[ ] O1  After I7, find the deleted connector in the Device Tree (if it
        had no other drawing).
        Expected: grey and in italics, not orange. Its tooltip ends with
        "Orphaned: all its instances were deleted — place it again or
        delete the item."
        Note: →

[ ] O2  Compare with an unplaced item (one never drawn) and with an HV
        cable.
        Expected: unplaced is grey but upright; HV is orange. Nothing
        else in the Device Tree is orange.
        Note: →

[ ] O3  Right-click the orphaned item → Place on current sheet, and click
        to drop it.
        Expected: it keeps its designation; in the Device Tree it is back
        to normal (no grey, no italics).
        Note: →

[ ] O4  Look at the "Unassigned" group, and a splice whose wires have no
        wire type (if there is one).
        Expected: still amber (as before).
        Note: →

[ ] O5  View → Appearance: Classic and Refined.
        Expected: O1–O4 look the same in both styles.
        Note: →


===========================================================================
T. PIN TYPE (D11)
===========================================================================

[ ] T1  Database Editor → a connector → Pin Table.
        Expected: the Type column is a drop-down on each row, with signal,
        power, shield, ground; existing pins show "signal".
        Note: →

[ ] T2  Set one pin to "ground" → Save → open the Pin Table again.
        Expected: that pin shows "ground". The component's details list
        the pin with "— ground".
        Note: →

[ ] T3  Add Pin.
        Expected: the new row has both drop-downs, Gender "unspecified"
        and Type "signal".
        Note: →

[ ] T4  Look at the Gender column.
        Expected: a drop-down on each row (unspecified, male, female),
        showing each pin's gender as before; the hint at the top reads
        "Double-click a pin number or name to edit."
        Note: →

[ ] T5  Select rows 1–3 → "Gender for selected pins": male → Apply.
        Expected: only those rows change to male. Save, reopen: kept.
        Note: →

[ ] T6  Select all → female → Apply → Save. Drag the connector onto a
        counterpart whose pins are male (same mating system).
        Expected: the cavities are drawn as half-circles; the two
        connectors snap together.
        Note: →


===========================================================================
G. ID TAG (D16)
===========================================================================

[ ] G1  Database Editor → the list of component types / New Component.
        Expected: the category reads "ID Tag", not "Label".
        Note: →

[ ] G2  On a harness sheet, Place Accessory (A) → pick an ID tag → click
        a segment.
        Expected: the list shows "ID Tag   …"; the text box is titled
        "ID Tag" and asks "Text printed on the ID tag:".
        Note: →

[ ] G3  Double-click the ID tag on the sheet.
        Expected: Accessory Properties shows "Component: ID Tag — …" and
        "Printed text:".
        Note: →

[ ] G4  Device Tree → the harness's Accessories, and the harness BOM.
        Expected: the tag is listed as "ID Tag" (an older ID tag in the
        file shows the same; nothing is migrated).
        Note: →


===========================================================================
S. SUB-SEGMENTS AND "COMPONENT" (D1)
===========================================================================

[ ] S1  On a harness sheet, hover a segment split by a splice.
        Expected: the tooltip says "— sub-segment of S1 (… mm)".
        Note: →

[ ] S2  Double-click that sub-segment.
        Expected: the note reads "Sub-segment of S1 (… mm): the other
        sub-segment is adjusted so they add up." (or "lengths are not
        adjusted" in warn mode).
        Note: →

[ ] S3  Breakout point tool (B) on a segment without a splice.
        Expected: status "… split at BP…: type the lengths of both
        sub-segments."
        Note: →

[ ] S4  File → Project Settings → Sub-segment lengths.
        Expected: "Enforce — sub-segments always add up to the split
        segment" and "Warn — sub-segments typed freely, DRC warns on a
        mismatch".
        Note: →

[ ] S5  Export Reports → Manufacturing (Excel) for a harness. Open the
        Connector Pin Table and Unconnected Pins sheets.
        Expected: the second column is headed "Component" (not "Part").
        Note: →

[ ] S6  A wire that continues on another sheet through a sheet port:
        hover it in the Device Tree, and open its Wire Properties.
        Expected: "Continues on another sheet through a sheet port." and
        "W0xx  (continues through a sheet port)", with no "(2 parts)".
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — wording that still reads oddly, places missed
---------------------------------------------------------------------------

→
