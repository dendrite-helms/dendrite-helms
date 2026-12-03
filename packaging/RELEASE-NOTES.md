## What's new in 0.1.1

**The Dendrite guide**, in the program under **Help** and on GitHub in `docs/guide/`:

- **Getting Started**: a small trailer lighting harness in ten steps, from an empty
  project to its BOM. **Help → Open Example Project** opens the finished result.
- **The User Guide**: nine chapters (projects and sheets, the library, drawing and
  wiring, nets and labels, harness sheets, outputs, revisions, Claude Code,
  preferences), each ending with "Try it".
- **F1** (or **Cmd+?** on a Mac) opens the guide at the page for what you are doing.
- **Keyboard Shortcuts**, the **Glossary**, a search over every page, and **Help →
  Report a Problem…**, which opens a problem report with your version and system
  filled in.

This version passed the automatic tests but was not tried by hand before release.

## Downloads

| File | What it is |
|---|---|
| `Dendrite-HELMS-<version>-macos-arm64.dmg` | **The Mac app, built by the maintainer** (Apple Silicon Macs). Added by hand. |
| `…-macos-arm64-AUTOMATIC-BUILD.dmg` | The Mac app, built automatically by GitHub |
| `…-windows-x64-AUTOMATIC-BUILD.zip` | Windows: unpack, then start `Dendrite HELMS.exe` |
| `…-linux-x64-AUTOMATIC-BUILD.tar.gz` | Linux: unpack, then start `Dendrite HELMS` (needs `libxcb-cursor0 libegl1 libgl1`) |

> **⚠ Automatic builds are not tested by hand.** Files marked `AUTOMATIC-BUILD` were
> built by GitHub from the source code when this version was tagged. Nobody has installed
> or tried them; they may not start, or parts may not work on your system. Windows and
> Linux are not tested regularly yet. The programs are not signed: Windows SmartScreen
> warns on first start ("More info" → "Run anyway"), macOS asks once (System Settings →
> Privacy & Security → "Open Anyway"). Please report what happens, working or not, under
> **Issues**: your system, what you did, what you saw.

Installing from the source code (all systems) is described in the README.

Dendrite HELMS is free software under the GNU Affero General Public License v3 or later,
**without any warranty**.
