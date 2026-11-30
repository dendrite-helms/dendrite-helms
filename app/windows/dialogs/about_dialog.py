# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — Help → About Dendrite HELMS (design log §183).

The program's name, version and file version, the copyright line, the
licence notice the AGPL asks an interactive program to show (free software,
no warranty, where the licence and the source are), and the programs it is
built on. Licence… shows the full text (LICENSE, shipped beside the program
and in the Mac app); without the file, the licence's web page opens.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from app.utils.constants import APP_NAME, APP_SUBTITLE, APP_VERSION

COPYRIGHT = "Copyright © 2026 Dendrite HELMS contributors"
SOURCE_URL = "https://github.com/dendrite-helms/dendrite-helms"
LICENCE_URL = "https://www.gnu.org/licenses/agpl-3.0.html"
NOTICE = (
    "This program is free software: you can redistribute it and/or modify it under the terms of the "
    "GNU Affero General Public License as published by the Free Software Foundation, either version 3 "
    "of the License, or (at your option) any later version.\n\n"
    "This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without "
    "even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU "
    "Affero General Public License for more details."
)
BUILT_ON = ("Built with Qt for Python (PySide6, LGPLv3), OpenCASCADE (LGPL 2.1), ezdxf, openpyxl, ReportLab, "
            "pypdf and the MCP package — each under its own licence.")


def licence_file() -> Path | None:
    """LICENSE beside the program (the source folder, or the Mac app's resources)."""
    import app
    path = Path(app.__file__).resolve().parent.parent / "LICENSE"
    return path if path.is_file() else None


def app_icon() -> QIcon:
    """The window icon if one is set, else the app's own icon file (source folder or Mac app)."""
    import sys
    icon = QApplication.windowIcon()
    if not icon.isNull():
        return icon
    import app
    for path in (Path(app.__file__).resolve().parent.parent / "resources" / "AppIcon.icns",
                 Path(sys.executable).resolve().parent.parent / "Resources" / "AppIcon.icns"):
        if path.is_file():
            found = QIcon(str(path))
            if not found.isNull() and found.availableSizes():
                return found
    return QIcon()


class LicenceDialog(QDialog):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("GNU Affero General Public License")
        self.resize(720, 680)
        lay = QVBoxLayout(self)
        view = QPlainTextEdit(text)
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)     # the text has its own line breaks
        view.setFont(QFont("Menlo", 11))
        lay.addWidget(view)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME}")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        icon = app_icon()
        if not icon.isNull():
            pic = QLabel()
            pic.setPixmap(icon.pixmap(72, 72))
            pic.setAlignment(Qt.AlignmentFlag.AlignTop)
            top.addWidget(pic)
        from app.database.migrations import SCHEMA_VERSION
        head = QLabel(f"<b style='font-size:18px'>{APP_NAME}</b><br>{APP_SUBTITLE}<br>"
                      f"Version {APP_VERSION} · file version {SCHEMA_VERSION}<br>{COPYRIGHT}")
        head.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        top.addWidget(head, 1)
        lay.addLayout(top)
        notice = QLabel(NOTICE)
        notice.setWordWrap(True)
        lay.addWidget(notice)
        source = QLabel(f"Source code: <a href='{SOURCE_URL}'>{SOURCE_URL}</a>")
        source.setOpenExternalLinks(True)
        lay.addWidget(source)
        built = QLabel(BUILT_ON)
        built.setWordWrap(True)
        built.setStyleSheet("color: palette(placeholder-text);")
        lay.addWidget(built)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.licence_button = QPushButton("Licence…")
        buttons.addButton(self.licence_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.licence_button.clicked.connect(self.show_licence)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def show_licence(self) -> None:
        path = licence_file()
        if path is None:
            QDesktopServices.openUrl(QUrl(LICENCE_URL))
            return
        LicenceDialog(path.read_text(encoding="utf-8"), self).exec()
