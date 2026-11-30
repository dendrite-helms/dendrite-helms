# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The MCP server inside Dendrite (Phase 10a, §149): Claude Code connects to
http://127.0.0.1:<port>/mcp and calls the read tools and `show`.

- Built on the official `mcp` package (pinned in requirements.txt), Streamable
  HTTP, stateless, JSON answers. uvicorn serves it on its own thread; every
  tool call is handed to the Qt GUI thread (gui_call) and waited for.
- Only this computer: it listens on 127.0.0.1. Every request needs the key
  ("Authorization: Bearer <key>"), which Dendrite makes up once and keeps in
  its preferences (not in the project); a request with an Origin header
  (from a web page) is refused.
- On by default; Tools → Connect Claude Code… shows the one-time
  `claude mcp add` command, the Off switch and the recent requests.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import secrets
import socket
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal

from app.ai_access import tools
from app.ai_access.gui_call import GuiCaller

if TYPE_CHECKING:     # what step_views answers with (§163); imported with the server, not at start
    from mcp.server.mcpserver.utilities.types import Image
from app.utils.settings import app_settings

DEFAULT_PORT = 47321
SERVER_NAME = "dendrite"            # the name Claude Code lists the server under
CALL_TIMEOUT_S = 60.0
CONNECTED_FOR_S = 600               # "Claude Code connected" this long after its last request
LOG_LENGTH = 50

INSTRUCTIONS = """\
Dendrite HELMS is a wire harness design program. These tools read the project that is open in the \
Dendrite window right now — including edits the user has not saved — and point at things on its canvas. \
The tool edit changes it: one change set, all or nothing, one undo step the user reviews \
in Dendrite's Claude Code Changes panel. It never saves — the user saves.

Words, as the user sees them: an *item* is one designated thing in the project (X1, A2, K3); its drawings \
on sheets are its *instances*; *components* are the library entries items are made from. Logical sheets \
hold the electrical connections (the source of truth); each harness has one harness sheet with its \
segments and lengths. A *net* is one name on any sheet. Wire IDs (W001…) are unique per harness. \
A pin is written "X1:2" (item X1, pin 2).

Start with get_project. Use show to point the user at items, wires or nets on the canvas. When edit refuses \
a change because it would join nets or move wires along, ask the user before sending it again with \
join: true / confirm: true."""


@dataclass
class Request:
    when: float
    tool: str
    detail: str
    error: str = ""

    def text(self) -> str:
        stamp = time.strftime("%H:%M", time.localtime(self.when))
        what = f"{self.tool} — {self.detail}" if self.detail else self.tool
        return f"{stamp}  {what}" + (f"  (refused: {self.error})" if self.error else "")


def _settings():
    return app_settings("AIAccess")


def _bool(value, default: bool) -> bool:
    if value is None:
        return default
    return str(value).lower() in ("1", "true", "yes")


class AiAccessServer(QObject):
    """Dendrite's MCP server: settings, the key, start / stop, the recent requests."""

    changed = Signal()                       # running / stopped / error / a request seen

    def __init__(self, window) -> None:
        super().__init__()
        self._window = window
        self._gui = GuiCaller()
        self.log: deque[Request] = deque(maxlen=LOG_LENGTH)
        self.error = ""
        self.last_request = 0.0
        self._uvicorn = None
        self._thread: threading.Thread | None = None

    # ── Settings ────────────────────────────────────────────────────────────

    @property
    def enabled(self) -> bool:
        return _bool(_settings().value("enabled"), True)

    @property
    def port(self) -> int:
        try:
            return int(str(_settings().value("port", DEFAULT_PORT)))
        except (TypeError, ValueError):
            return DEFAULT_PORT

    @property
    def key(self) -> str:
        s = _settings()
        key = str(s.value("key", "") or "")
        if not key:
            key = secrets.token_urlsafe(32)
            s.setValue("key", key)
            s.sync()
        return key

    @property
    def write_enabled(self) -> bool:
        """Phase 10b (§152): Claude Code may change the project (on by default; reviewed, one undo step)."""
        return _bool(_settings().value("write_enabled"), True)

    def set_write_enabled(self, on: bool) -> None:
        s = _settings()
        s.setValue("write_enabled", on)
        s.sync()
        self.changed.emit()

    @property
    def library_add_enabled(self) -> bool:
        """Phase 10d (§155): Claude Code may add new components to the library (on by default)."""
        return _bool(_settings().value("library_add_enabled"), True)

    @property
    def library_change_enabled(self) -> bool:
        """…and change (or delete) components that are already there (off by default; needs adding on)."""
        return self.library_add_enabled and _bool(_settings().value("library_change_enabled"), False)

    def set_library(self, add: bool | None = None, change: bool | None = None) -> None:
        s = _settings()
        if add is not None:
            s.setValue("library_add_enabled", add)
        if change is not None:
            s.setValue("library_change_enabled", change)
        s.sync()
        self.changed.emit()

    def new_key(self) -> None:
        """A new key: the old `claude mcp add` command stops working."""
        s = _settings()
        s.setValue("key", secrets.token_urlsafe(32))
        s.sync()
        if self.running:
            self.stop()
            self.start()

    def set_enabled(self, on: bool) -> None:
        s = _settings()
        s.setValue("enabled", on)
        s.sync()
        if on:
            self.start()
        else:
            self.stop()

    def set_port(self, port: int) -> None:
        s = _settings()
        s.setValue("port", int(port))
        s.sync()
        if self.running:
            self.stop()
            self.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/mcp"

    def claude_command(self) -> str:
        """The one-time setup: pasted into a terminal, Claude Code knows Dendrite from then on."""
        return (f"claude mcp add --transport http --scope user {SERVER_NAME} {self.url} "
                f'--header "Authorization: Bearer {self.key}"')

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def connected(self) -> bool:
        return self.running and self.last_request > 0 and time.time() - self.last_request < CONNECTED_FOR_S

    # ── Start / stop ────────────────────────────────────────────────────────

    def start_if_enabled(self) -> None:
        if self.enabled:
            self.start()

    def start(self) -> bool:
        if self.running:
            return True
        import uvicorn
        self.error = ""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", self.port))
        except OSError:
            sock.close()
            self.error = f"port {self.port} is in use by another program"
            self.changed.emit()
            return False
        for name in ("mcp", "uvicorn", "uvicorn.error", "uvicorn.access", "httpx2"):
            logging.getLogger(name).setLevel(logging.WARNING)
        config = uvicorn.Config(self.asgi_app(), log_level="warning", log_config=None, lifespan="on",
                                access_log=False)
        server = uvicorn.Server(config)
        self._uvicorn = server
        self._thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]},
                                        name="dendrite-mcp", daemon=True)
        self._thread.start()
        deadline = time.time() + 5
        while not server.started and self._thread.is_alive() and time.time() < deadline:
            time.sleep(0.01)
        if not server.started:
            self.error = "the server did not start"
            self.stop()
        self.changed.emit()
        return server.started

    def stop(self) -> None:
        if self._uvicorn is not None:
            self._uvicorn.should_exit = True
        if self._thread is not None:
            self._thread.join(5)
        self._uvicorn = None
        self._thread = None
        self.changed.emit()

    # ── The ASGI app: the key, then the MCP server ──────────────────────────

    def asgi_app(self):
        from mcp.server.transport_security import TransportSecuritySettings
        mcp_app = self.mcp_server().streamable_http_app(
            json_response=True, stateless_http=True,
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=["127.0.0.1:*", "localhost:*"],
                allowed_origins=[]))           # any Origin header (a web page) is refused
        expected = f"Bearer {self.key}".encode()

        async def guarded(scope, receive, send):
            if scope["type"] == "http":
                headers = dict(scope.get("headers") or [])
                given = headers.get(b"authorization", b"")
                if not hmac.compare_digest(given, expected):
                    await send({"type": "http.response.start", "status": 401,
                                "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                            (b"www-authenticate", b"Bearer")]})
                    await send({"type": "http.response.body",
                                "body": b"Dendrite: wrong or missing key (Tools > Connect Claude Code...)."})
                    return
            await mcp_app(scope, receive, send)
        return guarded

    async def _call(self, tool: str, detail: str, fn: Callable[[], Any]) -> Any:
        """Run fn on the GUI thread, log the request; a refusal goes back to the AI as the tool's error."""
        from mcp.server.mcpserver.exceptions import ToolError

        def on_gui():
            req = Request(time.time(), tool, detail)
            self.log.appendleft(req)
            self.last_request = req.when
            try:
                return fn()
            except tools.ToolRefusal as exc:
                req.error = str(exc)
                raise
            finally:
                self.changed.emit()
        try:
            return await asyncio.wait_for(asyncio.wrap_future(self._gui.submit(on_gui)), CALL_TIMEOUT_S)
        except tools.ToolRefusal as exc:
            raise ToolError(str(exc)) from None
        except TimeoutError:
            raise ToolError("Dendrite did not answer in time (a dialog may be open there).") from None
        except Exception as exc:              # a fault in Dendrite: say what, the session goes on
            logging.getLogger(__name__).exception("AI tool %s failed", tool)
            raise ToolError(f"Dendrite could not answer: {type(exc).__name__}: {exc}") from None

    def mcp_server(self):
        from mcp.server import MCPServer
        from mcp.server.mcpserver.utilities.types import Image as _Image
        globals()["Image"] = _Image          # step_views' answer type, resolved when the tools are registered

        from app.database import operations as ops
        from app.windows import ai_drawing as drawing
        from mcp.types import ToolAnnotations

        def _with_layout(answer: dict, pins: bool = False) -> dict:
            """Where the items are drawn on logical sheets (§169): box, zones, and with pins the pins."""
            from app.database.connection import db as _db
            from app.windows import ai_layout
            rows: list = answer["items"] if "items" in answer else [answer]
            names = [r.get("designation") for r in rows if r.get("designation")]
            if not names:
                return answer
            ids = {r["designation"]: r["id"] for r in _db.fetchall(
                f"SELECT id, designation FROM component_instances WHERE designation IN ({','.join('?' * len(names))})",
                tuple(names))}
            found = ai_layout.layout_of(win, set(ids.values()))
            for r in rows:
                per_sheet = found.get(ids.get(r.get("designation"), -1))
                if per_sheet:
                    r["layout"] = {name: (row if pins else {k: v for k, v in row.items() if k != "pins"})
                                   for name, row in per_sheet.items()}
            return answer
        srv = MCPServer(SERVER_NAME, title="Dendrite HELMS", instructions=INSTRUCTIONS, version="10a",
                        log_level="WARNING")
        read = ToolAnnotations(read_only_hint=True, open_world_hint=False)
        call, win = self._call, self._window

        @srv.tool(annotations=read)
        async def get_project() -> dict[str, Any]:
            """The open project: name, file, unsaved changes, sheets (logical and harness, with numbers,
            and the user's markups on them — texts as notes, shapes by colour; they are the user's remarks,
            not part of the design), harnesses with their harness sheets, vehicle sections, and counts. Start here."""
            return await call("get_project", "", tools.get_project)

        @srv.tool(annotations=read)
        async def get_view() -> dict[str, Any]:
            """What the user is looking at: the active sheet, the sheets open in tabs, and what is selected
            (items by designation, wires by wire ID). Use it for "what is this?"."""
            return await call("get_view", "", lambda: tools.get_view(win))

        @srv.tool(annotations=read)
        async def list_items(type: str = "", harness: str = "", text: str = "", offset: int = 0,
                             limit: int = tools.PAGE) -> dict[str, Any]:
            """Items with their component, type, harness, vehicle section, the device they are part of,
            and the sheets they are drawn on. Filters: type (device, connector, splice, busbar,
            cable assembly, device assembly …), harness name, text in the designation or component name.
            Paged: offset / limit, next_offset while there is more."""
            detail = ", ".join(f"{k} {v}" for k, v in (("type", type), ("harness", harness), ("text", text)) if v)
            return await call("list_items", detail,
                              lambda: _with_layout(tools.list_items(type, harness, text, offset, limit)))

        @srv.tool(annotations=read)
        async def get_item(designation: str) -> dict[str, Any]:
            """One item in full, by designation (X1, A2-X3): component and part numbers, harness, section,
            every pin with its net and wires, where it is drawn, its parts (built-in and fitted
            connectors, cables), the device assembly it is, and what it is mated with. "layout": per logical
            sheet its drawn box [x, y, width, height] in sheet mm (y down), its frame zones ("B7–E8") and
            where each pin is drawn."""
            return await call("get_item", designation, lambda: _with_layout(tools.get_item(designation), pins=True))

        @srv.tool(annotations=read)
        async def get_sheet_image(sheet: str, zones: str = "", items: list[str] | None = None,
                                  width_px: int = 1600) -> list[Image | dict]:
            """A logical sheet drawn as a picture, as it prints — to check a layout. zones: only those
            ("C4", "B5-D8"); items: only the area around these items. The text says which area of the sheet
            (mm) the picture covers and how many mm a pixel is; get_item gives exact positions."""
            from mcp.server.mcpserver.utilities.types import Image as _Img

            def picture():
                from app.windows import ai_drawing, ai_layout
                tools.require_project()
                try:
                    png, text = ai_layout.sheet_picture(win, sheet, zones, items, width_px)
                except ai_drawing.OperationRefused as exc:
                    raise tools.ToolRefusal(str(exc)) from None
                return [text, _Img(data=png, format="png")]
            detail = sheet + (f" {zones}" if zones else "") + (f" around {', '.join(items)}" if items else "")
            return await call("get_sheet_image", detail, picture)

        @srv.tool(annotations=read)
        async def list_nets(text: str = "", offset: int = 0, limit: int = tools.PAGE) -> dict[str, Any]:
            """Nets by name (text filters), with their sheets and how many pins and wires they have. Paged."""
            return await call("list_nets", text, lambda: tools.list_nets(text, offset, limit))

        @srv.tool(annotations=read)
        async def get_net(name: str) -> dict[str, Any]:
            """One net: the sheets it is on, every pin on it ("X1:2") and its wire IDs."""
            return await call("get_net", name, lambda: tools.get_net(name))

        @srv.tool(annotations=read)
        async def wire_list(harness: str = "", offset: int = 0, limit: int = tools.PAGE) -> dict[str, Any]:
            """The Wire List as in the Project Navigator: wire ID, net, harness, both ends, wire type, mm²,
            colour, length (and where it comes from), current and capacity. One harness or all. Paged."""
            return await call("wire_list", harness, lambda: tools.wire_list(harness, offset, limit))

        @srv.tool(annotations=read)
        async def harness_segments(harness: str) -> dict[str, Any]:
            """A harness's segments as drawn on its harness sheet: ends, typed length ("not typed" if none)
            and the wires routed through each; and its accessories (tape, sleeves, ID tags …)."""
            return await call("harness_segments", harness, lambda: tools.harness_segments(harness))

        @srv.tool(annotations=read)
        async def bom(kind: str = "harness", name: str = "") -> dict[str, Any]:
            """A bill of materials as in the Project Navigator. kind: "harness" (name = the harness),
            "section" (name = the vehicle section), "infrastructure" (busbars, devices, device assemblies) or
            "test material" (test contacts in no harness)."""
            return await call("bom", f"{kind} {name}".strip(), lambda: tools.bom(kind, name))

        @srv.tool(annotations=read)
        async def manufacturing(harness: str, sheet: str = "pin_table", offset: int = 0,
                                limit: int = tools.PAGE) -> dict[str, Any]:
            """One sheet of a harness's Manufacturing workbook: "pin_table" (every cavity: wire, net, mm²,
            colour, terminal, seal, far end), "connections", "unconnected_pins", "unassigned" (what is still
            to decide) or "design_rules". Paged."""
            return await call("manufacturing", f"{harness} {sheet}",
                              lambda: tools.manufacturing(harness, sheet, offset, limit))

        @srv.tool(annotations=read)
        async def run_drc(sheet: str = "") -> dict[str, Any]:
            """The design rule check of one sheet (name or number), or of every sheet: errors and warnings
            with their rule and message."""
            return await call("run_drc", sheet or "all sheets", lambda: tools.run_drc(sheet))

        @srv.tool(annotations=read)
        async def search_library(text: str = "", type: str = "", offset: int = 0,
                                 limit: int = tools.PAGE) -> dict[str, Any]:
            """Library components by text (name, part number, manufacturer, description) and type
            (connector, terminal, wire, cable, device, device assembly, splice, busbar, accessory …). Paged."""
            return await call("search_library", " ".join(v for v in (type, text) if v),
                              lambda: tools.search_library(text, type, offset, limit))

        @srv.tool(annotations=read)
        async def get_component(name: str) -> dict[str, Any]:
            """One library component by name or part number: pins (gender, type, terminal group), Mates with
            list, terminal groups (terminals by mm², seals, cavity plug), a device's built-in connectors and
            cables, a device assembly's fitted connectors."""
            return await call("get_component", name, lambda: tools.get_component(name))

        @srv.tool(annotations=read)
        async def get_symbol(name: str = "") -> list[Image | dict]:
            """A drawn symbol of the library (for devices: relays, fuses, pumps …): its shapes, pins and connector
            spots, and a picture of it — look at it after create_symbol / set_symbol. Without a name: the list of
            symbols with their pins and the parts using them."""
            return await call("get_symbol", name, lambda: tools.get_symbol(name))

        @srv.tool(annotations=read)
        async def step_views(step_file: str) -> list[Image | dict]:
            """A manufacturer's STEP model drawn flat from six directions: six pictures numbered 1 … 6, to name in
            the edit operation import_views (top, pin side … — turned and mirrored as needed). step_file: the
            .stp / .step file's full path. Drawing takes a few seconds; the same file is drawn once."""
            from app.cad import step_run
            try:
                result = await asyncio.to_thread(step_run.run, step_file)
            except step_run.StepRunError as exc:
                from mcp.server.mcpserver.exceptions import ToolError
                raise ToolError(str(exc)) from None
            return await call("step_views", step_file, lambda: tools.step_view_pictures(result))

        @srv.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False, idempotent_hint=True))
        async def show(names: list[str], sheet: str = "") -> dict[str, Any]:
            """Point the user at things on the canvas: item designations ("X16"), wire IDs ("W012") or nets
            ("Net CAN_H"). Dendrite switches to a sheet they are drawn on, selects them and zooms to them.
            sheet: a sheet's name or number, or "harness" for their harness sheet (connectors as nodes,
            wires as the segments they run through). Without it: the sheet the user is on if they are drawn
            there, else their logical sheet. The answer names the other sheets they are on. Refused while
            the user is busy on the canvas. Selecting is not an edit."""
            detail = ", ".join(names) + (f" on {sheet}" if sheet else "")
            return await call("show", detail, lambda: win.ai_show(names, sheet))

        edit_doc = (
            "Change the open project: one change set, applied in order, all or nothing — a refused change "
            "takes back the ones before it, and the answer says which and why. The user sees it in Dendrite "
            "and can undo it as one step; the answer has the rule check's new findings. Never saves.\n\n"
            "title: a few words for the user (\"Use 0.75 mm² for the pump supply\"). changes: a list of "
            "objects {\"op\": <operation>, <parameters>} — ? marks a parameter that can be left out:\n"
            + "\n".join(f"- {ops.signature(n)} — {ops.summary(n)}" for n in ops.OPERATIONS)
            + "\n" + "\n".join(f"- {drawing.signature(n)} — {drawing.summary(n)}"
                                for n in drawing.WINDOW_OPERATIONS)
            + "\n\nItems by designation, wires by wire ID (\"Body/W012\" when two harnesses use it), nets, "
            "harnesses, vehicle sections and library components by name. set_wire: wire_type a library wire "
            "or \"none\"; harness a name, \"automatic\" or \"none\"; new_wire_id \"\" for the automatic one; "
            "terminals {\"X1:2\": \"<terminal>\" | \"automatic\"}. Lengths in mm. Pins are item:pin (\"X80:1\"). "
            "place_item: give near = the items it will be wired to, so it lands beside them; the designation is "
            "the next free one unless given. To wire it in the same change set, refer to it as $n — n is the "
            "place_item's position in changes (1 = first): \"$1:2\" is pin 2 of the item change 1 placed. connect routes the "
            "wire itself and is refused when there is no clean path (move something, or connect across sheets). "
            "Not possible here: drawing on harness sheets (but place_wiring_table puts a connector's or splice's "
            "wiring table on its harness sheet, beside it unless x_mm / y_mm give its top left), deleting a sheet with anything on it (delete_sheet "
            "takes only empty ones), saving. After drawing a sheet, renumber_wires gives its wires IDs in a row, and "
            "label_wires puts a label (net, wire ID and type) on each wire that has none, on a free spot (clear of "
            "names and other labels), and lines up the labels of wires running side by side in a column; relabel: true "
            "moves the labels already there by the same rule. move_label puts one at a spot along its own wire, "
            "align_labels lines up chosen ones, delete_labels removes the ones on no wire (\"?\") or on wires / nets "
            "named; delete_wire takes the labels that sat only on that wire with it. A splice is wired as "
            "\"S1\": each wire gets a port of its own.\n\n"
            "Rearranging (§169) — never delete and redraw items or wires to tidy a sheet: move_items moves "
            "items (with their parts and mated partners) to {\"zone\": \"B7\"}, {\"columns\": [1, 4], \"rows\"?: "
            "[\"A\", \"D\"]} (the least shift that brings them inside), {\"right_of\": \"A2\", \"gap_mm\"?, "
            "\"align\"?} (left_of / above / below), {\"x_mm\", \"y_mm\"} (their top left) or {\"dx_mm\", \"dy_mm\"}; "
            "refused when the place overlaps something (named). The wires that stretch are routed again, "
            "keeping their IDs, nets and properties; reroute_wires does it for a sheet, wires or items' wires — "
            "a wire with no clean path is left as it was and named. Frame zones: columns 1… left to right, rows "
            "A… top to bottom (no I, O). get_item's layout and get_sheet_image show where things are; look before "
            "and after. place_item takes the same to; leave_out lists built-in connectors not to draw (\"C2\") — "
            "still the device's parts; remove_from_sheet takes a drawing off a sheet (the item stays), "
            "place_again draws it again. mate_items snaps a connector onto its counterpart as a drag does "
            "(the library's Mates with list must list them); unmate_items pulls it off.\n\n"
            "Test contacts (§169: test pins, Fastons, clips, banana jacks — a library type \"test contact\", one "
            "contact, no length): place_item with count places a set TC1 with contacts TC1.1 … (older projects: TP1) each drawn on its "
            "own; put_contact puts one's tip on any connector pin (\"A2-C1:7\") or device pin (\"R2:1\", §176), "
            "nothing checked; its wire is then on that pin's net. A device pin holds wires or a test contact, never "
            "both: on a device pin with wires, the contact is inserted — those wires move onto the contact's wire "
            "end (same IDs, nets, types) and are routed again; a new wire to such a pin is refused (draw it to the "
            "contact). Turning: place_item, place_again and move_items take rotate (0/90/180/270, clockwise from the "
            "library's drawing) and mirror; move_items with only rotate / mirror turns items where they are; a "
            "built-in connector turns with its device. assign_items with harness \"none\" takes items out of their "
            "harness. A test contact is a special kind of connector (§176): set_item gives it a pin (a terminal "
            "from the library, by name or part number; \"\" = none) and show_pin writes that pin's part number "
            "under it (off by default); get_item shows sits_on, pin and pin_shown. A set in a harness is in that harness's BOM; else it is test material "
            "(bom kind \"test material\").\n\n"
            "The library (from a datasheet you read: a PDF, an image, a web page): create_component, then "
            "create_terminal_group / add_mate as the datasheet gives them. Never invent a value or a part "
            "number: leave it out and list it in not_given (\"terminal group\", \"colour\") — it is shown "
            "to the user. Put the datasheet's file path or web address in datasheet. Names: a connector, "
            "terminal or wire by its manufacturer part number (\"DT04-6P\"), a device by its function "
            "(\"ECU-GENERIC\"). internal_part_number only when the user gives one. A component that exists "
            "is changed with set_component / set_pins, not created again. Adding and changing existing "
            "components are switched on or off separately in Dendrite; a refusal says which.\n\n"
            "Values (§175, devices only): a device component's attributes value (\"2.2 kΩ\", \"2N3904\", "
            "\"10 A\") and rating (\"1/4 W\"), kept as typed; set_item gives one item its own value / rating "
            "(\"\" = the component's again) and show_value false hides it on the sheet. The value is drawn "
            "under the designation (a drawn symbol's {VALUE} field puts it elsewhere; {RATING} only where a "
            "symbol has it) and is a BOM column: different values are different lines. Fill values of existing "
            "parts only when the user asks.\n\n"
            "Views (§163): call the step_views tool with the part's STEP file first, look at the six pictures, "
            "then import_views with the ones the part needs — a connector its top and pin side, a device its top. "
            "A part with the same housing takes copy_views. A device's built-in connectors and attached cables: "
            "set_device_parts, after its pins exist (set_pins) and its connectors and cable types are in the "
            "library. Views for a part that has none count as adding; replacing views as changing.\n\n"
            "Drawn symbols (§163, devices only): get_symbol lists them — use one that fits (a starter set has "
            "relays, fuse, diode, switches, lamp, motor, ground, battery) before drawing a new one. create_symbol: "
            "mm, x right, y down; shapes {t: line, p: [x1,y1,x2,y2]} | {t: polyline, p: [x,y,…], closed?} | "
            "{t: rect, p: [x,y,w,h]} | {t: circle, p: [cx,cy,r]} | {t: arc, p: [cx,cy,r,a0,a1]} (degrees "
            "clockwise from +x) | {t: text, p: [x,y], s, h?, a?: left|center|right}; optional w (line width), "
            "fill: body|solid on closed shapes, c: \"#RRGGBB\". One text must hold {DESIGNATION}. pins {name, x, "
            "y, dir: up|down|left|right (the way the wire leaves), show?} — put them at the ends of their lines, "
            "on a 5 mm (or 2.5 mm) grid, named as the part's pins (30, 85, 86, 87 …). connector_spots {slot, x, "
            "y, facing} for a device's built-in connectors. Then look at it with get_symbol and use_symbol(device, "
            "symbol, pin_map?) — every pin and built-in connector of the device needs its place.")

        @srv.tool(description=edit_doc, annotations=ToolAnnotations(
            read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False))
        async def edit(title: str, changes: list[dict[str, Any]]) -> dict[str, Any]:
            def run():
                if not self.write_enabled:
                    raise tools.ToolRefusal("Changing the project is switched off in Dendrite "
                                            "(Tools → Connect Claude Code…).")
                return win.ai_edit(title, changes, library_add=self.library_add_enabled,
                                   library_change=self.library_change_enabled)
            ops_named = ", ".join(str(c.get("op", "?")) for c in changes if isinstance(c, dict))
            return await call("edit", f"{title} ({ops_named})", run)

        return srv
