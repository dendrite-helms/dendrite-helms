# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§183 — publishing under the AGPLv3: Help → About Dendrite HELMS (name,
version, copyright, licence notice, source address, Licence… with the full
text), the LICENSE file, and the licence line at the top of every source file.
"""
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QPlainTextEdit

from app.windows.dialogs import about_dialog as ad
from test_device_parts import lib, qapp  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parent.parent


def test_the_about_window(lib):
    win = lib["win"]
    act = win._about_act
    assert act.menuRole() == QAction.MenuRole.AboutRole, "on the Mac: in the app menu"
    dlg = ad.AboutDialog(win)
    text = " ".join(lab.text() for lab in dlg.findChildren(QLabel))
    from app.database.migrations import SCHEMA_VERSION
    from app.utils.constants import APP_VERSION
    assert f"Version {APP_VERSION} · file version {SCHEMA_VERSION}" in text
    assert "Copyright © 2026 Dendrite HELMS contributors" in text
    assert "GNU Affero General Public License" in text and "WITHOUT ANY WARRANTY" in text
    assert "https://github.com/dendrite-helms/dendrite-helms" in text
    shown = []
    with patch.object(ad.LicenceDialog, "exec", lambda self: shown.append(self) or 0):
        dlg.licence_button.click()
    assert shown and "GNU AFFERO GENERAL PUBLIC LICENSE" in shown[0].findChildren(QPlainTextEdit)[0].toPlainText()


def test_without_the_file_the_web_page_opens(lib, monkeypatch):
    monkeypatch.setattr(ad, "licence_file", lambda: None)
    opened = []
    monkeypatch.setattr(ad.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    ad.AboutDialog(lib["win"]).show_licence()
    assert opened == [ad.LICENCE_URL]


def test_the_licence_file_and_every_source_file_says_so():
    assert ad.licence_file() == ROOT / "LICENSE"
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").lstrip().startswith("GNU AFFERO GENERAL PUBLIC LICENSE")
    files = subprocess.run(["git", "ls-files", "app", "tests", "scripts", "packaging"], cwd=ROOT,
                           capture_output=True, text=True).stdout.split("\n")
    missing = [f for f in files if f.endswith((".py", ".sh", ".spec", ".qml"))
               and "SPDX-License-Identifier: AGPL-3.0-or-later" not in (ROOT / f).read_text(encoding="utf-8")[:300]]
    assert missing == [], "a source file without its licence line"
