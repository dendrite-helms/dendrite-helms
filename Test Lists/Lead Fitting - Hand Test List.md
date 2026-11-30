# Lead Fitting — Hand Test List

Covers connectors fitted to a device's flying leads on the sheet: dragging a
loose end onto a connector pin, the connector becoming part of the device,
extension wires, the "not in the library" check, which drawings count as a
library assembly (section M), Save as Device Assembly,
deleting a fitted connector, several connectors on one cable, and the
library's Parts page for a device assembly. Design log sections 145 and 148.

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

Use Phase 9/testProject/Phase145Demo.dhelms (project "Phase 9 Lead Fitting
Demo", schema version 29). It is your Phase8c3cDemo (unchanged) with two
free TE-MCP-2P connectors, X70 and X71, added next to A11's flying leads.
Sheet "Devices 8c-3": A2 (a plain PUMP-CTRL) with its loose leads A2-W2 next
to the free DT04-2P X16 — the case from your Phase 8c-3 test P4. Close
without saving to repeat a test; Undo works for every step here.

===========================================================================
F. FITTING A CONNECTOR
===========================================================================

[ ] F1  Click A2-W2's first lead (the grey double line) to select it.
        Press on its loose end and drag it onto X16 pin 1; release.
        Expected: the lead now ends on X16 pin 1. X16 is renamed A2-X16
        and reads "DT04-2P · fitted"; status bar "X16 is now A2-X16,
        fitted to A2's leads (part of A2, in no harness)." Device Tree: A2
        has A2-X16 (fitted) under it; X16 is gone from its harness.
        History: "Connect Lead — A2-W2 1 → A2-X16:1".
        Note: →

[ ] F2  Drag the second lead's loose end onto A2-X16 pin 2.
        Expected: connected; nothing renamed again.
        Note: →

[ ] F3  Drag a loose end around without dropping it on a pin.
        Expected: it follows the pointer (grid), the lead re-routes at
        right angles; it stays where you release it.
        Note: →

[ ] F4  Run the design rule check on "Devices 8c-3".
        Expected: ASSEMBLY_NOT_IN_LIBRARY — "A2 (PUMP-CTRL) has A2-X16
        fitted to its leads, but that assembly is not in the library:
        right-click A2 → Save as Device Assembly…"
        Note: →

[ ] F5  Right-click A2 → Save as Device Assembly… Keep or change the name
        (suggested "PUMP-CTRL-KIT"), give an internal P/N, Save.
        Expected: the library has the new device assembly (Database
        Editor); the Device Tree shows "A2 PUMP-CTRL [your name]"; the
        check no longer reports A2. Right-click A2 again: the entry reads
        "(it is one already)" and is grey.
        Note: →

[ ] F6  Infrastructure BOM (Project Navigator).
        Expected: before F5, a line "PUMP-CTRL + fitted (not in the
        library)" under Device assemblies with PUMP-CTRL and DT04-2P under
        Device assembly parts; after F5 the line has your name and P/N.
        Note: →

===========================================================================
R. REFUSED
===========================================================================

[ ] R1  Drag a lead of A11 onto a pin of A10-X1 (A10's built-in connector).
        Expected: refused, back where it was; "Not connected there: A10-X1
        is part of A10. A lead of A11 goes into a connector of its own."
        Note: →

[ ] R2  Drag a lead of A11 onto a pin of X62 (it has harness wires).
        Expected: refused; "… X62 has harness wires on its pins …".
        Note: →

[ ] R3  Drag a lead onto a cavity that already has a lead in it.
        Expected: refused; "… that cavity of A2-X16 is taken already."
        Note: →

===========================================================================
N. NAMES AND SEVERAL CONNECTORS
===========================================================================

[ ] N1  Drag A11's first lead onto X70 pin 1, its second onto X71 pin 2.
        Expected: A11-X70 and A11-X71, both fitted to A11 (one cable, two
        connectors); the check reports A11 as not in the library.
        Note: →

[ ] N2  Undo until X70 / X71 are free again. Now drag both of A11's leads
        into X70 (lead 1 → pin 1, lead 2 → pin 2).
        Expected: A11-X70; status bar "A11 is now PUMP-KIT (a device
        assembly in the library)" — PUMP-KIT has a TE-MCP-2P fitted the
        same way (its slot is called X3 there, which does not matter).
        Device Tree: "A11 PUMP-CTRL [PUMP-KIT]".
        Note: →

===========================================================================
M. MATCHING THE LIBRARY — what makes a drawing PUMP-KIT
===========================================================================

The rule: a drawing is a library device assembly when each fitted connector
has the same PART, on the same CABLE, with the same LEAD IN EACH CAVITY,
and the same leads run through an EXTENSION. Not compared: the connector's
number, and an extension's wire type and length.

Look first: Database Editor → PUMP-KIT → Parts. PUMP-KIT is a PUMP-CTRL
with a TE-MCP-2P fitted on cable W2 and called X3 there, lead 1 → cavity 1,
lead 2 → cavity 2, no extension. Each test starts from A11 as opened
(undo back, or close without saving). Watch the Device Tree: "A11
PUMP-CTRL" is the plain device, "A11 PUMP-CTRL [PUMP-KIT]" the assembly.

[ ] M1  One lead is not enough. Drag A11's lead 1 onto X70 pin 1.
        Expected: X70 becomes A11-X70; A11 stays PUMP-CTRL; the check
        reports A11 (ASSEMBLY_NOT_IN_LIBRARY).
        Then drag lead 2 onto A11-X70 pin 2.
        Expected: "A11 is now PUMP-KIT (a device assembly in the
        library)."; the check no longer reports A11. The connector is
        still A11-X70, although PUMP-KIT calls it X3 — the number does not
        count.
        Note: →

[ ] M2  Undo once (lead 2 comes out again), then Redo.
        Expected: after Undo the Device Tree shows "A11 PUMP-CTRL"; after
        Redo "A11 PUMP-CTRL [PUMP-KIT]" again.
        Note: →

[ ] M3  Swapped cavities. From the start: lead 1 → X70 pin 2, lead 2 →
        A11-X70 pin 1.
        Expected: A11 stays PUMP-CTRL; the check reports it. Same part,
        same cable, but not the same lead in each cavity.
        Note: →

[ ] M4  Another part. Look at A2 after F1–F2: both leads into X16 as
        PUMP-KIT has them, but X16 is a DT04-2P.
        Expected: A2 never became PUMP-KIT; it stays PUMP-CTRL until you
        save it as its own assembly (F5).
        Note: →

[ ] M5  An extension counts. From the start, wire-end snapping on: draw a
        wire from lead 1's loose end to X70 pin 1 (the extension), then
        drag lead 2's end onto A11-X70 pin 2.
        Expected: A11 stays PUMP-CTRL — PUMP-KIT has no extension. Type
        300 mm as the extension's length (Wire Properties), then
        right-click A11 → Save as Device Assembly…, name it PUMP-EXT.
        Device Tree: "A11 PUMP-CTRL [PUMP-EXT]".
        Note: →

[ ] M6  The extension's length does not count. Change it to 450 mm.
        Expected: A11 stays PUMP-EXT; the check does not report A11.
        (The length is typed for this harness; PUMP-EXT keeps its 300 mm
        for the next time it is placed.)
        Note: →

[ ] M7  Delete the extension wire.
        Expected: status bar "Deleted 1 item.  A11 is now PUMP-CTRL — it
        no longer matches PUMP-EXT." Lead 1 ends loose where the extension
        began. Now drag lead 1's end onto A11-X70 pin 1.
        Expected: "A11 is now PUMP-KIT …" — both leads straight in, no
        extension, as PUMP-KIT has them.
        Note: →

===========================================================================
D. DELETING
===========================================================================

[ ] D1  Select A10-X3 (A10's fitted TE-MCP-2P) and delete it.
        Expected: "Removed A10-X3 from the device: its leads end loose.
        A10 is now PUMP-CTRL — PUMP-KIT's X3 was removed." A10's leads end
        loose where X3 was; Device Tree "A10 PUMP-CTRL" without [PUMP-KIT].
        Undo brings it all back.
        Note: →

===========================================================================
E. EXTENSIONS
===========================================================================

[ ] E1  View → wire-end snapping on. Draw a wire from a loose end of A2's
        lead (after undoing F1–F2, or on A11) to a pin of a free connector.
        Expected: the connector is fitted to the device; the new wire is a
        normal (single) line, joined to the lead by a junction dot. Device
        Tree, under the device's cable: "1 … + extension · W…". Not in the
        Wire List or a harness.
        Note: →

[ ] E2  Run the check.
        Expected: EXTENSION_LENGTH — "W… extends a lead of A…, but its
        length is not typed (Wire Properties): Default — verify." Type a
        length in Wire Properties: the warning goes.
        Note: →

[ ] E3  Move, then delete the extension like any wire.
        Expected: both work (it is not locked like the leads).
        Note: →

[ ] E4  Right-click the junction → Replace with Splice…
        Expected: the splice is named A…-S1 (the device's joint), in no
        harness; the BOM lists it under Device assembly parts.
        Note: →

[ ] E5  Save as Device Assembly with an extension, then place that new
        assembly from the library.
        Expected: placed with the connector fitted and the extension drawn
        (its length as typed), joined by a junction.
        Note: →

===========================================================================
L. LIBRARY
===========================================================================

[ ] L1  Database Editor → PUMP-KIT → Parts → Edit Parts…: Add a second
        fitted connector row on W2, choose a connector, put conductor 2
        into it (and set conductor 2 to "—" on the first row). Save.
        Expected: saved; placing PUMP-KIT now gives two fitted connectors,
        one lead into each. Putting one conductor into both rows is
        refused on Save.
        Note: →
