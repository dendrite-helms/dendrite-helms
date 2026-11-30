# Phase 6b — Hand Test List: Splices

Covers splices on logical sheets (ports added as wires are drawn), splices
on harness segments (sub-segments), sub-segment lengths (enforce / warn),
and the splice BOM rule. Design log section 63.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →". Mention the test ID when reporting
(e.g. "C5 failed").

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Test project: Phase 6/testProject/Phase6bDemo.dhelms
(a NEW file — your Phase6Demo.dhelms from the 6a tests is untouched)

It contains everything from the 6a demo, plus:
  - Sheet "Lighting": connector X10 feeds splice SP1, which branches to
    X11 and X12. Each wire has its own port on SP1 (SP1:1, :2, :3).
  - Harness sheet "Lighting Harness" (A3, not to scale):
        X10 —S1a 150— ◆SP1 —S1b 250— BP1 —S2 300— X11
                                       BP1 —S3 200— X12
    S1 (400 mm) is split by SP1 into S1a and S1b.
    Wire lengths: X10→SP1 150, X11→SP1 550, X12→SP1 450 mm.
  - SP1's wires: 1.0 + 0.5 + 0.5 = 2.0 mm² → a consumable.

The first time you open your OLD Phase6Demo.dhelms with this version, it is
upgraded automatically and a backup "Phase6Demo.dhelms.v5.bak" is written
next to it (see F3).


===========================================================================
A. SPLICES ON THE LOGICAL SHEET
===========================================================================

[ ] A1  Open "Lighting". Look at SP1.
        Expected: a filled dot labelled SP1 with three short stubs, one per
        wire (to X10, X11, X12). The label does not sit on a wire.
        Note: →

[ ] A2  Hover over SP1.
        Expected: small dotted circles appear at the free attach points
        around the dot.
        Note: →

[ ] A3  Press W, click X10 pin 2, then click on/near SP1.
        Expected: the wire ends on a free attach point; SP1 now has 4 stubs.
        Project Navigator → Nets: all four wires are in ONE net, and the new
        one ends at SP1:4.
        Note: →

[ ] A4  Delete that new wire (select it, Delete).
        Expected: SP1's 4th stub disappears. Draw it again: it becomes
        SP1:4 again (the lowest free number).
        Note: →

[ ] A5  Drag SP1.
        Expected: it snaps to the grid; all its wires follow.
        Note: →

[ ] A6  Double-click the wire X10:1 → SP1.
        Expected: Wire Properties shows To: "SP1 : 1 (Port 1)". No warning
        about a Terminal Group for the SP1 end (a splice has no terminal).
        Note: →

[ ] A7  Place a new splice: Database Editor → SPLICE-0.5to2.5mm²-IS →
        Place on Sheet, click on the Lighting sheet.
        Expected: a dot SP2 with no stubs. Wires drawn onto it give it ports.
        Note: →

[ ] A8  With 4 wires on SP1 (from A3), run Sheet → Run Design Rule Check
        on Lighting.
        Expected: an ERROR "Splice SP1: 4 wires, rated for 3."
        Delete the 4th wire again afterwards.
        Note: →


===========================================================================
B. SPLICE BOM CLASSIFICATION
===========================================================================

[ ] B1  Device Tree → Lighting Harness → SP1.
        Expected: "SP1 SPLICE-0.5to2.5mm²-IS [2 mm² — Consumable]".
        Note: →

[ ] B2  File → Project Settings…: set "Splice BOM threshold" to 1.5 mm².
        Expected: SP1 shows "[2 mm² — BOM item]". Set it to 2.0: back to
        Consumable (BOM only when STRICTLY greater). Set it back to 10.
        Note: →

[ ] B3  Draw one wire onto SP2 (the splice from A7) and give it no wire
        type.
        Expected: SP2's row in the Device Tree (under Unassigned) is amber,
        "[1 wire without type — BOM class unknown]"; DRC on that sheet warns
        that its BOM classification cannot be determined.
        (A splice over its rating, like SP1 with 4 wires, is shown red.)
        Note: →


===========================================================================
C. SPLICES ON THE HARNESS SHEET
===========================================================================

[ ] C1  Open "Lighting Harness".
        Expected: SP1 is a dark-blue diamond on the segment between X10
        and BP1; the labels read "S1a 150 mm" and "S1b 250 mm". S1b is
        drawn thicker than S1a (2 wires vs 1).
        Note: →

[ ] C2  Hover the SP1 diamond.
        Expected: "Splice SP1: 3 ports" and "2 mm² — Consumable".
        Note: →

[ ] C3  Project Navigator → Nets, Length column.
        Expected: X10:1 → SP1:1 150 mm, X11:1 → SP1:2 550 mm,
        X12:1 → SP1:3 450 mm.
        Note: →

[ ] C4  Try to drag the SP1 diamond.
        Expected: it does not move (it sits on its segment).
        Note: →

[ ] C5  Drag X10 somewhere else.
        Expected: SP1 slides along and stays on the line, at the same
        relative place between X10 and BP1.
        Note: →

[ ] C6  Right-click SP1 → "Remove Splice from Segment".
        Expected: S1a and S1b merge back into "S1 400 mm". SP1 stays in the
        Device Tree under Lighting Harness (blue dot: not on the sheet).
        Note: →

[ ] C7  Press X → pick SP1 → click on S1.
        Expected: a "Splice Position" dialog: "S1 (X10 – BP1) is 400 mm long",
        a distance, and "from X10" / "from BP1". Enter 100 from X10, OK.
        S1a 100 / S1b 300; X10→SP1 becomes 100 mm in the Navigator.
        Note: →

[ ] C8  Remove SP1 again and place it with "from BP1", 100 mm.
        Expected: S1a 300 / S1b 100.
        Note: →

[ ] C9  Place a splice on a segment WITHOUT a length (e.g. clear S3 first,
        place a splice on it; you need a second splice wired on a logical
        sheet, e.g. SP2 from A7).
        Expected: no dialog; it lands where you clicked; both parts have no
        length (dashed amber).
        Note: →

[ ] C10 Device Tree → right-click SP1 (when not on the sheet) →
        "Place on current sheet" while Lighting Harness is open.
        Expected: goes straight to "click the segment" (no list).
        Note: →

[ ] C11 Press S, click SP1, then BP1.
        Expected: refused — "A splice sits on a segment and does not branch
        the harness. Use a breakout point to branch."
        Note: →

[ ] C12 Press B and click on S1a.
        Expected: refused — S1a is split by a splice.
        Note: →

[ ] C13 Select S1a and press Delete.
        Expected: not deleted; the status bar says to remove its splice.
        Right-click S1a: "Delete Segment (remove its splice instead)" is
        greyed out.
        Note: →

[ ] C14 Right-click X10 → Remove from Harness Sheet, then run DRC.
        Expected: S1 with its parts and SP1 disappear from the sheet; DRC
        warns that connector X10 and splice SP1 are not on the sheet.
        (Reopen a fresh copy of the demo afterwards, or undo by placing
        X10 and SP1 again.)
        Note: →


===========================================================================
D. SUB-SEGMENT LENGTHS — ENFORCE (default) AND WARN
===========================================================================

[ ] D1  Double-click S1a (SP1 at 150 mm of 400).
        Expected: the dialog says "Part of S1 (400 mm): the other part is
        adjusted so they add up." Type 200 → S1b becomes 200, SP1 moves
        to the middle.
        Note: →

[ ] D2  Double-click S1a, type 450.
        Expected: refused with a message (S1 is only 400 mm), nothing
        changes.
        Note: →

[ ] D3  Right-click S1a → "Set Length of S1 (whole)…", type 600.
        Expected: S1a keeps its length (SP1 keeps its distance from X10),
        S1b grows to 600 − S1a.
        Note: →

[ ] D4  Nested splices: put SP2 (wired on a logical sheet, see A7) on S1b.
        Expected: S1b splits into "S1b-1" and "S1b-2". Then change S1a:
        S1b-1 (next to SP1) changes, S1b-2 stays the same.
        Note: →

[ ] D5  Remove SP1 while SP2 is still on S1b.
        Expected: S1a and S1b-1 merge; SP2 stays where it was; the parts
        are relabelled S1a / S1b.
        Note: →

[ ] D6  File → Project Settings… → Sub-segment lengths: "Warn". Change S1a.
        Expected: S1b does NOT change. DRC on Lighting Harness warns
        "S1a + S1b = … mm, but S1 is … mm."
        Note: →

[ ] D7  Switch back to "Enforce".
        Expected: nothing changes by itself; DRC still warns. After you
        edit S1a once more, the parts add up again and the warning is gone.
        Note: →


===========================================================================
E. NAVIGATION
===========================================================================

[ ] E1  Device Tree: under SP1, a child row "↳ Lighting Harness (harness
        sheet)". Double-click it.
        Expected: the harness sheet opens with the SP1 diamond selected.
        Note: →

[ ] E2  Command+click the SP1 diamond.
        Expected: SP1's child row is highlighted in the Device Tree.
        Note: →

[ ] E3  Command+click S1b.
        Expected: the two wires through it (X11→SP1, X12→SP1) are
        highlighted in the Device Tree.
        Note: →


===========================================================================
F. OTHER
===========================================================================

[ ] F1  Draw / Place Splice on Segment (X) is greyed out on logical sheets
        and available on harness sheets.
        Note: →

[ ] F2  On a 1:1 harness sheet, double-click a sub-segment.
        Expected: no "adjust the drawing" choices for a part (only the
        whole segment can move the drawing; the splices follow it).
        Note: →

[ ] F3  Open your old Phase 6/testProject/Phase6Demo.dhelms.
        Expected: opens normally with your changes; a backup
        "Phase6Demo.dhelms.v5.bak" appears next to it.
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------
Anything else you noticed (looks, speed, wording, ideas):

→
