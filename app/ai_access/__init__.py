# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — AI access (Phase 10a, design log §149, §150): an MCP server
inside the app through which an AI client (Claude Code) reads the open
project and points at items on the canvas.

    gui_call   hands a call from the server's thread to the Qt GUI thread
    tools      the read tools (plain functions, run on the GUI thread)
    server     the MCP server (official `mcp` package), its key, settings
               and the recent-request log

Named ai_access, not mcp: `python app/main.py` puts app/ on the import path,
where a package called mcp would hide the `mcp` package itself.
"""
