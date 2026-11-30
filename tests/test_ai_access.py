# SPDX-License-Identifier: AGPL-3.0-or-later
"""
AI access (Phase 10a, design log §149, §150): the read tools answer from the
open project in the UI's words, `show` points at things on the canvas, and
the MCP server lets in only requests with the key and without an Origin.
"""

from __future__ import annotations

import asyncio
import os
import socket
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtWidgets import QApplication

from app.ai_access import tools
from app.ai_access.tools import ToolRefusal
from app.database.connection import db
from app.database.undo import undo
from app.models.project import project
from app.utils.settings import app_settings
from test_device_parts import _items, _place, lib, qapp  # noqa: F401  (fixtures)
from test_lead_fitting import _drop_end, _leads, _pin


def _wire(lib, a: tuple[str, str], b: tuple[str, str]) -> None:
    from app.models.net import Point
    p, q = _pin(lib, *a), _pin(lib, *b)
    lib["win"]._scene.wire_drawn.emit([Point(p.x, p.y), Point(q.x, p.y), Point(q.x, q.y)])
    undo.mark()


@pytest.fixture
def drawn(lib):
    """PUMP-KIT A1 in Engine, a DT04-2P X5 in harness Body wired to a DT06-2S X6."""
    a1 = _place(lib, lib["asm"], "A1", 60, 80, section=lib["sec"])
    _place(lib, lib["recep"], "X5", 200, 60, harness=lib["har"])
    _place(lib, lib["plug"], "X6", 300, 60, harness=lib["har"])
    _wire(lib, ("X5", "1"), ("X6", "1"))
    lib["a1"] = a1
    return lib


# ── The read tools ──────────────────────────────────────────────────────────

def test_project_view_and_items(drawn):
    p = tools.get_project()
    assert p["name"] == "Parts" and p["unsaved_changes"] is True
    assert {"number": "1", "name": "S", "kind": "logical sheet"} in p["sheets"] or \
        any(s["name"] == "S" and s["kind"] == "logical sheet" for s in p["sheets"])
    assert {"name": "Body", "harness_sheet": ""} in p["harnesses"] and p["vehicle_sections"] == ["Engine"]
    assert p["counts"]["wires"] >= 1

    items = tools.list_items(type="device")["items"]
    assert [i["designation"] for i in items] == ["A1"] and items[0]["vehicle_section"] == "Engine"
    assert items[0]["drawn_on"] == ["S"]
    body = tools.list_items(harness="Body")["items"]
    assert {i["designation"] for i in body} == {"X5", "X6"}
    page = tools.list_items(limit=2)
    assert len(page["items"]) == 2 and page["next_offset"] == 2 and page["total"] > 2

    a1 = tools.get_item("a1")                         # any case
    assert a1["component"] == "PUMP-CTRL" and a1["device_assembly"] == "PUMP-KIT"
    assert {(p["designation"], p["role"]) for p in a1["parts"]} >= {("A1-X1", "builtin"), ("A1-X3", "fitted")}
    x3 = tools.get_item("A1-X3")
    assert x3["part_of"] == {"item": "A1", "as": "fitted"} and x3["component"] == "MX-2S"
    x5 = tools.get_item("X5")
    assert x5["harness"] == "Body" and x5["pins"][0]["pin"] == "1" and x5["pins"][0]["wires"]

    lib = drawn
    lib["win"]._scene.clearSelection()
    _items(lib)["X6"].setSelected(True)
    view = tools.get_view(lib["win"])
    assert view["active_sheet"] == "S" and view["selection"] == [{"kind": "item", "designation": "X6"}]


def test_nets_reports_and_checks(drawn):
    net = tools.get_net(tools.get_item("X5")["pins"][0]["net"])
    assert net["pins"] == ["X5:1", "X6:1"] and len(net["wires"]) == 1 and net["sheets"] == ["S"]
    assert any(n["net"] == net["net"] for n in tools.list_nets()["nets"])
    wires = tools.wire_list("Body")["wires"]
    assert len(wires) == 1 and wires[0]["from_end"] == "X5:1" and "connection_id" not in wires[0]
    bom = tools.bom("harness", "Body")
    assert any(ln["name"] == "DT04-2P" for ln in bom["lines"])
    assert any(ln["category"] == "Device assemblies" for ln in tools.bom("infrastructure")["lines"])
    assert tools.manufacturing("Body", "pin_table")["rows"][0]["connector"] == "X5"
    drc = tools.run_drc()
    assert drc["checked"] == ["S"] and all({"severity", "rule", "message"} <= f.keys() for f in drc["findings"])


def test_library(drawn):
    found = tools.search_library("DT0", "connector")["components"]
    assert [c["name"] for c in found] == ["DT04-2P", "DT06-2S"]
    kit = tools.get_component("PUMP-KIT")
    assert kit["device"] == "PUMP-CTRL"
    assert kit["fitted_connectors"] == [{"slot": "X3", "connector": "MX-2S", "on_cable": "W2",
                                         "conductor_to_cavity": {"1": "1", "2": "2"}}]
    dev = tools.get_component("PUMP-CTRL")
    assert dev["built_in_connectors"] == [{"slot": "X1", "connector": "ECU-HDR-4"}]
    assert [c["end_connector"] for c in dev["attached_cables"]] == ["X2 DT06-2S", "flying leads"]
    assert dev["device_assemblies"] == ["PUMP-KIT"]


def test_refusals_say_why(drawn):
    with pytest.raises(ToolRefusal, match='No item "ZZ9"'):
        tools.get_item("ZZ9")
    with pytest.raises(ToolRefusal, match='No harness "Nope". Harnesses: "Body"'):
        tools.wire_list("Nope")
    with pytest.raises(ToolRefusal, match="sheet is one of"):
        tools.manufacturing("Body", "colours")
    with pytest.raises(ToolRefusal, match='No net "CAN_X"'):
        tools.get_net("CAN_X")
    project.close_project(save=False)
    with pytest.raises(ToolRefusal, match="No project is open in Dendrite."):
        tools.get_project()


def test_reading_is_not_an_edit(drawn):
    undo.mark()
    project.save_project()
    assert not project.is_dirty
    before = undo.undo_names()
    for fn in (tools.get_project, tools.list_items, tools.list_nets, lambda: tools.wire_list(),
               lambda: tools.harness_segments("Body"), lambda: tools.run_drc(),
               lambda: drawn["win"].ai_show(["X5"])):
        fn()
    undo.mark()
    assert undo.undo_names() == before, "no undo step"
    assert not project.is_dirty, "and no '— Edited' in the title (the history's own writes do not count)"
    assert tools.get_project()["unsaved_changes"] is False


# ── show ────────────────────────────────────────────────────────────────────

def test_show_selects_and_zooms(drawn):
    lib = drawn
    win = lib["win"]
    other = project.create_sheet("Other", "logical", "A3", 420, 297)
    win._open_sheet(other)
    wire_id = tools.wire_list("Body")["wires"][0]["wire_id"]
    undo.mark()
    before = undo.undo_names()
    out = win.ai_show(["X5", wire_id, "nope"])
    assert win._current_sheet_id == lib["sheet"], "switched to the sheet they are drawn on"
    assert out["sheet"] == "S" and out["shown"] == ["X5", wire_id] and out["not_found"] == ["nope"]
    selected = {getattr(i, "placement_data", None) and i.placement_data.designation
                for i in win._scene.selectedItems()}
    assert "X5" in selected and len(win._scene.selectedItems()) == 2
    assert undo.undo_names() == before, "selecting is not an edit"

    net = tools.get_item("X5")["pins"][0]["net"]
    assert win.ai_show([f"Net {net}"])["shown"] == [f"Net {net}"]
    with pytest.raises(ToolRefusal, match="Nothing to show: nope"):
        win.ai_show(["nope"])


def test_show_on_the_harness_sheet_or_a_named_sheet(drawn):
    # Hand test S1 (§151): "show X5 on its harness sheet" — the connector's node there, the wire's
    # connectors (it has no segments yet); without a sheet the sheet the user is on, if it is drawn there.
    from app.database import harness_queries as hq
    lib = drawn
    win = lib["win"]
    x5 = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X5'")["id"]
    x6 = db.fetchone("SELECT id FROM component_instances WHERE designation = 'X6'")["id"]
    hs = project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"])
    hq.add_connector_node(hs, x5, 50, 100)
    hq.add_connector_node(hs, x6, 250, 100)
    wire_id = tools.wire_list("Body")["wires"][0]["wire_id"]

    out = win.ai_show(["X5"], "harness")
    assert win._current_sheet_id == hs and win._harness_editor is not None
    assert out["sheet"] == "Body Harness" and out["shown"] == ["X5"] and out["also_on"] == {"X5": ["S"]}
    node = win._harness_editor.node_for_instance(x5)
    assert node is not None and node.isSelected()

    # on the harness sheet already: show stays there
    assert win.ai_show([wire_id])["sheet"] == "Body Harness"
    assert win._harness_editor.node_for_instance(x6).isSelected(), "an unrouted wire: its connectors"

    # a sheet by name
    assert win.ai_show(["X5"], "S")["sheet"] == "S" and win._harness_editor is None
    with pytest.raises(ToolRefusal, match='No sheet "Nope"'):
        win.ai_show(["X5"], "Nope")
    with pytest.raises(ToolRefusal, match="they are in no harness"):
        win.ai_show(["A1"], "harness")


def test_open_project_in_new_window(drawn, tmp_path):
    from unittest.mock import patch

    from PySide6.QtCore import QProcess
    from PySide6.QtWidgets import QMessageBox

    import app.main as main_mod
    win = drawn["win"]
    other = tmp_path / "other.dhelms"
    other.write_bytes(b"")
    calls = []
    with patch.object(QProcess, "startDetached", lambda prog, args: calls.append((prog, args)) or (True, 1)):
        assert win.open_in_new_window(other)
    (prog, args), = calls
    assert prog == sys.executable and args[0].endswith("app/main.py") and args[1:] == ["--new-window", str(other)]
    assert "in a new window" in win.statusBar().currentMessage()
    assert project.is_open and project.name == "Parts", "this window keeps its project"
    with patch.object(QMessageBox, "information") as told:
        assert not win.open_in_new_window(project.path)
    assert "open in this window already" in told.call_args[0][2]
    assert main_mod.project_from_args(["app/main.py", "--new-window", "/a/b.dhelms"]) == (Path("/a/b.dhelms"), True)
    assert main_mod.project_from_args(["app/main.py"]) == (None, False)
    act = next(a for m in win.menuBar().actions() if m.text() == "&File" for a in m.menu().actions()
               if a.text().startswith("Open Project in New"))
    assert act.shortcut().toString() in ("Ctrl+Shift+O", "Meta+Shift+O")


def test_show_waits_while_the_user_is_busy(drawn):
    win = drawn["win"]
    win._scene._move_session = object()                # a drag in progress
    with pytest.raises(ToolRefusal, match="busy on the canvas"):
        win.ai_show(["X5"])
    win._scene._move_session = None
    assert win.ai_show(["X5"])["shown"] == ["X5"]


def test_lead_fitting_is_seen_by_the_ai(lib):
    a2 = _place(lib, lib["dev"], "A2", 60, 80, section=lib["sec"])
    _place(lib, lib["fit"], "X70", 220, 60, harness=lib["har"])
    _drop_end(lib, _leads(lib, a2)[0], _pin(lib, "X70", "1"))
    item = tools.get_item("A2")
    assert item["device_assembly"].startswith("connectors fitted on the sheet")
    assert ("A2-X70", "fitted") in {(p["designation"], p["role"]) for p in item["parts"]}


# ── The server ──────────────────────────────────────────────────────────────

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _run(coro_fn) -> dict:
    """Run an async client on a thread while the Qt event loop serves the GUI-thread calls."""
    out: dict = {}

    def target():
        try:
            out["result"] = asyncio.run(coro_fn())
        except Exception as exc:                          # noqa: BLE001
            out["error"] = exc
    t = threading.Thread(target=target)
    t.start()
    deadline = time.time() + 30
    while t.is_alive() and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.005)
    t.join(1)
    if "error" in out:
        raise out["error"]
    return out["result"]


def test_the_server_needs_the_key_and_no_origin(drawn):
    import httpx2
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    win = drawn["win"]
    s = app_settings("AIAccess")
    s.setValue("port", _free_port())
    s.setValue("enabled", True)
    s.remove("key")
    s.sync()
    win.start_ai_access()
    srv = win._ai_server
    try:
        assert srv.running and win._status_ai.text() == "AI access on"
        assert len(srv.key) > 30 and srv.key in srv.claude_command() and srv.url in srv.claude_command()
        assert srv.claude_command().startswith("claude mcp add --transport http --scope user dendrite ")

        async def session():
            async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {srv.key}"}, timeout=20) as hc:
                async with streamable_http_client(srv.url, http_client=hc) as st:
                    async with ClientSession(st[0], st[1]) as sess:
                        await sess.initialize()
                        names = [t.name for t in (await sess.list_tools()).tools]
                        ok = await sess.call_tool("get_item", {"designation": "X5"})
                        bad = await sess.call_tool("get_item", {"designation": "ZZ9"})
                        shown = await sess.call_tool("show", {"names": ["X6"]})
                        return names, ok, bad, shown
        names, ok, bad, shown = _run(session)
        assert set(names) == {"get_project", "get_view", "list_items", "get_item", "list_nets", "get_net",
                              "wire_list", "harness_segments", "bom", "manufacturing", "run_drc",
                              "search_library", "get_component", "show", "edit", "step_views", "get_symbol",
                              "get_sheet_image"}
        assert not ok.is_error and '"designation": "X5"' in ok.content[0].text
        assert bad.is_error and 'No item "ZZ9"' in bad.content[0].text
        assert not shown.is_error and "X6" in {i.placement_data.designation for i in win._scene.selectedItems()
                                              if hasattr(i, "placement_data")}
        assert srv.log[0].tool == "show" and srv.log[1].error.startswith('No item "ZZ9"')
        assert win._status_ai.text() == "Claude Code connected"

        async def raw():
            ping = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
            accept = {"Accept": "application/json, text/event-stream"}
            async with httpx2.AsyncClient(timeout=10) as hc:
                no_key = await hc.post(srv.url, json=ping, headers=accept)
                wrong = await hc.post(srv.url, json=ping, headers=accept | {"Authorization": "Bearer nope"})
                web = await hc.post(srv.url, json=ping, headers=accept | {
                    "Authorization": f"Bearer {srv.key}", "Origin": "https://example.com"})
                local_web = await hc.post(srv.url, json=ping, headers=accept | {
                    "Authorization": f"Bearer {srv.key}", "Origin": "http://localhost:3000"})
                return no_key.status_code, wrong.status_code, web.status_code, local_web.status_code
        assert _run(raw) == (401, 401, 403, 403)
    finally:
        srv.stop()
    assert not srv.running and not win._status_ai.isVisible()


def test_switched_off_and_a_taken_port(drawn):
    win = drawn["win"]
    s = app_settings("AIAccess")
    s.setValue("enabled", False)
    s.sync()
    win.start_ai_access()
    assert not win._ai_server.running
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        s.setValue("port", taken.getsockname()[1])
        s.setValue("enabled", True)
        s.sync()
        win._ai_server.start()
        assert not win._ai_server.running and "in use" in win._ai_server.error
        assert win._status_ai.text() == "AI access: off"
    s.setValue("enabled", False)
    s.sync()


def test_the_connect_window(drawn):
    from app.windows.dialogs.ai_access_dialog import AiAccessDialog
    win = drawn["win"]
    s = app_settings("AIAccess")
    s.setValue("port", _free_port())
    s.setValue("enabled", False)
    s.sync()
    srv = win._ai_access()
    dlg = AiAccessDialog(srv)
    assert srv.key in dlg._command.toPlainText() and not dlg._enabled.isChecked()
    dlg._enabled.setChecked(True)
    try:
        assert srv.running and dlg._state.text().startswith("On — Claude Code connects to http://127.0.0.1:")
        old = srv.key
        srv.new_key()
        assert srv.key != old and srv.running and srv.key in dlg._command.toPlainText()
    finally:
        dlg._enabled.setChecked(False)
        dlg.close()
    assert not srv.running and app_settings("AIAccess").value("enabled") in (False, "false")
    assert db.is_open
