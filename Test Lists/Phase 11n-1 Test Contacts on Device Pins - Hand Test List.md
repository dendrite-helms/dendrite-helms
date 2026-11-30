# Phase 11n-1 — Test Contacts on Device Pins - Hand Test List

A test contact (test contact) can now sit on a device's own pin: a resistor's
lead, a transistor's base, a supply post. A device pin holds wires or a test
point, never both. Putting a test contact on a pin that already has wires
**inserts** it: the wires move onto the test contact and keep their wire ID,
net and type. Claude Code can also turn items, takes labels along when it
deletes wires next to a splice, names the label in its way when placing, and
can take items out of a harness. The rule check no longer lists a device's
own connectors as "in no harness". Decided in design log §176 (from
`Dendrite_improvements.md` §3 and `Dendrite_MCP_fixes.md` §12 and §14). Not
covered: devices that can be part of a harness (part 11n-2, after this test).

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

1. Install the new app: quit Dendrite, open `dist/Dendrite-HELMS-0.1.0.dmg`,
   drag Dendrite HELMS onto Applications and choose **Replace**.
2. Open **Phase 11/testProject/Phase11n1Demo.dhelms**, sheet
   **Test contacts 11n**:
   - R10 RESISTOR-1K (lying), R11 RESISTOR-2K2 (standing, turned by Claude
     Code) and Q10 TRANSISTOR-NPN (a box), sketched with wires straight from
     their pins to X90 PLUG-6F (in harness TH1): R10:1–X90:1, R10:2–X90:2,
     R11:1–X90:3, Q10:B–X90:4;
   - test contact set TP10 (MX-064-TP, 4 contacts): TP10.1 already on R10:1
     (put there by Claude Code; its wire was moved onto it), TP10.2–TP10.4
     loose near zone B5.
3. For the C tests: Tools → Connect Claude Code…, the first two boxes
   ticked (read, change). Start Claude Code in a terminal.

The tests build on each other in order. To start again, close the project
without saving and open the demo again.

===========================================================================
T. TEST CONTACTS ON DEVICE PINS (by hand)
===========================================================================

[ ] T1  Look at R10.
        Expected: TP10.1 sits in line on R10's pin 1, its tip touching the
        pin. The wire to X90:1 starts at TP10.1's far end (the open diamond),
        not at R10:1. Nothing overlaps.
        Note: →

[ ] T2  Click R10. Look at Pins and Nets in Properties.
        Expected: pin 1 shows the same net as X90:1, "via TP10.1".
        Note: →

[ ] T3  Drag TP10.2 onto R10's pin 2, turning it with R first if it does not
        point into the pin.
        Expected: it snaps onto the pin. The wire R10:2–X90:2 now starts at
        TP10.2 (same wire ID: check it in Wire Properties before and after).
        Note: →

[ ] T4  Edit → Undo.
        Expected: one step: TP10.2 is back where it was and the wire ends on
        R10:2 again.
        Note: →

[ ] T5  Drag TP10.3 onto Q10's pin B (a generated box).
        Expected: as T3. It snaps onto the box's pin and the wire to X90:4
        moves onto TP10.3.
        Note: →

[ ] T6  Drag TP10.4 onto R11's pin 2, which has no wire.
        Expected: it snaps on; nothing else changes.
        Note: →

[ ] T7  Draw a new wire from X90:5 to R11's pin 2 (which now has TP10.4).
        Expected: refused: "Not drawn there: R11:2 has a test contact (TP10.4)
        — a device pin takes a wire or a test contact, not both. Draw the wire
        to TP10.4 instead."
        Note: →

[ ] T8  Draw the wire from X90:5 to TP10.4's diamond instead.
        Expected: drawn. R11:2 shows that net in Pins and Nets, "via TP10.4".
        Note: →

[ ] T9  Drag TP10.1 away from R10:1.
        Expected: TP10.1 comes off the pin (the rule check warns that it is
        on no pin). Its wire stays on TP10.1; it does not jump back to R10.
        Note: →

===========================================================================
C. CLAUDE CODE
===========================================================================

[ ] C1  Close without saving and open the demo again. Ask Claude Code:
        "Put a test contact from set TP10 on every wired pin of R10, R11 and
        Q10 on Test contacts 11n."
        Expected: one change set. Each line reads "TP10.n put on … ; W… moved
        onto TP10.n". The wires are routed again from the test contacts.
        Note: →

[ ] C2  Ask: "Turn R10 to stand upright, and mirror Q10."
        Expected: lines like "R10 turned 90° on Test contacts 11n" and "Q10
        turned …, mirrored". Wires on their pins follow and are routed
        again.
        Note: →

[ ] C3  Ask: "Place another RESISTOR-1K as R12 at zone E5, standing."
        Expected: R12 is placed standing (the change line says "turned 90°"
        or "turned 270°").
        Note: →

[ ] C4  Ask: "Take X90 out of its harness."
        Expected: "X90 → no harness" (it may first ask about wires coming
        along). X90's Properties show Assigned to: — Unassigned —.
        Note: →

[ ] C5  Place a net label on no wire somewhere empty (or keep a "?" label),
        then ask Claude Code to place an item exactly there.
        Expected: refused, and the refusal names it: "… overlaps a net label
        on no wire (zone …) — delete_labels with orphaned: true removes it".
        Note: →

[ ] C6  Ask Claude Code to delete a wire that has a label on a short leg
        next to a splice (on Bench test, if it has one).
        Expected: the answer says "… and its label", and no "?" label is left.
        Note: →

===========================================================================
H. HARNESS
===========================================================================

[ ] H1  Device Tree: right-click X90 (in TH1) → Move to Harness ▸.
        Expected: the harnesses, and a last entry "(no harness)". Choosing it
        takes X90 out of TH1.
        Note: →

[ ] H2  Open sheet Bench test, then Sheet → Run Design Rule Check.
        Expected: the NOT_IN_HARNESS warning (if any) lists no built-in
        connectors such as A20-C2; ordinary connectors in no harness are
        still listed.
        Note: →

===========================================================================
M. MOVING A TEST POINT (added 2026-11-23, after the first look)
===========================================================================

[ ] M1  Hover the mouse over a test contact that is on no device (any part:
        the lead, the diamond, its text).
        Expected: no diagonal resize arrows and no cross-shaped pin cursor.
        Note: →

[ ] M2  Drag that test contact in any direction and drop it.
        Expected: it moves freely, like a connector; its wire follows while
        dragging and stays attached after the drop; its size does not change.
        Note: →

[ ] M3  Click about 5–10 mm beside a test contact, on empty sheet.
        Expected: the test contact is not selected.
        Note: →

===========================================================================
P. TEST CONTACTS AS CONNECTORS, AND THEIR PIN (added 2026-11-23)
===========================================================================

Open **Phase 11/testProject/Phase11n1bDemo.dhelms** (file version 39 — the
app installed before this one cannot open it), sheet **Test contacts 11n**.
The library has two new terminals: MX-064-F (Molex female pin, part number
1-1234567-1, 0.35–0.75 mm²) and FASTON-6.3-F (no part number, 1.5–2.5 mm²).
TP10.1: pin MX-064-F, shown. TP10.2: FASTON-6.3-F, shown. TP10.3:
MX-064-F, not shown. TP10.4: no pin.

[ ] P1  Look at TP10.1–TP10.4.
        Expected: no "→ R10:1" under TP10.1 any more. Under TP10.1
        "1-1234567-1", under TP10.2 "FASTON-6.3-F", under TP10.3 and TP10.4
        nothing. The designations sit just above each test contact's wire end
        (test contacts have their own layout kind, P8), not on the lead above.
        Note: →

[ ] P2  Click TP10.3. In Properties: Pin and Show pin.
        Expected: Pin "MX-064-F  (1-1234567-1)", Show pin unticked. Tick it,
        Apply Changes: "1-1234567-1" appears under TP10.3.
        Note: →

[ ] P3  Select TP10.1, TP10.2 and TP10.4 together (Cmd-click). Look at
        Properties.
        Expected: Pin "— several —", Show pin partly ticked. Choose
        FASTON-6.3-F and Apply: all three get that pin (TP10.4's shows only
        if Show pin is ticked).
        Note: →

[ ] P4  Edit → Undo.
        Expected: one step back ("Edit Properties"); the pins as before P3.
        Note: →

[ ] P5  Give TP10.1's wire (to X90:1) a 0.5 mm² wire type in Wire
        Properties, and TP10.1 the pin FASTON-6.3-F. Run the rule check.
        Expected: a warning on that wire: "… TP10.1: its pin FASTON-6.3-F
        takes 1.5–2.5 mm², not 0.5 mm²". With MX-064-F it is gone; with no pin
        there is no warning.
        Note: →

[ ] P6  Data → Project Navigator → BOM, harness TH1 (put the TP10 set in TH1
        first if it is not), or "Test material".
        Expected: under Terminals a line MX-064-F / FASTON-6.3-F counting the
        test contacts that have that pin ("TP10.1 (test contact)").
        Note: →

[ ] P7  Export the Manufacturing workbook for TH1 (with TP10 in TH1).
        Expected: the Connector Pin Table lists TP10.1 … with "on R10:1" (or
        "on no pin") and the pin in the Terminal column. "Unassigned" does
        not list test contacts without a pin.
        Note: →

[ ] P8  Data → Database Editor → Symbol Layouts tab.
        Expected: a kind "Test contact" with a "Standard" layout; its preview
        shows TP1.1 with the pin "1-1234567-1"; its texts are Designation and
        Pin. Moving a text there moves it on every test contact (with Show pin
        ticked for the Pin). Moving Connector or Device layout texts does not
        move test contact texts. On MX-064-TP's library page, the "Symbol
        layout" drop-down lists only test contact layouts.
        Note: →

[ ] P9  Put X90 in harness TH1 and the TP10 set in no harness (Device Tree →
        Move to Harness ▸ (no harness)), with TP10.1's wire to X90:1. Then
        move X90 alone to another harness.
        Expected: refused, as for a connector at the other end: "… runs to
        TP10.1 in no harness".
        Note: →

[ ] P10 Ask Claude Code: "Give TP10.1–TP10.4 the Molex pin and show it."
        Expected: lines "TP10.n: pin “1-1234567-1”" and "… pin shown on the
        sheet"; the sheet shows it under all four.
        Note: →

===========================================================================
S. TEST CONTACTS ON A HARNESS SHEET (added 2026-11-23)
===========================================================================

[ ] S1  Put a test contact set in a harness, open that harness's sheet and
        place its contacts on it; draw a segment to one of them from the left.
        Expected: its diamond (where the wire comes in) is where the segment
        ends, and its lead points away from the segment, to the right; the
        designation reads level above it.
        Note: →

[ ] S2  Drag the node at the segment's far end above the test contact.
        Expected: the test contact turns at once: its lead now points down,
        away from the segment.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
