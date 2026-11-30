# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — the 3D Model panel (Phase 11e, design log §163).

Under Properties: the 3D display model of the selected item's part (made
from its STEP file at import), turned by dragging, zoomed with the mouse
wheel; Fit, and a button per named view (Top, Pin side …) that looks at the
model from that side. Empty when the item's part has no model, and for
anything that is not an item. Drawn by Qt Quick 3D (installed with PySide6).
"""

from __future__ import annotations

import math
from array import array
from pathlib import Path

from PySide6.QtCore import QByteArray, QObject, QUrl, Qt
from PySide6.QtGui import QQuaternion, QVector3D
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick3D import QQuick3DGeometry
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from app.cad import view_geometry as vg

FOV_DEG = 30.0

_QML_FILE = Path(__file__).with_name("model_view.qml")


class ModelGeometry(QQuick3DGeometry):
    """A part's mesh: positions and normals, centred on the origin."""

    def set_mesh(self, vertices: array, triangles: array) -> float:
        """Load a mesh; returns its radius (for Fit)."""
        self.clear()
        n = len(vertices) // 3
        if n == 0 or not triangles:
            self.update()
            return 1.0
        xs, ys, zs = vertices[0::3], vertices[1::3], vertices[2::3]
        cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
        pos = [(vertices[3 * i] - cx, vertices[3 * i + 1] - cy, vertices[3 * i + 2] - cz) for i in range(n)]
        normals = [[0.0, 0.0, 0.0] for _ in range(n)]
        for t in range(0, len(triangles) - 2, 3):
            a, b, c = triangles[t], triangles[t + 1], triangles[t + 2]
            ax, ay, az = pos[a]
            ux, uy, uz = pos[b][0] - ax, pos[b][1] - ay, pos[b][2] - az
            vx, vy, vz = pos[c][0] - ax, pos[c][1] - ay, pos[c][2] - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            for k in (a, b, c):
                normals[k][0] += nx
                normals[k][1] += ny
                normals[k][2] += nz
        data = array("f")
        radius = 0.0
        for i in range(n):
            x, y, z = pos[i]
            nx, ny, nz = normals[i]
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            data.extend((x, y, z, nx / length, ny / length, nz / length))
            radius = max(radius, math.sqrt(x * x + y * y + z * z))
        self.setVertexData(QByteArray(data.tobytes()))
        self.setStride(6 * 4)
        self.setIndexData(QByteArray(array("I", triangles).tobytes()))
        self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
        self.addAttribute(QQuick3DGeometry.Attribute.Semantic.PositionSemantic, 0,
                          QQuick3DGeometry.Attribute.ComponentType.F32Type)
        self.addAttribute(QQuick3DGeometry.Attribute.Semantic.NormalSemantic, 3 * 4,
                          QQuick3DGeometry.Attribute.ComponentType.F32Type)
        self.addAttribute(QQuick3DGeometry.Attribute.Semantic.IndexSemantic, 0,
                          QQuick3DGeometry.Attribute.ComponentType.U32Type)
        self.setBounds(QVector3D(-radius, -radius, -radius), QVector3D(radius, radius, radius))
        self.update()
        return radius or 1.0


_REGISTERED = False


def _register() -> None:
    global _REGISTERED
    if not _REGISTERED:
        qmlRegisterType(ModelGeometry, "Dendrite.Models", 1, 0, "ModelGeometry")  # type: ignore[call-overload]
        _REGISTERED = True


def look_rotation(look: vg.Vec3, up: vg.Vec3) -> QQuaternion:
    """The turn that puts the camera (looking down its −Z, up +Y) on the `look` side, `up` up."""
    right = vg.right_of(look, up)
    return QQuaternion.fromAxes(QVector3D(*right), QVector3D(*up), QVector3D(*look))


class ModelPanel(QWidget):
    """The 3D Model panel: show_component(id) or show_instance(id); empty otherwise."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._component_id: int | None = None
        self._radius = 1.0
        self._views: list = []
        self._quick: QQuickWidget | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self._stack = QStackedWidget()
        self._empty = QLabel("Select a connector or device to see its 3D model.")
        self._empty.setWordWrap(True)
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setStyleSheet("color: grey; font-style: italic;")
        self._stack.addWidget(self._empty)
        self._host = QWidget()
        hl = QVBoxLayout(self._host)
        hl.setContentsMargins(0, 0, 0, 0)
        self._title = QLabel("")
        self._title.setStyleSheet("color: grey;")
        hl.addWidget(self._title)
        self._view_area = QVBoxLayout()
        hl.addLayout(self._view_area, 1)
        self._buttons = QHBoxLayout()
        hl.addLayout(self._buttons)
        self._stack.addWidget(self._host)
        lay.addWidget(self._stack)

    # ── Showing ─────────────────────────────────────────────────────────────

    def _ensure_quick(self) -> QQuickWidget:
        if self._quick is None:
            _register()
            quick = QQuickWidget()
            quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
            quick.setMinimumHeight(160)
            quick.setSource(QUrl.fromLocalFile(str(_QML_FILE)))
            if quick.status() == QQuickWidget.Status.Error or quick.rootObject() is None:
                errors = "; ".join(e.toString() for e in quick.errors())
                quick.deleteLater()
                raise RuntimeError(errors or "Qt Quick 3D is not available")
            self._quick = quick
            self._view_area.addWidget(quick, 1)
        return self._quick

    def _find(self, name: str):
        quick = self._ensure_quick()
        root = quick.rootObject()
        return root.findChild(QObject, name) if root is not None else None

    def show_instance(self, instance_id: int | None) -> None:
        from app.database.connection import db
        if not instance_id or not db.is_open:
            self.show_component(None)
            return
        r = db.fetchone("SELECT component_id FROM component_instances WHERE id = ?", (instance_id,))
        self.show_component(r["component_id"] if r else None)

    def show_component(self, component_id: int | None, force: bool = False) -> None:
        from app.database import part_views as pv
        from app.database.connection import db
        if component_id == self._component_id and not force:
            return
        self._component_id = component_id
        if not component_id or not db.is_open:
            self._empty.setText("Select a connector or device to see its 3D model.")
            self._stack.setCurrentIndex(0)
            return
        model = pv.model(component_id)
        r = db.fetchone("SELECT name FROM components WHERE id = ?", (component_id,))
        name = r["name"] if r else ""
        if model is None:
            self._empty.setText(f"{name}: no 3D model — import a STEP file on the part's Views tab "
                                "(Library).")
            self._stack.setCurrentIndex(0)
            return
        try:
            geom = self._find("geometry")
        except RuntimeError as exc:                       # no 3D on this computer: say so, do not fail
            self._empty.setText(f"The 3D model cannot be shown here ({exc}).")
            self._stack.setCurrentIndex(0)
            return
        if not isinstance(geom, ModelGeometry):
            self._empty.setText("The 3D model cannot be shown here.")
            self._stack.setCurrentIndex(0)
            return
        self._radius = geom.set_mesh(model.vertices, model.triangles)
        self._title.setText(f"{name} — drag to turn, wheel to zoom")
        self._views = pv.views(component_id)
        self._fill_buttons()
        self._stack.setCurrentIndex(1)
        self.look_from(*self.first_view())

    def first_view(self) -> tuple[vg.Vec3, vg.Vec3]:
        """
        A three-quarter view from above the top view, tipped towards its lower
        and right edges, so the part's shape reads at once; without a top view
        one from a corner.
        """
        top = next((v for v in self._views if v.name == vg.TOP and v.look and v.up), None)
        if top is None:
            return (1.0, -1.0, 1.0), (0.0, 0.0, 1.0)
        look, up = top.look, top.up
        right = vg.right_of(look, up)
        tipped = tuple(look[i] - 0.7 * up[i] + 0.45 * right[i] for i in range(3))
        return tipped, up   # type: ignore[return-value]

    def refresh(self) -> None:
        self.show_component(self._component_id, force=True)

    def _fill_buttons(self) -> None:
        while self._buttons.count():
            item = self._buttons.takeAt(0)
            w = item.widget() if item is not None else None
            if w is not None:
                w.deleteLater()
        for v in self._views:
            if not (v.look and v.up):
                continue
            b = QPushButton(v.label)
            b.clicked.connect(lambda _=False, look=v.look, up=v.up: self.look_from(look, up))
            self._buttons.addWidget(b)
        self._buttons.addStretch()
        fit = QPushButton("Fit")
        fit.clicked.connect(self.fit)
        self._buttons.addWidget(fit)

    def look_from(self, look: vg.Vec3, up: vg.Vec3) -> None:
        length = math.sqrt(sum(c * c for c in look)) or 1.0
        look = (look[0] / length, look[1] / length, look[2] / length)
        if abs(vg.dot(look, up)) > 0.99:              # up along the look: any other up will do
            up = (0.0, 1.0, 0.0) if abs(look[1]) < 0.9 else (0.0, 0.0, 1.0)
        # make up perpendicular to look
        d = vg.dot(up, look)
        up = (up[0] - d * look[0], up[1] - d * look[1], up[2] - d * look[2])
        ul = math.sqrt(sum(c * c for c in up)) or 1.0
        up = (up[0] / ul, up[1] / ul, up[2] / ul)
        origin = self._find("origin")
        if origin is not None:
            origin.setProperty("rotation", look_rotation(look, up))
        self.fit()

    def fit(self) -> None:
        camera = self._find("camera")
        if camera is not None:
            distance = self._radius / math.tan(math.radians(FOV_DEG / 2)) * 1.15
            camera.setProperty("position", QVector3D(0, 0, distance))
