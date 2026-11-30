# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Shared test setup: keep the app's preferences (QSettings) in a temporary
folder for the whole run, so tests never read or change the user's own
preferences — e.g. a snap option switched off in the running app.
"""
import os
import tempfile

os.environ["DHELMS_SETTINGS_DIR"] = tempfile.mkdtemp(prefix="dhelms-test-settings-")

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _default_sheet_view_preferences():
    """Every test starts with one sheet area and found items shown in all areas (section 101)."""
    from app.utils.settings import app_settings
    settings = app_settings("MainWindow")
    settings.setValue("sheet_layout", "single")
    settings.setValue("found_in_all_areas", True)
    settings.sync()
    yield


@pytest.fixture(autouse=True)
def _no_mouse_button_left_down():
    """
    A simulated double-click can leave Qt believing the left button is still
    held; the next test's window would then count the user as busy on the
    canvas (Claude Code's edits are refused meanwhile). Let go after each test.
    """
    yield
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QWidget
    app = QApplication.instance()
    if app is None or QApplication.mouseButtons() == Qt.MouseButton.NoButton:
        return
    from PySide6.QtTest import QTest
    widget = QWidget()
    widget.show()
    for button in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
        if QApplication.mouseButtons() & button:
            QTest.mouseRelease(widget, button)
    widget.close()
    widget.deleteLater()
