# Phase 8c-2 — Hand Test List

Covers mating (the library's Mates with lists, mated while snapped together
on a logical sheet, nets through the pair, "connect?", Unmate, the check)
and the busbar additions (hole position and purpose, calculated rating,
ring size check). Design log section 137.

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

Phase 8/testProject/Phase8c2Demo.dhelms (schema version 25) is your Phase 8c
demo with everything in it (also the wire you drew from BB2 to BB1), plus:
Mates with lists (DT04-2P ↔ DT06-2S, DT04-4P ↔ DT06-4S, HVC-280-2P-F ↔
HVC-280-2P-M), the sheet "Mating 8c-2", and hole positions / purposes, an
M10 hole 4 and a calculated rating on the busbars. Your Phase8cDemo is
unchanged. Close without saving if you want to repeat a test.


===========================================================================
M. MATES WITH (LIBRARY)
===========================================================================

[ ] M1  Database Editor → DT04-4P → its Mating tab.
        Expected: "Mating (1)", DT06-4S listed. Open DT06-4S: DT04-4P is
        listed there too.
        Note: →

[ ] M2  On DT04-2P's Mating tab: Add….
        Expected: only 2-pin connectors are offered (TE-MCP-2P, TE-POWER-2P
        …), no 4-pin ones and not DT06-2S (listed already). Cancel.
        Note: →

[ ] M3  The Mating tab of a busbar, a wire or a device.
        Expected: no Mating tab.
        Note: →


===========================================================================
S. ON THE SHEET "MATING 8c-2"
===========================================================================

[ ] S1  Look at X52 / X53.
        Expected: drawn snapped together, mated. Right-click on X53 shows
        "Unmate from X52". In the Net list / Wire Properties, the wires on
        X52 pin 1 and X53 pin 1 are one net (the same for pin 2).
        Note: →

[ ] S2  Drag X54 (TE-MCP-2P) face to face onto X55 (DT04-2P).
        Expected: it does not snap; the status bar: "X54 does not snap onto
        X55: TE-MCP-2P has no Mates with list — Database Editor → the
        connector's Mating tab."
        Note: →

[ ] S3  Drag X51 onto X50.
        Expected: it snaps, then asks "Mating X51 with X50 connects nets with
        different names: pin 1: CAN_HIGH → CAN_H. Connect them?" (pin 2 is
        not listed: both are CAN_L). Choose Don't Mate.
        Expected: X51 goes back where it was, with its wires; status "X51
        not mated with X50: the nets stay apart."; names unchanged.
        Note: →

[ ] S4  Drag X51 onto X50 again → Connect.
        Expected: mated ("X51 mated with X50."); X51's pin 1 wire is CAN_H
        now; pins 3 / 4 become one net each through the pair.
        Note: →

[ ] S5  Drag X50 + X51 together (select both, drag).
        Expected: they move together and stay mated.
        Note: →

[ ] S6  Right-click X51 → Unmate from X50.
        Expected: X51 moves 10 mm to the right; the wires are unchanged;
        status "X51 unmated from X50. 2 nets still share a name across them
        (CAN_H, CAN_L) — Separate from Net splits them." Pins 3 / 4 are two
        nets each again (automatic names).
        Note: →

[ ] S7  Drag X53 away from X52 by hand.
        Expected: unmated the same way (no question); drag it back: it
        snaps and is mated again.
        Note: →

[ ] S8  Names of a mated pair (with the standard connector layout: in a
        project of your own, or Library → Symbol Layouts… → Connector set
        back to Standard).
        Expected: the two component names stand each under its own
        connector, not on top of each other.
        Note: →

[ ] S9  With X52 / X53 mated: Database Editor → DT04-2P → Mating → remove
        DT06-2S. Run the design rule check on "Mating 8c-2".
        Expected: MATING_NOT_ALLOWED "X52 and X53 are snapped together, but
        DT04-2P and DT06-2S do not list each other under Mates with
        (library)." They stay together.
        Note: →

[ ] S10 An older project of yours where connectors are drawn snapped
        together (e.g. a Phase 5 MatingTest copy, or your 8a demo copy).
        Expected: after opening (upgrade to version 25) they are still
        mated, and their components list each other under Mates with.
        Note: →


===========================================================================
B. BUSBARS
===========================================================================

[ ] B1  BB-CU-6H → Pin Table.
        Expected: columns … Position from end (mm), Purpose; holes at 15 /
        45 / 75 / 105 / 135 / 200 with Main +, Inverter, DC/DC, Fuse box.
        Type "abc" as a position → Save: refused.
        Note: →

[ ] B2  Sheet "Busbars 8c".
        Expected: BB1's holes drawn by their positions (hole 6 further out),
        the wires still on their holes. Clear all positions in the Pin
        Table: evenly spaced again.
        Note: →

[ ] B3  Edit BB-CU-2H-M6 (Attributes).
        Expected: Mounting Enclosed, factor 0.8, max. temperature 105 °C,
        "Calculated: … A (enclosed, 85 °C)", current rating "— use the
        calculated rating". Change the cross section / mounting: the
        calculated value follows. Its Info tab shows the rating used
        "(calculated)".
        Note: →

[ ] B4  Design rule check on "Busbars 8c".
        Expected: BUSBAR_RING_SIZE "… hole 4: its ring terminal
        RING-M8-16to25mm² (8.4 mm) is too small for the M10 stud." Set hole
        4 back to M8: it goes.
        Note: →

[ ] B5  Library → Export, Import into a new project.
        Expected: hole positions and purposes, and the Mates with lists,
        come along.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — the snap, the question, anything missing
---------------------------------------------------------------------------

→
