# Phase 8c-3 — Hand Test List

Covers devices with built-in connectors and attached cables (configurations
1–5), cable assemblies and device assemblies: the library Parts, placing
with parts, pre-wired locked conductors, moving and deleting, the Device
Tree, harness sheets and moves, BOMs, checks, exports, library files.
Design log sections 139 and 141.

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

Phase 8/testProject/Phase8c3Demo.dhelms (schema version 27) is your Phase
8c-2 demo with everything in it, plus: PUMP-CTRL (built-in X1, cable W1
500 mm to a DT06-2S, cable W2 300 mm with flying leads), PUMP-KIT (a
TE-MCP-2P fitted to W2), CA-DT-1500, harness "Pump Harness 8c-3" with its
sheet, and the sheet "Devices 8c-3" (A10 as PUMP-KIT with X60 / X61 mated
onto it, A11 a plain PUMP-CTRL, W20 a cable assembly). Your Phase8c2Demo is
unchanged. Close without saving if you want to repeat a test.


===========================================================================
L. LIBRARY — PARTS
===========================================================================

[x] L1  Database Editor → PUMP-CTRL → Parts tab.
        Expected: "Configuration: 4 and 5 — 1 built-in connector, 1 attached
        cable with a connector, 1 attached cable with flying leads", and the
        parts listed.
        Note: →

[x] L2  Edit Parts…: select cable W1, then W2.
        Expected: the conductor table shows each cable's conductors with
        their device pin and end pin (W2: "loose end"). Add a built-in
        connector: it gets the next free slot (not X3 — PUMP-KIT uses X3).
        Leave its connector empty and Save: refused.
        Note: →

[x] L3  New component → Cable Assembly; Parts: cable, length, End A, End B,
        conductors. New component → Device Assembly; Parts: device, fitted
        connector per open-end cable, cavities.
        Expected: both saved; their Parts tab summarises them. Placing one
        without its cable / device is refused with a message.
        Note: →

[!] L4  Try to delete TE-MCP-2P.
        Expected: refused — it is a part of PUMP-KIT.
        Note: → asks "are you sure?" first; the refusal only came after Yes (2026-11-08). Fixed: refused straight away — see R1.


===========================================================================
P. PLACING, LOCKS, MOVES
===========================================================================

[x] P1  On a new logical sheet place PUMP-CTRL (section Engine Bay).
        Expected: A?-X1 and A?-X2 placed beside it, the cables' conductors
        drawn as grey double lines with markers "A?-W1" / "A?-W2"; W2's
        leads end loose.
        Note: →

[x] P2  Try to delete one conductor, drag its leg, Split Wire Here (its
        right-click), the knife (K) across it.
        Expected: none of it works; its right-click says "Pre-wired: part
        of A? — move or delete A? instead".
        Note: →

[x] P3  Drag the device.
        Expected: its parts and conductors come along (also the loose
        leads). Drag one part alone: it moves alone, the conductors follow.
        Note: →

[x] P4  Draw a wire starting at a flying lead's loose end.
        Expected: a separate wire, joined with a junction dot; one net.
        Note: → works. Remark (2026-11-08): on a newly placed A2 the loose ends of A2-W2 stay where they were drawn (upper position) — how to straighten them to connect them to a newly placed X16? Open question, see design log §144.

[x] P5  Rename the device (Properties).
        Expected: its parts and cables follow (A7-X1, A7-W1).
        Note: →

[x] P6  Delete the device's instance on the sheet; then the item in the
        Device Tree.
        Expected: its parts' instances and conductors go with it; deleting
        the item deletes the parts too.
        Note: →


===========================================================================
R. RE-TEST AFTER THE FIXES (2026-11-08, design log §144)
===========================================================================

[ ] R1  Database Editor → right-click TE-MCP-2P → Delete…
        Expected: a message straight away — "'TE-MCP-2P' cannot be deleted:
        it is a part of PUMP-KIT — remove it from their Parts first." — and
        no "are you sure?" question before it.
        Note: →


===========================================================================
D. THE DEMO SHEET "DEVICES 8c-3"
===========================================================================

[x] D1  Device Tree → Engine Bay → A10.
        Expected: "A10 PUMP-CTRL [PUMP-KIT]" with A10-X1 (built-in), A10-X2
        (cable end), A10-X3 (fitted) nested; tooltip "Configuration 4 and 5".
        Note: →

[x] D2  The sheet.
        Expected: A10-X3 reads "TE-MCP-2P · fitted"; X60 / X61 snapped onto
        A10-X1 / A10-X2; W20's ends with its conductors; Pump Harness 8c-3
        → Cable Assemblies (1) → W20 with W20-X1 / W20-X2.
        Note: →

[ ] D3  No wire into a device's own connector (rule changed 2026-11-10,
        design log §146). Use Phase8c3cDemo, sheet "Devices 8c-3".
        a) Design rule check.
           Expected: an error DEVICE_PIN_WIRED — "A11-X1 (built-in
           connector of A11) has W… drawn into it: a wire cannot go into a
           connector that is part of A11 — snap a mating connector onto it
           and move the wire to that one." (The demo's wire is an "older
           drawing"; it is kept, only reported.)
        b) Wire tool: click a pin of A11-X1 (or of A10-X1, A10-X2, A10-X3,
           W20-X1) to start a wire; then start a wire elsewhere and click
           such a pin to end it.
           Expected: both refused, status bar "Not drawn there: A11-X1 is
           the built-in connector of A11 — a wire cannot go into it. Snap a
           mating connector onto it and draw the wire to that one." When
           ending, the tool keeps drawing (Escape, or end somewhere else).
        c) Delete the demo's wire at A11-X1. Place a PUMP-PLUG-4, snap it
           onto A11-X1, draw a wire to the plug's pin 1. Run the check.
           Expected: the wire is drawn; no DEVICE_PIN_WIRED.
        Note: →

[ ] D4  A part cannot change harness without its item. W20 is a cable
        assembly (CA-DT-1500) in "Pump Harness 8c-3"; its two end
        connectors W20-X1 and W20-X2 are its parts.
        Steps: Device Tree → Pump Harness 8c-3 → Cable Assemblies → W20,
        open it → right-click W20-X1 → Move to Harness ▸ Body Harness.
        Expected: a warning with only this reason —
          "Not moved to Body Harness.
           W20-X1 is part of W20: move that instead"
        — and W20-X1 stays where it was. (Before the fix of 2026-11-08 the
        same warning also listed W20's own conductors as wires to cut.)
        Then right-click W20 itself → Move to Harness ▸ Body Harness.
        Expected: also refused, for the usual reason (§134): its ends are
        drawn on the harness sheet "Pump Harness 8c-3" — "Still on their old
        harness sheet — delete them there first: W20-X1, W20-X2 on 'Pump
        Harness 8c-3'".
        Note: →


===========================================================================
H. HARNESS SHEET, BOMS, EXPORTS
===========================================================================

[ ] H1  Harness sheet "Pump Harness 8c-3".
        Expected: a dashed line "A10-W1 🔒 500 mm" from A10 to X61 (the
        device's cable, not a segment). Its design rule check:
        ASSEMBLY_LENGTH "W20 (CA-DT-1500) is 1500 mm, its route 1720 mm".
        Type 1500 on its segment: gone.
        Note: →

[ ] H2  BOM of Pump Harness 8c-3.
        Expected: Cable assemblies: CA-DT-1500 (W20, 1500 mm), Internal P/N
        DH-0200; W20's ends and conductors not under Connectors / Wires /
        Cables.
        Note: →

[ ] H3  Infrastructure BOM.
        Expected: Device assemblies: PUMP-KIT (A10, DH-0100); Device assembly
        parts: PUMP-CTRL, TE-MCP-2P and its terminals ("for A10 (PUMP-KIT)");
        A11 under Devices.
        Note: →

[ ] H4  Export… Infrastructure.
        Expected: a "Device Assemblies" sheet: "A10  PUMP-KIT  (DH-0100)" and
        its parts.
        Note: →

[ ] H5  Library → Export, Import into a new project.
        Expected: PUMP-CTRL, PUMP-KIT and CA-DT-1500 come with their Parts
        (connectors and cables found by name).
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — layout of placed parts, anything missing
---------------------------------------------------------------------------

→
