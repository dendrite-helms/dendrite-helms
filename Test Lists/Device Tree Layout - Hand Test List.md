# Hand Test List: Device Tree Layout (wire IDs, looms)

Spec §27 layout of the Device Tree. Design log section 80.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →" and mention the test ID when
reporting (e.g. "D3 failed").

Use a copy of Phase 6/testProject/Phase6bDemo.dhelms (nothing is written to
the file unless you save).


===========================================================================
D. LAYOUT AND WIRE IDS
===========================================================================

[ ] D1  Open the Device Tree. Look at a harness (e.g. Lighting Harness).
        Expected: under it "Connectors (n)", "Splices (n)" (if it has any)
        and "Wires (n)"; connectors and splices are inside their group.
        Note: →

[ ] D2  Look at a wire row.
        Expected: "W012   KL30   0.5 mm²  BK   530 mm   SP1:2 → X11:1" —
        wire ID, net, cross-section, colour, length, from → to. Hovering
        shows the wire type name.
        Note: →

[ ] D3  Draw a new wire and give it a wire type.
        Expected: it appears with the next free ID (higher than any before).
        Delete it and draw another: the new one gets a NEW number — a
        deleted wire's ID is never given out again.
        Note: →

[ ] D4  Wire Properties (right-click a wire → Wire Properties…).
        Expected: a "Wire:" line with its ID (W0xx).
        Note: →

[ ] D5  Project Navigator → Nets.
        Expected: wire rows show their IDs (W0xx) instead of "Wire 1".
        Note: →

[ ] D6  Two sheets joined by matching ports, with a wire on each side going
        to a connector of the same harness (see the gaps list, P1–P2).
        Expected: the Device Tree shows ONE wire row with ONE ID, from the
        pin on sheet 1 to the pin on sheet 2 (e.g. X1:1 → X5:2); Wire
        Properties on either part shows the same ID and "continues through a
        sheet port". On the harness sheet it gets a length from connector to
        connector.
        Note: →


[ ] D7  Double-click a wire row in the Device Tree (a logical sheet open).
        Expected: its sheet opens if needed and the WHOLE wire is selected
        (orange) and centred; no dialog. For a wire continuing through a
        port, the part on the open sheet is shown without switching sheets.
        On a harness sheet: its segments are selected. Wire Properties stays
        on right-click.
        Note: →


===========================================================================
L. LOOMS
===========================================================================

[ ] L1  Right-click a harness (or its "Wires" group) → New Wire Loom…, name
        it "Lamp feeds".
        Expected: a "🔗 Lamp feeds (0)" entry appears under Wires.
        Note: →

[ ] L2  Right-click a wire of that harness → Loom ▸ Lamp feeds.
        Expected: the wire moves under the loom; the loom count goes up.
        "Loom ▸ Not in a loom (standalone)" moves it back.
        Note: →

[ ] L3  Right-click a wire → Loom ▸ New Loom….
        Expected: asks for a name, creates the loom and puts the wire in it.
        Note: →

[ ] L4  Wire Properties → Loom field.
        Expected: lists the looms of the wire's harness; choosing one and OK
        moves the wire there. For a wire in no harness the field is greyed.
        Note: →

[ ] L5  Right-click a loom → Rename Loom… / Delete Loom.
        Expected: rename works; deleting keeps the wires (standalone).
        Note: →

[ ] L6  Put a wire in a loom, then move the wire to another harness
        (right-click the wire → Harness ▸ another harness).
        Expected: it leaves the loom and shows as standalone in the other
        harness.
        Note: →


===========================================================================
K. THE TREE KEEPS YOUR PLACE (design log §81)
===========================================================================

[ ] K1  Open a project.
        Expected: only the top level shows — sections, "Harnesses" with the
        harness names, "Wires not in a harness", "Unassigned"; everything
        below is collapsed.
        Note: →

[ ] K2  Open one harness and its Wires group, scroll down so the top of the
        tree is out of view, select a wire and put it into a loom (or change
        anything else that refreshes the tree).
        Expected: the tree stays where it was — same harness open, the other
        harnesses still collapsed, no jump to the top; the wire stays
        selected (its loom opens so you can see it).
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------
Anything else you noticed (looks, speed, wording, ideas):

→
