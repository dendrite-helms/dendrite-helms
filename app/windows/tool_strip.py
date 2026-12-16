# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the tool strip under the title bar (design log §178).

Five groups by default (Reset to Standard): File (New, Open, Save) | Edit
(Undo, Redo) | the open sheet's drawing tools (one block: logical or harness
tools, whichever the sheet is) | Sheet (Run Design Rule Check, Export PDF) |
Data (Database Editor, Project Navigator), with the Markup group (§182: Line,
Arrow, Rectangle, Circle, Text and the colour button) after the drawing
tools, then View → Crosshair (§187). Buttons are the menus' own
commands (a proxy per button follows its command's enabled state), 24 px
line icons drawn in the Device Tree's style in both looks; a command with no
drawn icon shows its short name. A drawing tool's button stays pressed while
the tool is on, a switch's (Crosshair) while it is on. Customize Tool Strip… (right-click the strip, or View) picks
and orders the buttons; the choice is kept per user (preferences, "ToolStrip").
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QMenu, QPushButton, QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

SEPARATOR = "|"
DRAWING = "@drawing"                      # the open sheet's drawing tools, as one block (§178 C3)
MARKUP = "@markup"                        # the markup tools and the colour button, as one block (§182)
CROSSHAIR = "View/Crosshair"              # §187
STANDARD = ["File/New Project…", "File/Open Project…", "File/Save", SEPARATOR,
            "Edit/Undo", "Edit/Redo", SEPARATOR, DRAWING, SEPARATOR, MARKUP, SEPARATOR, CROSSHAIR, SEPARATOR,
            "Sheet/Run Design Rule Check", "File/Export PDF…", SEPARATOR,
            "Data/Database Editor", "Data/Project Navigator"]

# command id → icon kind (the rest show their short name)
ICON_OF = {
    "File/New Project…": "new", "File/Open Project…": "open", "File/Save": "save", "Edit/Undo": "undo",
    "Edit/Redo": "redo", "Sheet/Run Design Rule Check": "drc", "File/Export PDF…": "pdf", "File/Print…": "print",
    "Data/Database Editor": "database", "Data/Project Navigator": "navigator",
    "Sheet/Release Revision…": "release", "File/Export Reports…": "reports",
    "Draw/Wire": "wire", "Draw/Net Label": "label", "Draw/Sheet Port": "port", "Draw/Wire Type…": "wire_type",
    "Draw/Place Component": "place", "Draw/Split Wires Along a Line": "knife", "Draw/Harness Segment": "segment",
    "Draw/Breakout Point": "breakout", "Draw/Place Connector / Device Reference": "connector",
    "Draw/Place Splice on Segment": "splice", "Draw/Place Accessory (Conduit, Tape, Clamp…)": "accessory",
    "Draw/Select": "select",
    "Draw/Line": "m_line", "Draw/Arrow": "m_arrow", "Draw/Rectangle": "m_rect", "Draw/Circle": "m_ellipse",
    "Draw/Text": "m_text", CROSSHAIR: "crosshair",
}


def clean(text: str) -> str:
    """A menu text as the user reads it: no & mnemonic, no "\\tW" key."""
    return text.split("\t")[0].replace("&", "").strip()


def commands(menubar) -> list[tuple[str, str, QAction]]:
    """
    Every command in the menus: (id "Menu/Text", menu title, action), in menu
    order. A command keeps the id it had the first time (Undo's text changes
    to "Undo Move — A10"). Submenus are found as the bar's QMenu children —
    never through QAction.menu(), which with PySide6 6.10 deletes the submenu.
    """
    submenus = {m.menuAction(): m for m in menubar.findChildren(QMenu)}
    out: list[tuple[str, str, QAction]] = []

    def walk(menu: QMenu, top: str) -> None:
        for act in menu.actions():
            if act.isSeparator():
                continue
            sub = submenus.get(act)
            if sub is not None:
                walk(sub, top)
                continue
            cid = act.property("strip_id")
            if not cid and clean(act.text()):
                cid = f"{top}/{clean(act.text())}"
                act.setProperty("strip_id", cid)
            if cid:
                out.append((str(cid), top, act))
    for act in menubar.actions():
        sub = submenus.get(act)
        if sub is not None:
            walk(sub, clean(act.text()))
    return out


# ── Icons ───────────────────────────────────────────────────────────────────

_cache: dict[tuple[str, str], QIcon] = {}


def icon(kind: str, ink: QColor | None = None) -> QIcon:
    """A 24 px line icon (drawn at 48), the Device Tree's style, in both looks."""
    from PySide6.QtWidgets import QApplication
    if ink is None:
        app = QApplication.instance()
        ink = (QColor(app.palette().color(app.palette().ColorRole.Text)) if isinstance(app, QApplication)
               else QColor("#334155"))
        ink.setAlpha(215)
    key = (kind, ink.name(QColor.NameFormat.HexArgb))
    if key in _cache:
        return _cache[key]
    pm = QPixmap(48, 48)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(ink, 3.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _DRAW.get(kind, _draw_unknown)(p, ink)
    p.end()
    out = QIcon(pm)
    _cache[key] = out
    return out


def _page(p: QPainter) -> None:
    path = QPainterPath(QPointF(12, 6))
    for x, y in ((28, 6), (36, 14), (36, 42), (12, 42)):
        path.lineTo(QPointF(x, y))
    path.closeSubpath()
    p.drawPath(path)
    p.drawPolyline(QPolygonF([QPointF(28, 6), QPointF(28, 14), QPointF(36, 14)]))


def _arrow_head(p: QPainter, tip: QPointF, dx: float, dy: float) -> None:
    p.drawLine(tip, tip + QPointF(-dx * 7 - dy * 5, -dy * 7 + dx * 5))
    p.drawLine(tip, tip + QPointF(-dx * 7 + dy * 5, -dy * 7 - dx * 5))


def _draw_new(p, ink):
    _page(p)
    p.drawLine(QPointF(24, 22), QPointF(24, 34))
    p.drawLine(QPointF(18, 28), QPointF(30, 28))


def _draw_open(p, ink):
    p.drawPolyline(QPolygonF([QPointF(6, 38), QPointF(6, 12), QPointF(18, 12), QPointF(22, 16), QPointF(38, 16),
                              QPointF(38, 22)]))
    p.drawPolygon(QPolygonF([QPointF(6, 38), QPointF(12, 22), QPointF(44, 22), QPointF(38, 38)]))


def _draw_save(p, ink):
    p.drawRoundedRect(QRectF(8, 8, 32, 32), 3, 3)
    p.drawRect(QRectF(15, 8, 18, 10))
    p.drawRect(QRectF(14, 26, 20, 14))


def _draw_undo(p, ink, mirror: bool = False):
    path = QPainterPath(QPointF(14, 20))
    path.cubicTo(QPointF(24, 10), QPointF(42, 14), QPointF(38, 30))
    path.cubicTo(QPointF(36, 38), QPointF(28, 40), QPointF(22, 38))
    if mirror:
        p.save()
        p.translate(48, 0)
        p.scale(-1, 1)
    p.drawPath(path)
    p.drawPolyline(QPolygonF([QPointF(12, 10), QPointF(13, 21), QPointF(24, 22)]))
    if mirror:
        p.restore()


def _draw_redo(p, ink):
    _draw_undo(p, ink, mirror=True)


def _draw_select(p, ink):
    p.drawPolygon(QPolygonF([QPointF(14, 8), QPointF(14, 38), QPointF(21, 31), QPointF(27, 42), QPointF(32, 40),
                             QPointF(26, 29), QPointF(36, 29)]))


def _draw_wire(p, ink):
    p.drawPolyline(QPolygonF([QPointF(8, 36), QPointF(20, 36), QPointF(20, 14), QPointF(40, 14)]))
    p.setBrush(ink)
    p.drawEllipse(QPointF(8, 36), 3, 3)
    p.drawEllipse(QPointF(40, 14), 3, 3)


def _draw_label(p, ink):
    """A straight wire with a dot at each end and a diagonal stroke across it (the user's design)."""
    p.drawLine(QPointF(8, 24), QPointF(40, 24))
    p.drawLine(QPointF(19, 34), QPointF(29, 14))
    p.setBrush(ink)
    p.drawEllipse(QPointF(8, 24), 3, 3)
    p.drawEllipse(QPointF(40, 24), 3, 3)


def _draw_port(p, ink):
    p.drawLine(QPointF(6, 24), QPointF(16, 24))
    p.drawPolygon(QPolygonF([QPointF(16, 16), QPointF(34, 16), QPointF(42, 24), QPointF(34, 32), QPointF(16, 32)]))


def _draw_place(p, ink):
    p.drawRect(QRectF(10, 12, 24, 24))
    p.drawLine(QPointF(36, 8), QPointF(36, 20))
    p.drawLine(QPointF(30, 14), QPointF(42, 14))


def _draw_wire_type(p, ink):
    p.drawLine(QPointF(6, 34), QPointF(42, 34))
    p.drawLine(QPointF(14, 12), QPointF(34, 12))
    p.drawLine(QPointF(24, 12), QPointF(24, 28))


def _draw_knife(p, ink):
    """Two straight wires with dots at their ends and a vertical dotted line cutting both (the user's design)."""
    for y in (16, 32):
        p.drawLine(QPointF(8, y), QPointF(40, y))
    p.setBrush(ink)
    for y in (16, 32):
        p.drawEllipse(QPointF(8, y), 3, 3)
        p.drawEllipse(QPointF(40, y), 3, 3)
    pen = QPen(ink, 3.0)
    pen.setStyle(Qt.PenStyle.DotLine)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(24, 5), QPointF(24, 43))


def _draw_segment(p, ink):
    pen = p.pen()
    pen.setWidthF(6.0)
    p.setPen(pen)
    p.drawLine(QPointF(10, 34), QPointF(38, 14))


def _draw_breakout(p, ink):
    p.drawLine(QPointF(6, 24), QPointF(24, 24))
    p.drawLine(QPointF(24, 24), QPointF(42, 12))
    p.drawLine(QPointF(24, 24), QPointF(42, 36))
    p.setBrush(ink)
    p.drawEllipse(QPointF(24, 24), 4, 4)


def _draw_connector(p, ink):
    p.drawRect(QRectF(14, 8, 14, 32))
    for y in (14, 24, 34):
        p.drawLine(QPointF(28, y), QPointF(40, y))


def _draw_splice(p, ink):
    p.drawLine(QPointF(6, 24), QPointF(42, 24))
    p.setBrush(ink)
    p.drawPolygon(QPolygonF([QPointF(24, 15), QPointF(33, 24), QPointF(24, 33), QPointF(15, 24)]))


def _draw_accessory(p, ink):
    p.drawRoundedRect(QRectF(8, 16, 32, 16), 4, 4)
    for x in (16, 24, 32):
        p.drawLine(QPointF(x, 16), QPointF(x, 32))


def _draw_drc(p, ink):
    p.drawEllipse(QPointF(24, 24), 17, 17)
    p.drawPolyline(QPolygonF([QPointF(15, 24), QPointF(22, 31), QPointF(33, 17)]))


def _draw_pdf(p, ink):
    _page(p)
    p.drawLine(QPointF(17, 24), QPointF(31, 24))
    p.drawLine(QPointF(17, 30), QPointF(31, 30))
    p.drawLine(QPointF(17, 36), QPointF(26, 36))


def _draw_print(p, ink):
    p.drawRect(QRectF(14, 6, 20, 12))
    p.drawRoundedRect(QRectF(6, 18, 36, 16), 3, 3)
    p.drawRect(QRectF(14, 28, 20, 14))


def _draw_database(p, ink):
    p.drawEllipse(QRectF(10, 6, 28, 10))
    p.drawLine(QPointF(10, 11), QPointF(10, 37))
    p.drawLine(QPointF(38, 11), QPointF(38, 37))
    path = QPainterPath(QPointF(10, 37))
    path.arcTo(QRectF(10, 32, 28, 10), 180, 180)
    p.drawPath(path)
    path = QPainterPath(QPointF(10, 24))
    path.arcTo(QRectF(10, 19, 28, 10), 180, 180)
    p.drawPath(path)


def _draw_navigator(p, ink):
    p.drawRect(QRectF(8, 8, 32, 32))
    for y in (17, 25, 33):
        p.drawLine(QPointF(8, y - 1), QPointF(40, y - 1))
    p.drawLine(QPointF(18, 8), QPointF(18, 40))


def _draw_release(p, ink):
    p.drawLine(QPointF(12, 42), QPointF(12, 6))
    p.drawPolygon(QPolygonF([QPointF(12, 8), QPointF(38, 8), QPointF(32, 16), QPointF(38, 24), QPointF(12, 24)]))


def _draw_reports(p, ink):
    p.drawRect(QRectF(8, 8, 32, 32))
    for x, h in ((16, 10), (24, 18), (32, 14)):
        p.drawLine(QPointF(x, 34), QPointF(x, 34 - h))


def _draw_crosshair(p, ink):
    """Two long thin lines crossing, open in the middle."""
    for a, b in ((5, 19), (29, 43)):
        p.drawLine(QPointF(a, 24), QPointF(b, 24))
        p.drawLine(QPointF(24, a), QPointF(24, b))
    p.setBrush(ink)
    p.drawEllipse(QPointF(24, 24), 1.5, 1.5)


def _draw_m_line(p, ink):
    p.drawLine(QPointF(10, 38), QPointF(38, 10))


def _draw_m_arrow(p, ink):
    p.drawLine(QPointF(10, 38), QPointF(36, 12))
    p.setBrush(ink)
    p.drawPolygon(QPolygonF([QPointF(39, 9), QPointF(26, 13), QPointF(35, 22)]))
    p.setBrush(Qt.BrushStyle.NoBrush)


def _draw_m_rect(p, ink):
    p.drawRect(QRectF(8, 12, 32, 24))


def _draw_m_ellipse(p, ink):
    p.drawEllipse(QRectF(8, 10, 32, 28))


def _draw_m_text(p, ink):
    p.drawLine(QPointF(12, 10), QPointF(36, 10))
    p.drawLine(QPointF(24, 10), QPointF(24, 40))
    p.drawLine(QPointF(18, 40), QPointF(30, 40))


def colour_icon(hex_colour: str) -> QIcon:
    """The colour button: a filled square of the current markup colour, outlined."""
    pm = QPixmap(48, 48)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor("#64748B"), 2.0))
    p.setBrush(QColor(hex_colour))
    p.drawRoundedRect(QRectF(9, 9, 30, 30), 5, 5)
    p.end()
    return QIcon(pm)


def _draw_unknown(p, ink):
    p.drawRect(QRectF(10, 10, 28, 28))


_DRAW: dict[str, Callable] = {
    "new": _draw_new, "open": _draw_open, "save": _draw_save, "undo": _draw_undo, "redo": _draw_redo,
    "select": _draw_select, "wire": _draw_wire, "label": _draw_label, "port": _draw_port, "place": _draw_place,
    "wire_type": _draw_wire_type, "knife": _draw_knife, "segment": _draw_segment, "breakout": _draw_breakout,
    "connector": _draw_connector, "splice": _draw_splice, "accessory": _draw_accessory, "drc": _draw_drc,
    "pdf": _draw_pdf, "print": _draw_print, "database": _draw_database, "navigator": _draw_navigator,
    "release": _draw_release, "reports": _draw_reports,
    "m_line": _draw_m_line, "m_arrow": _draw_m_arrow, "m_rect": _draw_m_rect, "m_ellipse": _draw_m_ellipse,
    "m_text": _draw_m_text, "crosshair": _draw_crosshair,
}


# ── The strip ───────────────────────────────────────────────────────────────

def saved_items() -> list[str]:
    from app.utils.settings import app_settings
    qs = app_settings("ToolStrip")
    raw = qs.value("items")
    if isinstance(raw, str):
        raw = [raw]
    if not (isinstance(raw, list) and raw):
        return list(STANDARD)
    items = [str(x) for x in raw]
    if MARKUP not in items and qs.value("markup_offered") in (None, False, "false", "0", 0):
        # A strip customized before the markups (§182): the group is added once, after the
        # drawing tools; removed again, it stays away.
        at = items.index(DRAWING) + 1 if DRAWING in items else len(items)
        items[at:at] = [SEPARATOR, MARKUP]
        qs.setValue("items", items)
    qs.setValue("markup_offered", True)
    if CROSSHAIR not in items and qs.value("crosshair_offered") in (None, False, "false", "0", 0):
        # The same for the Crosshair button (§187), after the markup tools.
        at = next((items.index(x) + 1 for x in (MARKUP, DRAWING) if x in items), len(items))
        items[at:at] = [SEPARATOR, CROSSHAIR]
        qs.setValue("items", items)
    qs.setValue("crosshair_offered", True)
    return items


def save_items(items: list[str]) -> None:
    from app.utils.settings import app_settings
    qs = app_settings("ToolStrip")
    qs.setValue("items", list(items))
    for group in ("markup_offered", "crosshair_offered"):      # the user saw them: removed, they stay away
        qs.setValue(group, True)


class ToolStrip(QToolBar):
    """The main window's tool strip; `drawing` gives the drawing tools (logical, harness, select)."""

    def __init__(self, window: QMainWindow, drawing: Callable[[], tuple[list[QAction], list[QAction], QAction]],
                 markup: Callable[[], tuple[list[QAction], QMenu]] | None = None):
        super().__init__("Tool Strip", window)
        self.setObjectName("ToolStrip")
        self.setMovable(False)
        self.setFloatable(False)
        self.setIconSize(QSize(24, 24))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self._window = window
        self._drawing = drawing
        self._markup = markup
        self._colour_button: QToolButton | None = None
        self._proxies: dict[int, QAction] = {}        # id(original) → its button's action
        self._ids: dict[QAction, str] = {}            # button action → command id
        self.rebuild()

    # A proxy per button: its command's text, key and enabled state; a click runs the command.
    def _proxy(self, cid: str, original: QAction, drawing: bool = False) -> QAction:
        proxy = QAction(self)
        text = clean(original.text())
        key = original.text().split("\t")[1] if "\t" in original.text() else original.shortcut().toString()
        proxy.setText(text)
        proxy.setToolTip(f"{text} ({key})" if key else text)
        kind = ICON_OF.get(cid)
        if kind:
            proxy.setIcon(icon(kind))
        proxy.setCheckable(drawing or original.isCheckable())
        proxy.triggered.connect(lambda _c=False, o=original: o.trigger())

        def follow() -> None:
            proxy.setEnabled(original.isEnabled())
            now = clean(original.text())
            if now and now != proxy.text():                # Undo → "Undo Move — A10"
                proxy.setText(now)
                proxy.setToolTip(f"{now} ({key})" if key else now)
            if original.isCheckable():                # a switch (View → Crosshair): pressed while it is on
                proxy.setChecked(original.isChecked())
            if drawing:                               # the open sheet's tools only (§178 point 2)
                proxy.setVisible(original.isEnabled())
        original.changed.connect(follow)
        follow()
        self._proxies[id(original)] = proxy
        self._ids[proxy] = cid
        return proxy

    def rebuild(self) -> None:
        self.clear()
        self._colour_button = None
        self._proxies.clear()
        self._ids.clear()
        found = {cid: act for cid, _top, act in commands(self._window.menuBar())}
        last_sep = True
        for cid in saved_items():
            if cid == SEPARATOR:
                if not last_sep:
                    self.addSeparator()
                    last_sep = True
                continue
            if cid == MARKUP:
                if self._markup is not None:
                    tools, colours = self._markup()
                    for act in tools:
                        draw_id = next((c for c, a in found.items() if a is act), "Draw/" + clean(act.text()))
                        proxy = self._proxy(draw_id, act)
                        proxy.setCheckable(True)                  # pressed while that markup tool is on
                        self.addAction(proxy)
                    self._add_colour_button(colours)
                    last_sep = False
                continue
            if cid == DRAWING:
                logical, harness, select = self._drawing()
                for act in [select, *logical, *harness]:
                    draw_id = next((c for c, a in found.items() if a is act), "Draw/" + clean(act.text()))
                    self.addAction(self._proxy(draw_id, act, drawing=True))
                last_sep = False
                continue
            act = found.get(cid)
            if act is None:
                continue                              # a command that no longer exists
            proxy = self._proxy(cid, act)
            self.addAction(proxy)
            if proxy.icon().isNull():                 # no drawn icon: its short name (§178 C2)
                button = self.widgetForAction(proxy)
                if isinstance(button, QToolButton):
                    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            last_sep = False

    def _add_colour_button(self, colours: QMenu) -> None:
        from app.canvas.markups import current_colour
        button = QToolButton(self)
        button.setMenu(colours)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setToolTip("Markup colour — for new markups, and the selected ones take it")
        button.setIconSize(QSize(24, 24))
        self._colour_button = button
        self._colour_action = self.addWidget(button)
        self._colour_action.setText("Markup Colour")
        self.show_colour(current_colour())

    def show_colour(self, colour: str) -> None:
        """The colour button shows the markup colour now chosen."""
        from app.database.markup_queries import COLOURS
        button = self._colour_button
        if button is None:
            return
        try:
            button.setIcon(colour_icon(COLOURS.get(colour, "#000000")))
            self._colour_action.setIcon(button.icon())
        except RuntimeError:                              # removed by a rebuild
            self._colour_button = None

    def tool_pressed(self, original: QAction | None) -> None:
        """The drawing tool now on (None: none): its button stays pressed, the others pop up."""
        logical, harness, select = self._drawing()
        markups = self._markup()[0] if self._markup is not None else []
        for act in [select, *logical, *harness, *markups]:
            proxy = self._proxies.get(id(act))
            if proxy is not None:
                proxy.setChecked(act is original)

    def _context_menu(self, pos) -> None:
        menu = QMenu(self)
        under = self.actionAt(pos)
        if under is not None and self._colour_button is not None and self.widgetForAction(under) is self._colour_button:
            under = next((p for a in (self._markup()[0] if self._markup is not None else [])
                          if (p := self._proxies.get(id(a))) is not None), under)    # the colour button: its group
        remove = None
        if under is not None and under in self._ids:
            remove = menu.addAction("Remove from Tool Strip")
        customize = menu.addAction("Customize Tool Strip…")
        hide = menu.addAction("Hide Tool Strip")
        chosen = menu.exec(self.mapToGlobal(pos))
        if chosen is None:
            return
        if chosen is remove and under is not None:
            cid = self._ids[under]
            drawing_ids = {self._ids[p] for a in self._drawing_all() if (p := self._proxies.get(id(a))) is not None}
            items = saved_items()
            markup_ids = ({self._ids[p] for a in self._markup()[0] if (p := self._proxies.get(id(a))) is not None}
                          if self._markup is not None else set())
            block = DRAWING if cid in drawing_ids else MARKUP if cid in markup_ids else cid
            items = [i for i in items if i != block]
            save_items(items)
            self.rebuild()
        elif chosen is customize:
            self.customize()
        elif chosen is hide:
            self.setVisible(False)
            from app.utils.settings import app_settings
            app_settings("ToolStrip").setValue("shown", False)

    def _drawing_all(self) -> list[QAction]:
        logical, harness, select = self._drawing()
        return [select, *logical, *harness]

    def customize(self) -> None:
        dlg = CustomizeDialog(self._window, commands(self._window.menuBar()), saved_items())
        if dlg.exec() == QDialog.DialogCode.Accepted:
            save_items(dlg.items())
            self.rebuild()


class CustomizeDialog(QDialog):
    """Customize Tool Strip… (§178 point 5 C): every menu command on the left, the strip in order on the right."""

    def __init__(self, parent: QWidget | None, available: list[tuple[str, str, QAction]], items: list[str]):
        super().__init__(parent)
        self.setWindowTitle("Customize Tool Strip")
        self.resize(720, 460)
        self._names = {cid: clean(act.text()) for cid, _t, act in available}
        self._names[DRAWING] = "Drawing tools of the sheet"
        self._names[MARKUP] = "Markup tools and colour"
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("Available commands"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        tops: dict[str, QTreeWidgetItem] = {}
        block = QTreeWidgetItem(["Drawing tools of the sheet (one block)"])
        block.setData(0, Qt.ItemDataRole.UserRole, DRAWING)
        self.tree.addTopLevelItem(block)
        marks = QTreeWidgetItem(["Markup tools and colour (one block)"])
        marks.setData(0, Qt.ItemDataRole.UserRole, MARKUP)
        marks.setIcon(0, icon("m_arrow"))
        self.tree.addTopLevelItem(marks)
        for cid, top, act in available:
            if top == "Draw":
                continue                                # the drawing tools come as the block
            parent_item = tops.get(top)
            if parent_item is None:
                parent_item = tops[top] = QTreeWidgetItem([top])
                self.tree.addTopLevelItem(parent_item)
            child = QTreeWidgetItem([clean(act.text())])
            child.setData(0, Qt.ItemDataRole.UserRole, cid)
            kind = ICON_OF.get(cid)
            if kind:
                child.setIcon(0, icon(kind))
            parent_item.addChild(child)
        self.tree.itemDoubleClicked.connect(lambda _i, _c: self._add())
        left.addWidget(self.tree)
        row.addLayout(left, 1)
        mid = QVBoxLayout()
        mid.addStretch()
        for text, slot in (("Add →", self._add), ("← Remove", self._remove), ("▲", lambda: self._move(-1)),
                           ("▼", lambda: self._move(1)), ("Add Separator", self._add_separator)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            mid.addWidget(b)
        mid.addStretch()
        row.addLayout(mid)
        right = QVBoxLayout()
        right.addWidget(QLabel("On the strip (left to right)"))
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        right.addWidget(self.list)
        row.addLayout(right, 1)
        lay.addLayout(row)
        bottom = QHBoxLayout()
        reset = QPushButton("Reset to Standard")
        reset.clicked.connect(lambda: self._fill(STANDARD))
        bottom.addWidget(reset)
        bottom.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        bottom.addWidget(buttons)
        lay.addLayout(bottom)
        self._fill(items)

    def _row(self, cid: str) -> QListWidgetItem:
        text = "──────── (separator)" if cid == SEPARATOR else self._names.get(cid, cid)
        item = QListWidgetItem(text)
        item.setData(Qt.ItemDataRole.UserRole, cid)
        kind = ICON_OF.get(cid)
        if kind:
            item.setIcon(icon(kind))
        return item

    def _fill(self, items: list[str]) -> None:
        self.list.clear()
        for cid in items:
            if cid == SEPARATOR or cid in self._names:
                self.list.addItem(self._row(cid))

    def items(self) -> list[str]:
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def _add(self) -> None:
        cur = self.tree.currentItem()
        cid = cur.data(0, Qt.ItemDataRole.UserRole) if cur is not None else None
        if not cid or (cid in (DRAWING, MARKUP) and cid in self.items()):
            return
        at = self.list.currentRow() + 1 if self.list.currentRow() >= 0 else self.list.count()
        self.list.insertItem(at, self._row(cid))
        self.list.setCurrentRow(at)

    def _add_separator(self) -> None:
        at = self.list.currentRow() + 1 if self.list.currentRow() >= 0 else self.list.count()
        self.list.insertItem(at, self._row(SEPARATOR))
        self.list.setCurrentRow(at)

    def _remove(self) -> None:
        row = self.list.currentRow()
        if row >= 0:
            self.list.takeItem(row)

    def _move(self, step: int) -> None:
        row = self.list.currentRow()
        to = row + step
        if row < 0 or not 0 <= to < self.list.count():
            return
        item = self.list.takeItem(row)
        self.list.insertItem(to, item)
        self.list.setCurrentRow(to)
