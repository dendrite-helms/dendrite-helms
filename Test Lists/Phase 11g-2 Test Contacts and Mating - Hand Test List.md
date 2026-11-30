# Phase 11g-2 — Test Contacts and Mating (§169 part 2), with 11h (§170) and 11i (§171) — Hand Test List

The second part of the E30 feedback. Test contacts are a new kind of library
part (test pins, Fastons, alligator clips, banana jacks). They are placed as a
set (TP1 with TP1.1, TP1.2 …) and each contact's tip snaps onto any pin of any
connector. They are listed in a harness's BOM, or as test material. Claude Code
can now also mate connectors, renumber wires and delete an empty sheet, and
two of its refusals say more. Decided in design log §169.

Part A you test by hand in Dendrite. Part B you test by asking Claude Code;
the texts are those Dendrite writes in the **Claude Code Changes** panel.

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

1. Install the new app (quit Dendrite, open `dist/Dendrite-HELMS-0.1.0.dmg`,
   drag Dendrite HELMS onto Applications, **Replace**). Opening an older
   project upgrades it to file version 37, with a backup copy next to it.
2. Open **Phase 11/testProject/Phase11g2Demo.dhelms**, sheet **Bench
   test**. On top of the rearrange demo it has:
   - X21 CL-AUX-4F, a female 4-way connector listed under Mates with for
     CL-AUX-4 (A20's built-in A20-C2). It is placed in zone D6, not mated;
   - the test contact parts MX-064-TP (Molex test pin, female), BANANA-4M
     (banana plug, male) and CROC-RD (red alligator clip, unspecified);
   - a set TP1 of four MX-064-TP contacts in zone E2 and a set TP2 of two
     BANANA-4M in zone E1, on no pin yet;
   - a harness "TH1 Tach test harness" with its empty harness sheet;
   - an empty sheet "Spare".
3. For part B: Tools → Connect Claude Code…, the first two boxes ticked.

The tests in each part build on each other. To start again, close without
saving and open the demo again.

===========================================================================
A. BY HAND
===========================================================================

[ ] A1  Data → Database Editor, New Component…, type **Test Contact**,
        name CROC-BK, Save.
        Expected: the Attributes tab has "Designation prefix:" (TP when left
        empty) and a grey note on what a test contact is. The new part has
        one pin.
        Note: →

[ ] A2  On Bench test: Draw → Place Component (I), choose CROC-BK, click in
        an empty spot.
        Expected: the place dialog has **How many?:** (4 to start with). Set
        it to 2 and press OK: two contacts appear one under the other, TP2.1
        and TP2.2, each a short lead with an arrow tip. In the Device Tree,
        TP2 is listed with TP2.1 and TP2.2 under it.
        Note: →

[ ] A3  Drag TP1.1 so its arrow tip goes onto pin 2 of X20 (the half-circle
        end). If it points the wrong way, press R twice first (or mirror it).
        Expected: near the pin it snaps on. Under it "→ X20:2" appears, and the
        status bar says "TP1.1 on X20:2.".
        Note: →

[ ] A4  Draw a wire from TP1.1's round end to R21's free pin. Click the wire.
        Expected: the wire is on X20:2's net (the same net name as the wire
        on X20:2).
        Note: →

[ ] A5  Drag TP1.1 away from X20.
        Expected: "→ X20:2" disappears, the status bar says "TP1.1 off its
        pin.", and the wire is no longer on X20:2's net.
        Note: →

[ ] A6  Sheet → Check Design (or run the rule check as you usually do).
        Expected: a warning for each contact on no pin: "TP1.2 is on no pin:
        drag its tip onto the pin it goes on." (rule TEST_CONTACT_LOOSE).
        Note: →

[ ] A7  Data → Project Navigator → BOM tab, choose **Test material —
        test contacts in no harness**.
        Expected: a "Test contacts" heading with MX-064-TP × 4, BANANA-4M × 2
        and CROC-BK × 2; opening a line lists TP1.1 … each (with "→ X20:2"
        where it sits on a pin).
        Note: →

[ ] A8  Assign TP1 to TH1 Tach test harness (Properties panel, or Device
        Tree → move to harness). Open the BOM for **Harness — TH1 Tach test
        harness**.
        Expected: its BOM has the "Test contacts" section with MX-064-TP × 4,
        and Test material now lists only BANANA-4M and CROC-BK.
        Note: →

[ ] A9  Open the sheet TH1 Tach test harness, Draw → Place Connector /
        Device Reference (I).
        Expected: the list offers TP1.1 … TP1.4 (not the set TP1). Place
        TP1.1: it's drawn as a lead with an arrow tip, its designation, and
        under it the pin it sits on ("→ X20:2"), or "MX-064-TP — on no pin".
        Note: →

[ ] A10 File → Export Reports…, the Infrastructure workbook (with CROC-BK
        still in no harness).
        Expected: it has a "Test Material" worksheet.
        Note: →

[ ] A11 Save, close and open again.
        Expected: contacts, the pins they sit on, the BOM lines and the
        harness sheet node are all as before.
        Note: →

[ ] A12 (§171) Look at TP1.1 … TP1.4 (MX-064-TP, female) and TP2.1, TP2.2
        (BANANA-4M, male) in zones E1–E2.
        Expected: violet, each a lead from a small open diamond (where the wire
        goes) to a connector's pin end: a half-circle for the female test pins,
        a bar for the banana plugs. Clearly not a connector: no spine, no pin
        number. A CROC-RD clip placed by hand keeps the arrow tip.
        Note: →

[ ] A13 Put TP1.3 (female) on X5's pin 1 (male), and TP2.1 (male) into
        X20's pin 2 (female).
        Expected: each looks like a mated pair: the half-circle around the male
        bar, the bar inside the half-circle. Database Editor → MX-064-TP →
        Gender: Female, and changing it to Male redraws the TP1 contacts with
        bars.
        Note: →

===========================================================================
B. WITH CLAUDE CODE (open the demo again first)
===========================================================================

[ ] B1  Ask: "Connect G20:+ to A20:4."
        Expected: refused, and this time Dendrite says why: "No clean path
        from G20:+ to A20:4 on Bench test: the shortest routes are blocked by
        A20-C2. …"
        Note: →

[ ] B2  Ask: "Mate X21 onto A20-C2."
        Expected: refused: "Not mated: the place overlaps G20 and R20." (they
        are where X21 would land).
        Note: →

[ ] B3  Ask: "Move G20, R20, Q20 and R21 to zone D3, then mate X21 onto
        A20-C2."
        Expected: "Moved G20, Q20, R20 and R21 to zone D3 on Bench test; …"
        and "Mated X21 with A20-C2 on Bench test (turned to face it)". X21
        sits snapped onto A20-C2.
        Note: →

[ ] B4  Ask: "Put test contact TP1.2 on A20-C2 pin 2."
        Expected: refused: "A20-C2 is mated with X21: its cavities are taken
        — put the contact on X21's pin, or unmate first (unmate_items)."
        Note: →

[ ] B5  Ask: "Unmate X21."
        Expected: "Unmated X21 from A20-C2 on Bench test"; X21 is pulled
        straight back.
        Note: →

[ ] B6  Close without saving, open the demo again. Ask: "Move G20, R20, Q20
        and R21 to zone D3. Then put TP1.1 on A20-C2 pin 1 and TP1.2 on
        A20-C2 pin 3." (the E30 bench test: contacts straight on the cluster)
        Expected: "TP1.1 put on A20-C2:1 on Bench test", "TP1.2 put on
        A20-C2:3 on Bench test". Both arrows point into C2's cavities, with
        "→ A20-C2:1" and "→ A20-C2:3" under them.
        Note: →

[ ] B7  Ask: "Mate X21 onto A20-C2."
        Expected: refused: "TP1.1 and TP1.2 sit in A20-C2's cavities: move
        them off first (move_items)."
        Note: →

[ ] B8  Ask: "Connect TP1.1 to R20 pin 1, and put TP1.3 on X20 pin 4."
        Expected: "Wire W154: TP1.1:1 → R20:1 on Bench test" and "TP1.3 put
        on X20:4 on Bench test". A contact pointing left is mirrored, so its
        texts still read the right way round.
        Note: →

[ ] B9  Ask: "What test material does the project need?"
        Expected: Claude Code reads the test material list: 4 × MX-064-TP
        (TP1.1 → A20-C2:1, TP1.2 → A20-C2:3, TP1.3 → X20:4, TP1.4) and
        2 × BANANA-4M (TP2.1, TP2.2).
        Note: →

[ ] B10 Ask: "Renumber the wires on Bench test."
        Expected: "Renumbered 8 wires of Bench test: W145–W152". It starts
        after the wire IDs already used by other wires in no harness, because
        IDs are unique per harness.
        Note: →

[ ] B11 Ask: "Delete the sheet Spare." Then: "Delete the sheet Bench test."
        Expected: "Deleted the empty sheet Spare"; the second is refused:
        "Bench test is not deleted — on it: A20, … ; 8 wires. Only an empty
        sheet is deleted here; the user deletes others in the Sheets list."
        Edit → Undo brings Spare back.
        Note: →

[ ] B12 Ask: "Place a CLUSTER-DEMO in zone A1" (or anywhere too small).
        Expected: if it does not fit, the refusal says it is drawn as a box
        of 6 pins with no drawn symbol, and that a drawn symbol, a bigger page
        or leaving out built-in connectors (leave_out) helps.
        Note: →

===========================================================================
C. SPLICES (added 2026-11-18, item 8 of the feedback file; open the demo again)
===========================================================================

[ ] C1  Ask: "Move G20, R20, Q20 and R21 to zone D3. Place a splice
        SPLICE-0.5to2.5mm²-IS as SP20 in zone C5, and connect X20:3, X21:1 and
        X21:2 to it."
        Expected: "Placed SP20 (SPLICE-0.5to2.5mm²-IS) on Bench test", then
        "Wire W154: X20:3 → SP20:1 on Bench test", "Wire W155: X21:1 → SP20:2
        on Bench test", "Wire W156: X21:2 → SP20:3 on Bench test". Each wire
        has its own port on the dot, and no two lie on top of each other.
        Note: →

[ ] C2  Click W154 and W156.
        Expected: one net, through the splice.
        Note: →

[ ] C3  Ask: "Connect X21:3 to SP20 as well."
        Expected: "Wire W157: X21:3 → SP20:4 on Bench test", and Claude Code
        reports the new rule-check warning "Splice SP20: 4 wires, rated for
        3." The same happens when you draw a fourth wire by hand.
        Note: →

[ ] C4  Ask: "Delete wire W156 and connect X21:2 to SP20 again." (one request)
        Expected: "Deleted wire W156" and "Wire W157: X21:2 → SP20:3 on Bench
        test", in one change set. Before the fix this failed with "No
        wire_segment with id …".
        Note: →

[ ] C5  Ask: "Move X21 to zone B6."
        Expected: "Moved X21 to zone B6 on Bench test; wires routed again: W155
        and W157". The wires now leave SP20 on the side facing X21; they don't
        loop round the dot from where they were first drawn.
        Note: →

[ ] C6  Ask: "Add labels to all wires on Bench test."
        Expected: "Labelled 10 wires on Bench test: W147, …". Each wire has one
        label on its longest straight stretch (turned on a vertical one),
        showing its net name, wire ID and type. Asking again labels nothing new
        ("… had a label already"), and no net name changes.
        Note: →

===========================================================================
D. WIRE COLOURS AND DEVICES WITHOUT TERMINALS (§170, added 2026-11-18)
===========================================================================

[ ] D1  Open Phase 10/testProject/Phase10cDemo.dhelms (or any sheet with typed
        wires), sheet Power & Signals. View → **Wire Colours**.
        Expected: each typed wire is drawn in its type's colour (…-RD red,
        -BN brown, -BU blue) with a thin dark edge. Wires without a type stay
        black. Switching it off brings back the black wires. It is remembered
        when you start Dendrite again.
        Note: →

[ ] D2  With Wire Colours on: File → Export PDF… for that sheet.
        Expected: the PDF has the coloured wires too. With it off, black.
        Note: →

[ ] D3  Database Editor: open a device, e.g. RES-1K in the Test Contacts demo.
        On the Attributes tab tick **Wires end on its pins without terminals**,
        Save. Give a wire on R20 a wire type.
        Expected: no "pin has no Terminal Group assigned" warning for R20's
        pin. A connector at the other end still warns.
        Note: →

[ ] D4  Open a device with built-in connectors (e.g. CLUSTER-DEMO), change its
        description, Save, and place it again (or look at its Parts).
        Expected: its built-in connector C2 is still there. Before the fix,
        saving the device here deleted its built-in connectors and attached
        cables.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
