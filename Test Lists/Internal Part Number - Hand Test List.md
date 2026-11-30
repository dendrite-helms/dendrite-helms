# Internal Part Number — Hand Test List

Covers the internal part number on library components: entering it, the
uniqueness check, where it shows, library export / import. Design log
section 140.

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

Any project, e.g. Phase 8/testProject/Phase8c2Demo.dhelms (opening it
upgrades it to schema version 26). Close without saving to repeat.


[ ] N1  Database Editor → edit DT04-2P → General: "Internal part number:"
        under Part number. Type DH-0001, OK.
        Expected: saved; the library list shows "DT04-2P … · DH-0001"; its
        Info tab and tooltip show it.
        Note: →

[ ] N2  Edit DT06-2S, type dh-0001 (other case), OK.
        Expected: refused: "The internal part number dh-0001 is already
        used by DT04-2P." The dialog stays open.
        Note: →

[ ] N3  Leave it empty on several components.
        Expected: allowed — only given numbers must be unique.
        Note: →

[ ] N4  Library search: type DH-0001.
        Expected: DT04-2P is found.
        Note: →

[ ] N5  Project Navigator → BOM (a harness with DT04-2P connectors).
        Expected: an "Internal P/N" column after Name, DH-0001 on its line.
        Export… (Excel / CSV / PDF): the same column.
        Note: →

[ ] N6  Library → Export, then Import into a project where another
        component already has DH-0001.
        Expected: DT04-2P comes without it, and the import summary says
        "Internal part number left out (already used by another
        component): DT04-2P (DH-0001)".
        Note: →


---------------------------------------------------------------------------
GENERAL REMARKS — the ERP side, columns you would want
---------------------------------------------------------------------------

→
