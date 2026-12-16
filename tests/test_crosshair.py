# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§187: View → Crosshair — off to start with, C and the strip button switch it,
on the snap grid (the Wire tool: the wire snap grid), on logical and harness
sheets, gone when the pointer leaves, never in the scene (printing, PDF).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QTransform
from PySide6.QtTest import QTest

from app.canvas import crosshair
from app.canvas.sheet_scene import SceneMode
from app.windows import tool_strip as ts
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def _fresh_preferences():
    """The preferences of a new user, before (the window reads them) and for the tests after."""
    from app.utils.settings import app_settings

    def clear():
        for key in ("", "_colour", "_width"):
            app_settings("MainWindow").remove(crosshair.SETTING + key)
        for key in ("items", "markup_offered", "crosshair_offered"):
            app_settings("ToolStrip").remove(key)
    clear()
    yield
    clear()


def _move(view, at: QPoint) -> None:
    where = QPointF(at)
    view.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, where, where, Qt.MouseButton.NoButton,
                                    Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


def _view(win):
    view = win._canvas
    view.resize(800, 600)
    view.show()
    view.setTransform(QTransform.fromScale(8, 8))
    view.centerOn(QPointF(100, 100))
    return view


def _point(view, at: QPoint) -> QPointF:
    """The pointer goes there; where the lines cross."""
    _move(view, at)
    point = view.crosshair.point()
    assert point is not None
    return point


def test_off_until_switched_on_and_remembered(lib):
    win = lib["win"]
    view = _view(win)
    assert not crosshair.enabled() and not win._crosshair_act.isChecked() and not view.crosshair.on
    QTest.keyClick(view, Qt.Key.Key_C)
    assert crosshair.enabled() and win._crosshair_act.isChecked() and view.crosshair.on
    QTest.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert view.crosshair.on, "Cmd/Ctrl+C is not C"
    from app.models.project import project
    win._open_sheet(project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"]))
    assert win._canvas is not view and win._canvas.crosshair.on, "a harness sheet opened later has it too"
    QTest.keyClick(win._canvas, Qt.Key.Key_C)
    assert not win._canvas.crosshair.on and not view.crosshair.on, "every open sheet"


def test_the_views_keys_are_letters_while_typing_a_text(lib):
    """C, and F (fit page), G (grid) and Space (pan), which the text did not get before §187."""
    win = lib["win"]
    view = _view(win)
    scene = win._scene
    scene.markups.start_text(QPointF(100, 100))
    grid, scale = scene.show_grid, view.current_scale()
    QTest.keyClicks(view, "fuse box cg")
    assert scene.markups.editor is not None and scene.markups.editor.toPlainText() == "fuse box cg"
    assert not view.crosshair.on and scene.show_grid == grid and view.current_scale() == scale
    assert not view._space_panning
    scene.markups.finish_text()
    QTest.keyClick(view, Qt.Key.Key_G)
    assert scene.show_grid != grid, "the keys again, once the text is finished"


def test_on_the_snap_grid(lib):
    win = lib["win"]
    win._crosshair_act.setChecked(True)
    view = _view(win)
    scene = win._scene
    scene.set_snap_grid(2.5)
    scene.wire_snap_grid_mm = 5.0
    p = _point(view, QPoint(333, 217))
    under = view.mapToScene(QPoint(333, 217))
    assert abs(p.x() / 2.5 - round(p.x() / 2.5)) < 1e-9 and abs(p.y() / 2.5 - round(p.y() / 2.5)) < 1e-9
    assert abs(p.x() - under.x()) <= 1.25 and abs(p.y() - under.y()) <= 1.25, "the nearest one"
    win._set_scene_mode(SceneMode.WIRE)
    p = _point(view, QPoint(335, 219))
    assert abs(p.x() / 5 - round(p.x() / 5)) < 1e-9, "the Wire tool: where the click lands"
    win._set_scene_mode(SceneMode.SELECT)


def _picture(view) -> QImage:
    return view.viewport().grab().toImage()


def test_drawn_across_the_view_and_gone_when_the_pointer_leaves(lib):
    win = lib["win"]
    view = _view(win)
    _move(view, QPoint(300, 200))
    without = _picture(view)
    win._crosshair_act.setChecked(True)
    at = view.mapFromScene(_point(view, QPoint(310, 210)))
    with_it = _picture(view)
    ratio = with_it.devicePixelRatio()

    def changed(x: int, y: int) -> bool:
        return any(without.pixel(int(x * ratio) + dx, int(y * ratio) + dy)
                   != with_it.pixel(int(x * ratio) + dx, int(y * ratio) + dy)
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    w, h = view.viewport().width(), view.viewport().height()
    assert changed(40, at.y()) and changed(w - 10, at.y()), "from edge to edge"
    assert changed(at.x(), 40) and changed(at.x(), h - 10)
    view.viewportEvent(QEvent(QEvent.Type.Leave))
    assert _picture(view) == without


def _line(view, at: QPoint) -> list[str]:
    """The pixels of the upright line, across it, where only the plain canvas is under it."""
    picture = _picture(view)
    ratio = picture.devicePixelRatio()
    row = [picture.pixelColor(int(at.x() * ratio) + dx, int(40 * ratio)).name() for dx in range(-8, 9)]
    return [c for c in row if c != row[0]]


def test_colour_and_thickness(lib):
    """§188: View → Crosshair Look; as before until something is chosen."""
    win = lib["win"]
    assert (crosshair.colour_name(), crosshair.width_name()) == ("standard", "thin")
    win._crosshair_act.setChecked(True)
    view = _view(win)
    win._scene.set_show_grid(False)
    at = view.mapFromScene(_point(view, QPoint(310, 210)))
    thin = _line(view, at)
    win._crosshair_width_acts["thick"].trigger()
    thick = _line(view, at)
    assert len(set(thin)) == 1 and thick == thin * 3, "three pixels instead of one"
    win._crosshair_colour_acts["violet"].trigger()
    assert _line(view, at)[0] != thin[0]
    assert (crosshair.colour_name(), crosshair.width_name()) == ("violet", "thick"), "remembered"
    ticked = [n for acts in (win._crosshair_colour_acts, win._crosshair_width_acts)
              for n, a in acts.items() if a.isChecked()]
    assert ticked == ["violet", "thick"]
    from app.models.project import project
    win._open_sheet(project.create_sheet("Body Harness", "harness", "A3", 420, 297, harness_id=lib["har"]))
    assert win._canvas.crosshair._colour == "violet", "a sheet opened later too"


def test_the_standard_colour_follows_the_look(lib):
    from app.utils import theme
    before = theme.style()
    win = lib["win"]
    try:
        win.set_appearance(theme.REFINED)
        refined = crosshair.hex_colour(crosshair.STANDARD)
        win.set_appearance(theme.CLASSIC)
        assert crosshair.hex_colour(crosshair.STANDARD) != refined
        assert crosshair.hex_colour("green") == "#2E7D32", "a chosen colour stays"
    finally:
        win.set_appearance(before)


def test_never_in_the_scene(lib):
    """Printing and PDF draw the scene; the crosshair belongs to the view."""
    win = lib["win"]
    view = _view(win)

    def page() -> QImage:
        image = QImage(840, 594, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        with win._scene.printed():
            win._scene.render(painter)
        painter.end()
        return image
    before = page()
    win._crosshair_act.setChecked(True)
    _point(view, QPoint(310, 210))
    assert page() == before


def test_the_strip_button(lib):
    win = lib["win"]
    strip = win._tool_strip

    def buttons():
        return [a for a in strip.actions() if a.text() == "Crosshair"]
    button, = buttons()
    assert button.toolTip() == "Crosshair (C)" and not button.isChecked()
    button.trigger()
    assert win._crosshair_act.isChecked() and button.isChecked(), "pressed while it is on"
    win._crosshair_act.setChecked(False)
    assert not button.isChecked()
    ts.save_items([i for i in ts.saved_items() if i != ts.CROSSHAIR])
    strip.rebuild()
    assert not buttons(), "removed, it stays away"


def test_the_markup_tools_removed_from_a_standard_strip_stay_away(lib):
    ts.save_items([i for i in ts.saved_items() if i != ts.MARKUP])
    assert ts.MARKUP not in ts.saved_items() and ts.CROSSHAIR in ts.saved_items()


def test_a_strip_customized_before_gets_the_button_once(lib):
    from app.utils.settings import app_settings
    qs = app_settings("ToolStrip")
    qs.setValue("items", ["File/Save", ts.DRAWING, ts.MARKUP, "Sheet/Run Design Rule Check"])
    qs.setValue("markup_offered", True)
    qs.setValue("crosshair_offered", False)
    assert ts.saved_items() == ["File/Save", ts.DRAWING, ts.MARKUP, ts.SEPARATOR, ts.CROSSHAIR,
                                "Sheet/Run Design Rule Check"]
    ts.save_items(["File/Save"])
    assert ts.CROSSHAIR not in ts.saved_items()
