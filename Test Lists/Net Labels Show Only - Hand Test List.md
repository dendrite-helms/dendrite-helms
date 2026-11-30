# Net Labels Show Only — Hand Test List

Covers glossary decision D6 as built: net labels only show their net, nets
are named deliberately and joining by name asks first, a wire cut in two
stays one net, and Cut Net Here / Separate from Net split a net on purpose.
Design log sections 126 (decisions) and 128 (built).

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

Phase 8/testProject/Phase8aDemo.dhelms is a good project: its labels were
made with the old naming labels. Opening it migrates it to schema version
21 and leaves a backup next to it (Phase8aDemo.dhelms.v20.bak). Close
without saving if you want to repeat a test.


===========================================================================
M. AN OLDER PROJECT OPENS UNCHANGED (migration 21)
===========================================================================

[ ] M1  Open Phase8aDemo.dhelms and look at its logical sheets.
        Expected: every net keeps its name (IGN_FEED, GND, BATT_+ …); the
        two GND wires are still one net (Net List: GND with 2 wires).
        Labels look as before, given names upright.
        Note: →

[ ] M2  Look at labels on nets with an automatic name (Net3 …).
        Expected: in italics. Labels on named nets are upright.
        Note: →


===========================================================================
L. LABELS ONLY SHOW
===========================================================================

[ ] L1  Draw a wire between two connectors. Press L, click on the wire.
        Expected: no dialog; the label lands on the wire and shows its
        automatic net (Net…) in italics, with the wire info.
        Note: →

[ ] L2  Press L and click in empty space.
        Expected: a label showing "?"; the status bar says it is on no
        wire. Drag it onto a wire: it shows that wire's net.
        Note: →

[ ] L3  Drag a label from one wire to another.
        Expected: it now shows the other wire's net; neither net changes
        name.
        Note: →

[ ] L4  Double-click a label on the L1 wire → type PUMP → OK.
        Expected: the net is renamed PUMP (upright now); every label on
        that net shows PUMP; the status bar says it was renamed on every
        sheet. Right-click a label: the entry reads "Rename Net…".
        Note: →

[ ] L5  Draw a wire touching no pin, put a label on it.
        Expected: the label shows an automatic net (it gets one to show).
        Note: →


===========================================================================
C. "CONNECT?" BEFORE JOINING
===========================================================================

[ ] C1  Draw a second, separate wire. Double-click its label → type PUMP.
        Expected: "PUMP already exists (sheet …) — connect this wire to
        PUMP?". Click No: nothing changes.
        Note: →

[ ] C2  Same again, click Yes.
        Expected: both wires are net PUMP; the Net List shows one net PUMP
        with both wires. Moving a connector does not separate them.
        Note: →

[ ] C3  Wire Properties on a wire on another sheet → Net: PUMP → OK.
        Expected: the same question naming the sheet where PUMP is. No
        keeps the dialog open with nothing changed; Yes joins them.
        Note: →

[ ] C4  Edit a sheet port → type a net name another net has (e.g. GND).
        Expected: no question — a port joins a net of that name, as before.
        Note: →


===========================================================================
K. CUTTING A WIRE, CUTTING A NET
===========================================================================

[ ] K1  Name a wire with three or more legs FEED. Right-click a middle leg
        → Delete This Leg.
        Expected: two pieces, both FEED, still one net (Net List: FEED with
        both). Draw from one loose end to the other: one wire again.
        Note: →

[ ] K2  Name another wire FEED2, right-click a middle leg → Cut Net Here.
        Expected: the leg goes; status "Net FEED2 cut — this side is FEED2,
        the other side Net…". The far piece's labels show the new name.
        Note: →

[ ] K3  Cut Net Here on a wire with an automatic name (Net…).
        Expected: both sides now have different automatic names; the status
        names both.
        Note: →

[ ] K4  Two connectors joined by two wires (two paths). Name the net, then
        Cut Net Here on a middle leg of one of them.
        Expected: "… is still one net: the two sides are still connected".
        Note: →

[ ] K5  On a wire with a single leg, right-click.
        Expected: Delete This Leg and Cut Net Here are greyed out (use
        Delete Wire).
        Note: →


===========================================================================
S. SEPARATE FROM NET
===========================================================================

[ ] S1  Right-click a wire whose net is one piece (e.g. after L4).
        Expected: no "Separate from Net" entry.
        Note: →

[ ] S2  After K1 (FEED in two pieces), right-click one piece.
        Expected: "Separate from Net" is there. Click it: that piece gets a
        new automatic name; the status bar says so. The other piece stays
        FEED. Right-click either again: the entry is gone.
        Note: →

[ ] S3  A net named on two sheets through matching sheet ports, plus a
        separate wire with the same name on one sheet (joined with Yes, as
        in C2). Separate from Net on the wire that runs to the port.
        Expected: refused — it continues through a sheet port. Separate
        from Net on the other wire works.
        Note: →


===========================================================================
W. WARNINGS
===========================================================================

[ ] W1  Two wires with different names (A_NET, B_NET). Drag a connector so
        that both end on the same pin (or draw a wire joining them).
        Expected: status "Wires joined into one net had different names:
        A_NET, B_NET. Using 'A_NET' — rename the net if that is wrong."
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — is anything joined or renamed you did not expect?
---------------------------------------------------------------------------

→
