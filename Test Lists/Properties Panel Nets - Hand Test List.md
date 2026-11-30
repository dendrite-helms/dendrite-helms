# Properties Panel Nets — Hand Test List

Covers the pins and their nets in the Properties panel, and selected wires:
their nets, Same Net for All, and wire properties for several wires at once.
Design log section 138.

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

Use Phase 8/testProject/Phase8c2Demo.dhelms, sheet "Mating 8c-2" (X50 /
X51 with CAN_H, CAN_L, CAN_HIGH; X52 / X53 mated). Close without saving if
you want to repeat a test.


===========================================================================
P. PINS AND NETS
===========================================================================

[ ] P1  Select X50.
        Expected: under Instances a "Pins and Nets" table: 1 Pin 1 CAN_H
        W…, 2 CAN_L, 3 / 4 their automatic nets, with their wire IDs.
        Note: →

[ ] P2  Double-click X50 pin 3's net, type CAN_EXTRA, Enter.
        Expected: renamed at once (no Apply); the status bar says so; the
        wire's net is CAN_EXTRA in Wire Properties and in the Nets tab.
        Note: →

[ ] P3  Rename X50 pin 4's net to CAN_L (a name another net has).
        Expected: "CAN_L already exists … connect?" — No: the old name comes
        back; again with Yes: joined.
        Note: →

[ ] P4  Select X50 and X51 together (box or Ctrl+click).
        Expected: one table, X50:1 … X51:4, in designation order.
        Note: →

[ ] P5  Select X53 (mated with X52).
        Expected: its pins show the nets of their wires; a pin of a mated
        connector without a wire of its own would show "via X52:…".
        Note: →

[ ] P6  A connector with an unwired pin (e.g. place a new one).
        Expected: "—" in the Net column, and it cannot be edited.
        Note: →


===========================================================================
W. SELECTED WIRES
===========================================================================

[ ] W1  Select the four wires of X52 / X53 (box-select them, no connector).
        Expected: the panel shows "4 wires selected": Wire, Net, From, To,
        "Same Net for All…", and "Properties for all 4 wires".
        Note: →

[ ] W2  Double-click a net in that table, type a name, Enter.
        Expected: renamed at once, as in P2.
        Note: →

[ ] W3  Same Net for All… → type GND_TEST → OK.
        Expected: one question ("The wires take the net GND_TEST, joining
        … Connect them?"); Yes: all four on GND_TEST.
        Note: →

[ ] W4  Choose a wire type and Apply to 4 Wires.
        Expected: all four have it (Wire Properties); the current left
        "— several —" / empty is unchanged; status "4 wires changed."
        Note: →

[ ] W5  Type an expected current, choose Terminals: Automatic, Apply.
        Expected: current set on all; terminals chosen again from their
        Terminal Groups.
        Note: →

[ ] W6  Harness: choose one, Apply; then Loom (with wires of one harness
        that has looms).
        Expected: set on all; Loom is greyed out when the wires are in
        different harnesses or none.
        Note: →

[ ] W7  Select one wire.
        Expected: "1 wire selected", a "Wire Properties…" button that opens
        the usual dialog.
        Note: →

[ ] W8  Select wires and a connector together.
        Expected: the panel shows the connector(s) (items win), not the
        Wires page.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — table sizes, anything else you want in the panel
---------------------------------------------------------------------------

→
