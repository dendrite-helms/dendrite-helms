# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the crosshair on a sheet (design log §187).

View → Crosshair (key C; off to start with, remembered on this computer): two
thin lines across the sheet's window that follow the mouse pointer, to see
whether items line up. They stand on the nearest snap grid point — with the
Wire tool on, on the wire snap grid, where the click would land. Drawn by the
view, not the scene, so printing, PDF and pictures of a sheet never have them.

View → Crosshair Look (§188): their colour — Standard (the look's selection
colour) or one of the markup colours — and thickness in screen pixels, the
same at every zoom. Also remembered on this computer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from app.database.markup_queries import COLOURS as MARKUP_COLOURS

if TYPE_CHECKING:
    from app.canvas.sheet_canvas import SheetCanvas

SETTING = "crosshair"
STANDARD = "standard"                                       # the colour that follows View → Appearance
COLOURS = (STANDARD, *MARKUP_COLOURS)
WIDTHS: dict[str, int] = {"thin": 1, "medium": 2, "thick": 3}     # pixels on the screen
_ALPHA = 150                                                # see-through: what is under a line stays readable


def enabled() -> bool:
    from app.utils.settings import app_settings
    return bool(app_settings("MainWindow").value(SETTING, False, type=bool))


def set_enabled(on: bool) -> None:
    from app.utils.settings import app_settings
    app_settings("MainWindow").setValue(SETTING, bool(on))


def colour_name() -> str:
    from app.utils.settings import app_settings
    name = str(app_settings("MainWindow").value(SETTING + "_colour", STANDARD))
    return name if name in COLOURS else STANDARD


def width_name() -> str:
    from app.utils.settings import app_settings
    name = str(app_settings("MainWindow").value(SETTING + "_width", "thin"))
    return name if name in WIDTHS else "thin"


def save_look(colour: str, width: str) -> None:
    from app.utils.settings import app_settings
    if colour not in COLOURS or width not in WIDTHS:
        raise ValueError(f"no such crosshair look: {colour}, {width}")
    app_settings("MainWindow").setValue(SETTING + "_colour", colour)
    app_settings("MainWindow").setValue(SETTING + "_width", width)


def hex_colour(name: str) -> str:
    """A colour's "#RRGGBB"; Standard: the selection colour of the look now on."""
    from app.utils.theme import PAL
    return MARKUP_COLOURS.get(name) or PAL.select.name()


class Crosshair:
    """The crosshair of one sheet view."""

    def __init__(self, canvas: "SheetCanvas") -> None:
        self._canvas = canvas
        self._pointer: QPoint | None = None      # in the view, None: the pointer is elsewhere
        self._shown_at: QPoint | None = None     # where the lines are on the screen now
        self.on = enabled()
        self._colour, self._width = colour_name(), width_name()

    def read_look(self) -> None:
        """View → Crosshair Look changed."""
        self._colour, self._width = colour_name(), width_name()
        self._canvas.viewport().update()

    def set_on(self, on: bool) -> None:
        self.on = on
        self._canvas.viewport().update()

    def move(self, pointer: QPoint | None) -> None:
        """The pointer moved (None: it left the view). Only the two lines' strips are redrawn."""
        self._pointer = QPoint(pointer) if pointer is not None else None
        if not self.on:
            return
        at = self.point()
        now = self._canvas.mapFromScene(at) if at is not None else None
        if now == self._shown_at:
            return
        for place in (self._shown_at, now):
            if place is not None:
                self._redraw(place)
        self._shown_at = now

    def point(self) -> QPointF | None:
        """Where the lines cross, in sheet mm."""
        if self._pointer is None:
            return None
        from app.canvas.sheet_scene import SceneMode
        p = self._canvas.mapToScene(self._pointer)
        scene = self._canvas.sheet_scene
        g = (scene.wire_snap_grid_mm if scene.mode == SceneMode.WIRE else 0) or scene.snap_grid_mm or 0
        return QPointF(round(p.x() / g) * g, round(p.y() / g) * g) if g > 0 else p

    def _redraw(self, place: QPoint) -> None:
        viewport = self._canvas.viewport()
        viewport.update(QRect(place.x() - 3, 0, 7, viewport.height()))
        viewport.update(QRect(0, place.y() - 3, viewport.width(), 7))

    def paint(self, painter: QPainter) -> None:
        at = self.point() if self.on else None
        if at is None:
            self._shown_at = None
            return
        self._shown_at = self._canvas.mapFromScene(at)
        area = self._canvas.mapToScene(self._canvas.viewport().rect()).boundingRect()
        colour = QColor(hex_colour(self._colour))
        colour.setAlpha(_ALPHA)
        pen = QPen(colour, WIDTHS[self._width])
        pen.setCosmetic(True)                    # as thick at every zoom
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(area.left(), at.y()), QPointF(area.right(), at.y()))
        painter.drawLine(QPointF(at.x(), area.top()), QPointF(at.x(), area.bottom()))
        painter.restore()
