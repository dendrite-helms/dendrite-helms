# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the starter set of drawn symbols (Phase 11e part 2, design
log §163 point 10): common automotive parts in IEC 60617 style with DIN
72552 terminal numbers. Ordinary library symbols — copied and changed like
any other. Pins lie on a 5 mm grid (2.5 mm where a part is small), so the
symbols scale in steps on the sheets' wire grid.

STARTER_SYMBOLS: [(name, description, data)]
"""

from __future__ import annotations

from app.models import symbol as sm


def _l(x1: float, y1: float, x2: float, y2: float, w: float | None = None) -> dict:
    return {"t": "line", "p": [x1, y1, x2, y2], **({"w": w} if w else {})}


def _r(x: float, y: float, w: float, h: float, fill: str = "body") -> dict:
    return {"t": "rect", "p": [x, y, w, h], **({"fill": fill} if fill else {})}


def _c(cx: float, cy: float, r: float, fill: str = "body") -> dict:
    return {"t": "circle", "p": [cx, cy, r], **({"fill": fill} if fill else {})}


def _poly(points: list[float], closed: bool = False, fill: str = "") -> dict:
    return {"t": "polyline", "p": points, **({"closed": True} if closed else {}), **({"fill": fill} if fill else {})}


def _t(x: float, y: float, text: str, h: float = 2.5, a: str = "left") -> dict:
    return {"t": "text", "p": [x, y], "s": text, "h": h, "a": a}


def _p(name: str, x: float, y: float, direction: str, show: bool = True) -> dict:
    return {"name": name, "x": x, "y": y, "dir": direction, "show": show}


def _sym(shapes: list[dict], pins: list[dict]) -> dict:
    return sm.clean({"shapes": shapes, "pins": pins, "spots": []})


def _coil(x: float = 0.0) -> list[dict]:
    """A relay / solenoid coil between (x + 5, 0) and (x + 5, 20)."""
    return [_l(x + 5, 0, x + 5, 7.5), _r(x, 7.5, 10, 5), _l(x + 2.5, 12.5, x + 7.5, 7.5), _l(x + 5, 12.5, x + 5, 20)]


_LINK = [_l(10.8, 10, 12.3, 10, 0.18), _l(13.3, 10, 14.8, 10, 0.18), _l(15.8, 10, 17.3, 10, 0.18)]

RELAY_4 = _sym(
    _coil() + _LINK + [
        _l(20, 0, 20, 7.5), _l(20, 20, 20, 12.5), _l(20, 12.5, 17.2, 7.0),
        _t(-1.5, 10, "{DESIGNATION}", 2.5, "right")],
    [_p("86", 5, 0, "up"), _p("85", 5, 20, "down"), _p("87", 20, 0, "up"), _p("30", 20, 20, "down")])

RELAY_5 = _sym(
    _coil() + _LINK + [
        _l(15, 0, 15, 7.5), _l(25, 0, 25, 7.5), _l(20, 20, 20, 12.5), _l(20, 12.5, 24.6, 7.2),
        _t(-1.5, 10, "{DESIGNATION}", 2.5, "right")],
    [_p("86", 5, 0, "up"), _p("85", 5, 20, "down"), _p("87", 15, 0, "up"), _p("87a", 25, 0, "up"),
     _p("30", 20, 20, "down")])

FUSE = _sym(
    [_r(5, 0, 10, 5), _l(0, 2.5, 20, 2.5), _t(10, -2, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 2.5, "left", False), _p("2", 20, 2.5, "right", False)])

RESISTOR = _sym(
    [_l(0, 2.5, 5, 2.5), _r(5, 0, 10, 5), _l(15, 2.5, 20, 2.5), _t(10, -2, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 2.5, "left", False), _p("2", 20, 2.5, "right", False)])

DIODE = _sym(
    [_l(0, 2.5, 5, 2.5), _poly([5, 0, 5, 5, 10, 2.5], True, "body"), _l(10, 0, 10, 5), _l(10, 2.5, 15, 2.5),
     _t(7.5, -2, "{DESIGNATION}", 2.5, "center")],
    [_p("A", 0, 2.5, "left", False), _p("K", 15, 2.5, "right", False)])

LED = _sym(
    [_l(0, 2.5, 5, 2.5), _poly([5, 0, 5, 5, 10, 2.5], True, "body"), _l(10, 0, 10, 5), _l(10, 2.5, 15, 2.5),
     _l(6.5, -1, 8.5, -3), _poly([8.5, -3, 7.4, -2.8, 8.3, -1.9], True, "solid"),
     _l(9.5, -1, 11.5, -3), _poly([11.5, -3, 10.4, -2.8, 11.3, -1.9], True, "solid"),
     _t(7.5, 7.5, "{DESIGNATION}", 2.5, "center")],
    [_p("A", 0, 2.5, "left", False), _p("K", 15, 2.5, "right", False)])

SWITCH_NO = _sym(
    [_l(0, 5, 5, 5), _l(5, 5, 14, 1.5), _l(15, 5, 20, 5), _t(10, -1.5, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 5, "left", False), _p("2", 20, 5, "right", False)])

SWITCH_NC = _sym(
    [_l(0, 5, 5, 5), _l(5, 5, 16, 3), _l(15, 5, 20, 5), _l(15, 5, 15, 2.5),
     _t(10, -1.5, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 5, "left", False), _p("2", 20, 5, "right", False)])

PUSH_BUTTON = _sym(
    [_l(0, 5, 5, 5), _l(5, 5, 14, 1.5), _l(15, 5, 20, 5),
     _l(9.5, 3.2, 9.5, 2.2, 0.18), _l(9.5, 1.4, 9.5, 0.4, 0.18), _l(9.5, -0.4, 9.5, -1.5, 0.18),
     _l(7.5, -1.5, 11.5, -1.5), _l(7.5, -1.5, 7.5, -0.5), _l(11.5, -1.5, 11.5, -0.5),
     _t(10, -4.5, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 5, "left", False), _p("2", 20, 5, "right", False)])

LAMP = _sym(
    [_l(0, 5, 6, 5), _c(10, 5, 4), _l(7.17, 2.17, 12.83, 7.83), _l(7.17, 7.83, 12.83, 2.17), _l(14, 5, 20, 5),
     _t(10, -1.5, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 5, "left", False), _p("2", 20, 5, "right", False)])

MOTOR = _sym(
    [_l(0, 5, 5, 5), _c(10, 5, 5), _t(10, 5, "M", 4.0, "center"), _l(15, 5, 20, 5),
     _t(10, -2.5, "{DESIGNATION}", 2.5, "center")],
    [_p("1", 0, 5, "left", False), _p("2", 20, 5, "right", False)])

HORN = _sym(
    [_l(7.5, -2.5, 7.5, 2.5), _r(5, 2.5, 5, 5), _poly([10, 2.5, 15, 0, 15, 10, 10, 7.5], True, "body"),
     _l(7.5, 7.5, 7.5, 12.5), _t(3.5, 5, "{DESIGNATION}", 2.5, "right")],
    [_p("1", 7.5, -2.5, "up", False), _p("2", 7.5, 12.5, "down", False)])

SOLENOID = _sym(
    _coil() + [_t(-1.5, 10, "{DESIGNATION}", 2.5, "right")],
    [_p("1", 5, 0, "up", False), _p("2", 5, 20, "down", False)])

GROUND = _sym(
    [_l(5, 0, 5, 5), _l(0, 5, 10, 5), _l(1.75, 6.75, 8.25, 6.75), _l(3.5, 8.5, 6.5, 8.5),
     _t(11.5, 5, "{DESIGNATION}", 2.5, "left")],
    [_p("31", 5, 0, "up")])

BATTERY = _sym(
    [_l(5, 0, 5, 6), _l(0, 6, 10, 6), _l(2.5, 8.5, 7.5, 8.5, 0.7), _l(5, 8.5, 5, 15),
     _t(11.5, 7.25, "{DESIGNATION}", 2.5, "left")],
    [_p("+", 5, 0, "up"), _p("-", 5, 15, "down")])

STARTER_SYMBOLS: list[tuple[str, str, dict]] = [
    ("Relay 4-pin (30, 85, 86, 87)", "Make contact relay, DIN 72552 terminals", RELAY_4),
    ("Relay 5-pin changeover (30, 85, 86, 87, 87a)", "Changeover relay, DIN 72552 terminals", RELAY_5),
    ("Fuse", "Fuse, pins 1 and 2", FUSE),
    ("Resistor", "Resistor, pins 1 and 2", RESISTOR),
    ("Diode", "Diode, anode A and cathode K", DIODE),
    ("LED", "Light-emitting diode, anode A and cathode K", LED),
    ("Switch, normally open", "Make contact, pins 1 and 2", SWITCH_NO),
    ("Switch, normally closed", "Break contact, pins 1 and 2", SWITCH_NC),
    ("Push button, normally open", "Push button with make contact, pins 1 and 2", PUSH_BUTTON),
    ("Lamp", "Lamp, pins 1 and 2", LAMP),
    ("Motor", "DC motor, pins 1 and 2", MOTOR),
    ("Horn", "Horn / buzzer, pins 1 and 2", HORN),
    ("Solenoid", "Solenoid / valve coil, pins 1 and 2", SOLENOID),
    ("Ground (31)", "Ground point, terminal 31", GROUND),
    ("Battery", "Battery, + and -", BATTERY),
]
