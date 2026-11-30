# Hand Test List: Gaps closed before Phase 7

Sheet ports joining nets across sheets, T-junctions, and the cleanup found
by the new code checks. Design log section 75.

---------------------------------------------------------------------------
HOW TO MARK
---------------------------------------------------------------------------

    [x]  works as described
    [!]  does NOT work, or behaves differently — please add a note
    [-]  skipped / not tested
    [ ]  not done yet

Write what you noticed after "Note: →" and mention the test ID when
reporting (e.g. "P3 failed").

---------------------------------------------------------------------------
BEFORE YOU START
---------------------------------------------------------------------------

Use any project with two logical sheets, e.g. a copy of
Phase 6/testProject/Phase6bDemo.dhelms ("Power & Signals" and "Lighting"
already have a TO_LIGHTS port each). Nothing is written to the file unless
you save.


===========================================================================
P. SHEET PORTS JOIN NETS ACROSS SHEETS
===========================================================================

[ ] P1  On sheet 1, draw a wire from a connector pin to empty canvas (a loose
        end). Press P and click near that loose end; name the port FEED.
        Expected: the port lands exactly on the wire's end. The wire's net is
        now called FEED (double-click / right-click → Wire Properties shows
        Net: FEED).
        Note: →

[ ] P2  On sheet 2, do the same with another connector and a port FEED.
        Expected: Project Navigator → Nets shows ONE net "FEED" with both
        wires; its Sheet column says "2 sheets: …", and each wire row shows
        its own sheet.
        Note: →

[ ] P3  Press W, start at a pin and click near a port's connection point
        (the left end of the port arrow).
        Expected: a green circle marks it; the click ends the wire exactly
        on the port and the wire gets the port's net name.
        Note: →

[ ] P4  Drag a port onto (near) the end of another wire.
        Expected: it snaps onto the wire end; the old wire loses the name,
        the new one gets it.
        Note: →

[ ] P5  Draw two unrelated wires on two different sheets (no ports, no
        labels).
        Expected: their automatic names differ (e.g. Net7 and Net8) and the
        Navigator lists them as two separate nets.
        Note: →

[ ] P6  Run DRC (Project Navigator → Warnings → Run DRC) with:
        a) a port that is not on any wire,
        b) a port whose name exists on no other sheet,
        c) two ports with the same port name but different net names.
        Expected: a) "is not on a wire" (warning), b) "has no port of the
        same name on another sheet" (warning), c) "matching ports must name
        the same net" (error).
        Note: →

[ ] P7  Net labels: put a label GND on sheet 1 and a label GND on sheet 2.
        Expected: the Navigator shows one GND net with the wires of both
        sheets (same name on any sheet = one net).
        Note: →


[ ] P8  Right-click a sheet port.
        Expected: "Go to Matching Port on "<sheet>"" for each port of the same
        name on another sheet (or "No matching port…"), "Edit Port…",
        "Rotate R", "Delete Port". Go to… opens that sheet with the matching
        port selected and centred.
        Note: →

[ ] P9  Double-click a port.
        Expected: the port dialog opens with its current name, net name and
        direction; changing the name renames the net of its wire.
        Note: →

[ ] P10 Select a port and press R (several times).
        Expected: it turns 90° clockwise each time around its connection
        point, so it stays on its wire end; the text stays readable (never
        upside down; vertical text reads bottom to top). The rotation is
        kept after reopening the sheet.
        Note: →

[ ] P11 Two sheets joined by matching ports, wires without a type. Give the
        wire on sheet 1 a wire type (T tool, or Wire Properties).
        Expected: the wire on sheet 2 gets the same type; the status bar says
        "Wire type also set on 1 wire joined through sheet ports."
        Note: →

[ ] P12 Give a wire a type, put a port on it, then on another sheet put the
        matching port on an UNTYPED wire.
        Expected: that wire takes the type as soon as the port joins it.
        Note: →

[ ] P13 Two wires with DIFFERENT types joined by matching ports; run DRC.
        Expected: neither type is overwritten; DRC warns "… are one wire but
        have different wire types (…)".
        Note: →


[ ] P14 Select a port and press Y, then X (horizontal port), then rotate it
        upright with R and press X, then Y.
        Expected: Y turns a horizontal port round (left/right flip), X does
        nothing to it; on an upright port X turns it round and Y does
        nothing. It stays on its wire end; the text stays readable.
        Note: →

[ ] P15 (design log §103) A wire on sheet A runs to port CAN_H; on sheet B
        the matching port CAN_H continues it. On A: Wire Properties → Net →
        CAN_HIGH → OK.
        Expected: the net is CAN_HIGH on A and B; both ports are now called
        CAN_HIGH (they were called after the net) and still joined (no
        PORT_UNMATCHED in DRC). Open B: its wire's net and labels say
        CAN_HIGH. With B visible side by side, it changes within ~½ second.
        Note: →

[ ] P16 A port with its own name (e.g. P7, net FEED) on both sheets; rename
        the net FEED → FEED_15.
        Expected: the ports keep the name P7, their net becomes FEED_15 on
        both sheets.
        Note: →

[ ] P17 Put a net label on the CAN_HIGH wire on A and edit its text to
        CAN_HI (double-click the label).
        Expected: the whole net is renamed — the port and sheet B too.
        Note: →

[ ] P18 On sheet B, label another wire TAKEN. On A, rename the port net to
        TAKEN.
        Expected: refused: "A net named 'TAKEN' already exists on sheet
        'Sheet B'…"; nothing changes.
        Note: →

[ ] P19 (follow-up) In Phase7bDemo, on Power & Signals: the wire at port
        "Lights" has the label KL30_Lights (two names on one wire). Double-
        click that label and rename it LIGHT_MAIN.
        Expected: the port is called LIGHT_MAIN on Power & Signals AND on
        Lighting; Lighting's wire is LIGHT_MAIN; no "different labels"
        warning.
        Note: →

[ ] P20 Use the Wire Type tool (T) on a wire that runs to a port, so it
        gets a label showing the net; double-click that label and type a new
        name.
        Expected: the net is renamed on both sheets (the label keeps only
        showing it).
        Note: →

[ ] P21 Double-click a port, type a new Net name, keep the port name.
        Expected: the net is renamed on both sheets; both ports keep their
        name and stay joined (no PORT_NET / PORT_UNMATCHED in DRC).
        Note: →

[ ] P22 (design log §104) In Phase7bDemo, PortTest02 (Power & Signals) and
        PortTest03 (Lighting) were disconnected by an earlier rename. Double-
        click PortTest02 and rename it PortTest03.
        Expected: the two ports are connected again (right-click → "Go to
        Matching Port on Lighting" is offered).
        Note: →

[ ] P23 Double-click one of the connected ports and rename it (e.g.
        KL30_PORT).
        Expected: the port on the other sheet is renamed too; they stay
        connected; status "… on 2 sheets — still connected".
        Note: →

[ ] P24 Right-click that port → Rename and Disconnect… (the dialog says so)
        and give it another name.
        Expected: only this port changes; the other sheet's port keeps its
        name; "Go to Matching Port" is gone. With the Net name left empty, its
        net changes on this sheet only.
        Note: →

[ ] P25 With a connected pair, Edit Port and rename it to the name of
        another, different port.
        Expected: refused, pointing to Rename and Disconnect…; nothing
        changes. Right-click on a port with no partner: "Rename and
        Disconnect…" is greyed out.
        Note: →

[ ] P26 (design log §115) Phase8aDemo: Power & Signals and Lighting both
        have a port TO_Indicators, with different nets (DRC: PORT_NET).
        Double-click either port → OK.
        Expected: both sheets' wire is now on net KL30_Ind; no PORT_NET.
        Note: →

[ ] P27 Press P to add a port; open the Port name drop-down.
        Expected: the ports of the other sheets are listed (hover: their net
        and sheet). Choosing one shows "Connects to … — net …" and the net
        field's grey text is that net; typing a new name says "A new port".
        Note: →

[ ] P28 Add a port matching an existing one, leave the net empty, put it on
        a wire.
        Expected: the wire's net is the connection's net (the same name on
        both sheets). Type another net name instead: the matching port on
        the other sheet takes that net too.
        Note: →

[ ] P29 Put a wire label on a wire that runs through a sheet port to another
        sheet. Drag the port several times, sideways and up or down, on each
        of the two sheets.
        Expected: the label keeps the same wire ID (e.g. W061) while dragging
        and after dropping, on both sheets; the next new wire gets the next
        free ID (no IDs used up by the drags).
        Note: →

[ ] P30 Grid Settings: set the snap grid to 2 mm. Drag a sheet port that is
        on a wire end, and one on no wire; place a new port on the middle of
        a straight wire.
        Expected: the ports move in 2 mm steps, like connectors; the wire end
        stays on its port; the new port lands on the wire at a 2 mm grid
        point (its net named as before).
        Note: →

[ ] P31 Draw a wire from a connector pin, Wire Properties → net "Left_Radar".
        Place a new port "PortRadar" on its loose end, net field empty.
        Expected: the net stays Left_Radar; the port shows "PortRadar
        (Left_Radar)". Rename the net in Wire Properties: the port name stays
        PortRadar.
        Note: →

[ ] P32 On another sheet, draw a wire (automatic net, e.g. Net12) and place
        a port "PortRadar" on it, net field empty.
        Expected: that wire's net becomes Left_Radar too; no PORT_NET in DRC.
        Try it the other way round as well (port on the automatic wire
        first, then on the named one): both end up Left_Radar.
        Note: →

[ ] P33 Name the second sheet's wire "Right_Radar" before putting the port
        on it.
        Expected: both nets keep their names; the status bar says the port
        carries Right_Radar here but Left_Radar on the other sheet; DRC shows
        PORT_NET.
        Note: →

[ ] P34 On one sheet draw a wire that touches no pin (both ends loose) and
        put a port "PortRadar" on its end. On another sheet put "PortRadar"
        on a wire whose net is Radar_KL30 — in either order.
        Expected: the loose wire's net becomes Radar_KL30 (hover it / Wire
        Properties), without opening its sheet in between. Renaming
        Radar_KL30 later renames it there too.
        Note: →


===========================================================================
T. T-JUNCTIONS (deliberate junctions, design log §76)
===========================================================================

[ ] T1  Draw a straight wire. Press W, start somewhere else and move close to
        the MIDDLE of that wire.
        Expected: an orange circle appears on the wire; clicking there ends
        the new wire on it and creates a junction dot.
        Note: →

[ ] T2  Check the two wires' nets (Wire Properties or the Navigator).
        Expected: they are the same net.
        Note: →

[ ] T3  Draw a wire that CROSSES another wire (passes over it, ends beyond).
        Expected: no dot, the nets stay separate.
        Note: →

[ ] T4  Click the junction dot (it turns orange) and press Delete.
        Expected: the dot disappears and the two wires are separate nets
        again.
        Note: →

[ ] T5  View → untick "Snap to Wire Middles (T-junctions)". Draw a wire
        ALONGSIDE an existing wire to the same connector pin or splice,
        clicking close to the existing wire on the way.
        Expected: no orange circle, the clicks do not end your wire, and no
        junction is made — the two wires stay separate wires. Tick the
        option again afterwards ("Snap to Wire Ends" is a separate option).
        Note: →

[ ] T6  Make a junction (T1), then right-click the dot → "Replace with
        Splice…" (pick a splice if asked).
        Expected: a splice SP# replaces the dot; the wire running through is
        split there and all three wire ends sit on the splice's ports
        (stubs). All three wires are one net and keep their wire types; the
        splice appears in the Device Tree with its BOM class.
        Note: →

[ ] T7  Run DRC on a sheet with a junction, and on one where a loose wire end
        lies on another wire WITHOUT a junction (draw it with T5's option
        off).
        Expected: junction → warning "… the harness needs a splice there
        (right-click the dot → Replace with Splice)"; loose end without a
        junction → warning "… lies on another wire without a junction —
        they are not connected".
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------
Anything else you noticed (looks, speed, wording, ideas):

→
