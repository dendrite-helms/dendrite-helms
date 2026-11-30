# SPDX-License-Identifier: AGPL-3.0-or-later
"""
The company logo for exports (design log §105): chosen as PNG, JPEG or SVG,
stored in the project as PNG (project setting company_logo_png, base64), so
it travels with the project file.
"""

from __future__ import annotations

import base64
from pathlib import Path

LOGO_HEIGHT_PX = 160        # stored size: sharp in print at the 10–13 mm it is shown


def logo_png_from_file(path: Path) -> bytes:
    """A logo file as PNG bytes, scaled to LOGO_HEIGHT_PX high. Raises ValueError if unreadable."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
    from PySide6.QtGui import QImage, QPainter
    if path.suffix.lower() == ".svg":
        from PySide6.QtSvg import QSvgRenderer
        renderer = QSvgRenderer(str(path))
        if not renderer.isValid():
            raise ValueError(f"{path.name}: not a readable SVG file.")
        size = renderer.defaultSize()
        if size.isEmpty():
            size = QSize(LOGO_HEIGHT_PX, LOGO_HEIGHT_PX)
        image = QImage(max(1, round(size.width() * LOGO_HEIGHT_PX / size.height())), LOGO_HEIGHT_PX,
                       QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        renderer.render(painter)
        painter.end()
    else:
        image = QImage(str(path))
        if image.isNull():
            raise ValueError(f"{path.name}: not a readable image (PNG, JPEG or SVG).")
        if image.height() > LOGO_HEIGHT_PX:
            image = image.scaledToHeight(LOGO_HEIGHT_PX, Qt.TransformationMode.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")  # type: ignore[call-overload]  # PySide6 wants str here at run time
    buffer.close()
    return bytes(data.data())


def encode(png: bytes) -> str:
    return base64.b64encode(png).decode("ascii")


def decode(text: str) -> bytes | None:
    try:
        return base64.b64decode(text) if text else None
    except ValueError:
        return None
