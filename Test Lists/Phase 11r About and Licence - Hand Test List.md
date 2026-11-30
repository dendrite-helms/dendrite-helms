# Phase 11r — About Window and Licence - Hand Test List

Built on 2026-11-30 (design log §183): Dendrite HELMS is published under the
GNU AGPLv3. This list covers the new About window and the Help menu. No demo
project is needed; any project or none will do. Not covered: the GitHub
repository itself (you look at it on GitHub before making it public).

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

Install the new app (dist/Dendrite-HELMS-0.1.0.dmg, Replace).

===========================================================================
A. ABOUT AND LICENCE
===========================================================================

[ ] A1  On the Mac, open the app menu "Dendrite HELMS" (left of File).
        Expected: "About Dendrite HELMS" is there. (Run from the source folder,
        the menu may be called "Python": the item is there too.)
        Note: →

[ ] A2  Choose it.
        Expected: a window with the app icon, "Dendrite HELMS", "Harness,
        Electrical Logic Manager and Simulations", "Version 0.1.0 · file
        version 41", "Copyright © 2026 Dendrite HELMS contributors", the
        licence notice (free software, GNU Affero General Public License,
        version 3 or later, WITHOUT ANY WARRANTY), the source address
        https://github.com/dendrite-helms/dendrite-helms and a grey line naming
        the libraries it is built on. Nothing personal in it.
        Note: →

[ ] A3  Click Licence….
        Expected: a window with the full licence text, starting "GNU AFFERO
        GENERAL PUBLIC LICENSE, Version 3, 19 November 2007".
        Note: →

[ ] A4  Click the source address in the About window, and also choose Help →
        Source Code on GitHub.
        Expected: both open the repository's page in your browser (until it is
        public, GitHub shows it only to you).
        Note: →

===========================================================================
L. THE LOGO (§184)
===========================================================================

[ ] L1  Look at the installed app in Applications, the Dock and Finder.
        Expected: the new symbol: on a navy tile, a white trunk rising from
        the bottom, splitting left and right and again into two orange wires
        up and two blue wires to the sides, each ending in an outlined connector. If the Dock still
        shows the old one, macOS is caching it: restart the Dock or the Mac.
        Note: →

[ ] L2  Help → About Dendrite HELMS.
        Expected: the same new symbol at the top left.
        Note: →

[ ] L3  Open resources/logo/github-social-preview.png and dendrite-logo.svg
        (Quick Look: select and press Space).
        Expected: you are happy with how they look before they go on GitHub.
        Note: →

===========================================================================
D. DOWNLOADS (§185) — after the version 0.1.0 release is drafted
===========================================================================

[ ] D1  On GitHub open Releases → the draft "Dendrite HELMS 0.1.0".
        Expected: the hand-built Mac .dmg and three automatic builds (macOS
        .dmg, Windows .zip, Linux .tar.gz), all three named …-AUTOMATIC-BUILD,
        and the release text with the "not tested by hand" warning.
        Note: →

[ ] D2  Download the automatic Mac build, open the disk image.
        Expected: besides the app and the Applications shortcut, a file
        "READ ME FIRST - AUTOMATIC BUILD.txt" with the warning.
        Note: →

[ ] D3  (If you have a Windows PC or a Linux machine) download its build,
        unpack it and start the program.
        Expected: unknown — that is the point. Note whether it starts, what
        works, and what does not.
        Note: →

---------------------------------------------------------------------------
GENERAL REMARKS
---------------------------------------------------------------------------

Note: →
