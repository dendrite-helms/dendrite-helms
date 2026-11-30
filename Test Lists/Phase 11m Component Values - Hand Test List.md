# Phase 11m — Component Values - Hand Test List

A device component now has a **Value** ("2.2 kΩ", "2N3904", "10 A") and a
**Rating** ("1/4 W"). Every item made from it shows the value under its
designation, unless the item has its own value. A **Show value** tick hides
it on one item. The BOM gets Value and Rating columns, and different values
are on different lines. Claude Code can read and set values. This was decided
in design log §175 (from `Dendrite_improvements.md` §2 and
`Dendrite_MCP_fixes.md` §13). Not covered: values on connectors, wires or
splices (they have none), and a per-sheet switch to hide values (left for
later).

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
2. Open **Phase 11/testProject/Phase11mDemo.dhelms**, sheet **Values 11m**:
   - R1 RESISTOR-1K (Value 1 kΩ, Rating 1/4 W) and R2 RESISTOR-2K2
     (2.2 kΩ, 1/4 W), drawn with the starter Resistor symbol;
   - R3 and R4 from the generic RESISTOR (it has no value), each with its
     own value on the item: 4.7 kΩ and 10 kΩ;
   - R5, another RESISTOR-1K, with Show value off;
   - Q1 TRANSISTOR-NPN (Value 2N3904), drawn as a generated box;
   - all six are in the vehicle section **Bench 11m**.
   The sheet **Bench test** (R20, R21, Q20) has no values: it shows how a
   sheet without values looks.
3. For the C tests: Tools → Connect Claude Code…, tick the first two boxes
   (read, change) and also "Let Claude Code add new components to the
   library" and "…and change components that are already there". Start
   Claude Code in a terminal.

The tests build on each other in order. To start again, close the project
without saving and open the demo again.

===========================================================================
S. ON THE SHEET
===========================================================================

[ ] S1  Look at R1 and R2 on Values 11m.
        Expected: above each resistor its designation, and right under it
        (between the designation and the resistor body, not touching the
        body) the value: R1 "1 kΩ", R2 "2.2 kΩ". The rating (1/4 W) is not
        drawn.
        Note: →

[ ] S2  Look at R3 and R4.
        Expected: "4.7 kΩ" under R3 and "10 kΩ" under R4, laid out like R1.
        Note: →

[ ] S3  Look at R5.
        Expected: only "R5", no value (its Show value is off).
        Note: →

[ ] S4  Look at Q1.
        Expected: "Q1" (bold) top left inside the box, "2N3904" under it at
        the same height, not bold. The box is small, so the component name
        "TRANSISTOR-NPN" is written just under the box, in full, with no
        line through it.
        Note: →

[ ] S5  Open the sheet Bench test.
        Expected: R20, R21 and Q20 look exactly as before (no value line,
        their names where they were).
        Note: →

[ ] S6  File → Export PDF… for Values 11m, and open the PDF.
        Expected: the values are printed as on the screen (S1–S4).
        Note: →

===========================================================================
P. PROPERTIES PANEL
===========================================================================

[ ] P1  Click R1. Look at Item Properties.
        Expected: new rows Value and Rating, and a "Show value" tick (ticked).
        The Value box is empty with "1 kΩ" in grey; Rating is empty with
        "1/4 W" in grey (the component's values).
        Note: →

[ ] P2  Type 3.3 kΩ in Value and press Enter.
        Expected: R1 on the sheet shows "3.3 kΩ" at once. The Device Tree row
        reads "R1  RESISTOR-1K  3.3 kΩ".
        Note: →

[ ] P3  Edit → Undo.
        Expected: the menu said "Undo Edit Properties"; R1 shows "1 kΩ"
        again.
        Note: →

[ ] P4  Click R3. Clear its Value box and press Enter.
        Expected: R3 has no value line any more (the generic RESISTOR has
        no value). Typing 4.7 kΩ again brings it back.
        Note: →

[ ] P5  Click R2, untick "Show value", click Apply Changes.
        Expected: the value under R2 disappears; R2 is still in the BOM with
        2.2 kΩ (B1).
        Note: →

[ ] P6  Click a connector on any sheet, then select two items at once.
        Expected: no Value, Rating or Show value rows in either case.
        Note: →

===========================================================================
L. LIBRARY (Data → Database Editor)
===========================================================================

[ ] L1  Choose RESISTOR-2K2 on the Components tab, Edit….
        Expected: under Designation prefix, two new boxes, Value
        ("2.2 kΩ") and Rating ("1/4 W"). Their tooltips say where each is
        shown.
        Note: →

[ ] L2  Change Value to 2.4 kΩ, OK.
        Expected: R2 on the sheet follows ("2.4 kΩ", if Show value is on
        again). Every other item of RESISTOR-2K2 would follow too.
        Note: →

[ ] L3  Edit the generic RESISTOR: give it Value 1 kΩ, OK.
        Expected: R3 and R4 keep their own values (4.7 kΩ, 10 kΩ). Only an
        item without its own value would show 1 kΩ.
        Note: →

[ ] L4  Database Editor → Symbols…, choose Resistor, Edit…. Use the Field
        tool and click below the resistor.
        Expected: the list offers "Value  {VALUE}" and "Rating  {RATING}".
        Place {VALUE} below the body, save. R1–R4 now show their values
        there instead of under the designation. A {RATING} field placed the
        same way shows "1/4 W".
        Note: →

[ ] L5  Symbol Layouts tab, a Device layout.
        Expected: the text list has a new entry "Value"; the preview shows
        "12 V" under "A1". Moving or hiding it changes Q1's value in the
        same way (when Q1's component uses that layout).
        Note: →

===========================================================================
B. BOM AND EXPORTS
===========================================================================

[ ] B1  Data → Project Navigator → BOM, choose "Section — Bench 11m".
        Expected: columns Part number, Name, Value, Rating, Internal P/N,
        Description, Qty, Unit, Note. Lines: RESISTOR-1K 1 kΩ qty 2 (R1,
        R5); RESISTOR-2K2 2.2 kΩ; RESISTOR 4.7 kΩ and RESISTOR 10 kΩ on
        separate lines; TRANSISTOR-NPN 2N3904.
        Note: →

[ ] B2  Choose a harness BOM.
        Expected: no Value or Rating columns (nothing in it has a value);
        the columns are as before.
        Note: →

[ ] B3  Export… with "Infrastructure — all devices, a worksheet per
        section" ticked, Excel. Open the workbook.
        Expected: All Devices and the Bench 11m worksheet have the Value
        and Rating columns with the same lines as B1. Sheets without values
        keep their old columns.
        Note: →

===========================================================================
R. RELEASED SHEETS, SAVING
===========================================================================

[ ] R1  Sheet → Release Revision… for Values 11m. Then give R4 the value
        22 kΩ in Properties.
        Expected: the sheet is marked changed since its release, and its
        list of changes names R4's value.
        Note: →

[ ] R2  Save, close, and open the file again.
        Expected: every value, own value and Show value tick is as you left
        it.
        Note: →

[ ] R3  Open an older project of your own.
        Expected: it opens as before; nothing on its sheets has changed.
        Note: →

===========================================================================
C. CLAUDE CODE
===========================================================================

[ ] C1  Ask: "What are the values of the resistors on Values 11m?"
        Expected: R1 1 kΩ, R2 2.2 kΩ, R3 4.7 kΩ and R4 10 kΩ (said to be
        their own), R5 1 kΩ (hidden on the sheet).
        Note: →

[ ] C2  Ask: "Give R4 the value 22 kΩ."
        Expected: the Changes panel line reads "R4: value “22 kΩ” (its own)";
        the sheet shows it; Undo takes it back.
        Note: →

[ ] C3  Ask: "Give X1 a value of 1 k." (any connector)
        Expected: refused: "… is a connector: only devices have a value."
        Nothing changes.
        Note: →

[ ] C4  Ask: "Fill in the values of R20 and R21 on Bench test from their
        component name."
        Expected: Claude Code sets Value "1 kΩ" on the component RES-1K (one
        change for both); R20 and R21 show it on Bench test.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
