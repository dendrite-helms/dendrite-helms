# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Components on logical sheets snap to the snap grid while dragged (their first
pin lands on the grid), and again after rotate / flip. Loading a sheet does
not move anything. Real mouse drags on the viewport, headless.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QTransform
from PySide6.QtTest import QTest

from app.database import instance_queries as iq
from app.database.connection import db
from app.models.project import project

from test_wire_pin_links import _pin, _placement_item, qapp, win  # noqa: F401


def _on_grid(v: float, g: float) -> bool:
    return abs(v / g - round(v / g)) < 1e-6


def _drag_item(win, item, delta_px: QPoint) -> None:
    view = win._canvas
    view.resize(900, 700)
    view.show()
    view.setTransform(QTransform.fromScale(7, 7))   # odd px/mm: drags land off-grid
    grab = item.mapToScene(item.shape().boundingRect().center())
    view.centerOn(grab)
    start = view.mapFromScene(grab)
    vp = view.viewport()
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for k in range(1, 8):
        QTest.mouseMove(vp, start + QPoint(delta_px.x() * k // 7, delta_px.y() * k // 7))
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       start + delta_px)


def _first_pin(win, inst):
    pins = sorted((h for h in win._scene.pin_hits() if h.instance_id == inst),
                  key=lambda h: h.pin_number)
    return pins[0]


def test_drag_snaps_first_pin_to_grid(win):
    item = _placement_item(win, win.ids["X1"])
    start = QPointF(item.pos())
    _drag_item(win, item, QPoint(93, 51))           # 13.3 mm, 7.3 mm at 7 px/mm
    assert item.pos() != start
    pin = _first_pin(win, win.ids["X1"])
    g = win._scene.snap_grid_mm
    assert _on_grid(pin.x, g) and _on_grid(pin.y, g)
    saved = db.fetchone("SELECT x_mm, y_mm FROM placements WHERE id = ?", (item.placement_id,))
    assert (saved["x_mm"], saved["y_mm"]) == (item.pos().x(), item.pos().y()), "snapped position saved"


def test_drag_follows_a_coarser_sheet_grid(win):
    project.set_sheet_grid(win.ids["sheet"], 2.0, 2.0)
    win._apply_grid()
    item = _placement_item(win, win.ids["X2"])
    _drag_item(win, item, QPoint(-61, 38))
    pin = _first_pin(win, win.ids["X2"])
    assert _on_grid(pin.x, 2.0) and _on_grid(pin.y, 2.0)


def test_rotate_keeps_pins_on_grid_and_saves_position(win):
    # On a 2 mm grid, rotating a connector about its centre puts its pins
    # 1 mm off the grid (on 0.5 mm it happens to stay on).
    project.set_sheet_grid(win.ids["sheet"], 2.0, 2.0)
    win._apply_grid()
    item = _placement_item(win, win.ids["X1"])
    item.setPos(QPointF(20.0, 40.0))
    item.setSelected(True)
    win._scene.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_R,
                                       Qt.KeyboardModifier.NoModifier))
    assert item.placement_data.rotation == 90.0
    g = win._scene.snap_grid_mm
    for h in win._scene.pin_hits():
        if h.instance_id == win.ids["X1"]:
            assert _on_grid(h.x, g) and _on_grid(h.y, g)
    saved = db.fetchone("SELECT x_mm, y_mm FROM placements WHERE id = ?", (item.placement_id,))
    assert (saved["x_mm"], saved["y_mm"]) == (item.pos().x(), item.pos().y())


def test_loading_does_not_move_off_grid_placements(win):
    pl = iq.get_placements_for_instance(win.ids["X1"])[0]
    iq.update_placement_position(pl.id, 20.37, 40.11)   # e.g. saved before snapping existed
    win._open_sheet(win.ids["sheet"])
    item = _placement_item(win, win.ids["X1"])
    assert (round(item.pos().x(), 2), round(item.pos().y(), 2)) == (20.37, 40.11)
