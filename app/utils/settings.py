# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — application preferences (window layout, snap options).

app_settings(section) returns the QSettings to use. Normally these are the
user's preferences (macOS: ~/Library/Preferences). When the environment
variable DHELMS_SETTINGS_DIR is set — the test suite does — they are kept in
INI files in that folder instead, so tests neither read nor change the
user's own preferences.
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings

ORGANISATION = "DendriteHELMS"


def app_settings(section: str) -> QSettings:
    folder = os.environ.get("DHELMS_SETTINGS_DIR")
    if folder:
        return QSettings(str(Path(folder) / f"{section}.ini"), QSettings.Format.IniFormat)
    return QSettings(ORGANISATION, section)


def user_name() -> str:
    """This computer's user, as written into "Drawn by" on new sheets (Preferences; "" = not set)."""
    return str(app_settings("User").value("name", "") or "").strip()


def set_user_name(name: str) -> None:
    settings = app_settings("User")
    settings.setValue("name", " ".join(name.split()))
    settings.sync()
