# SPDX-License-Identifier: AGPL-3.0-or-later
"""
§185 — downloads and automatic builds: the workflow builds macOS, Windows and
Linux on a version tag into a draft release; every automatic build is named
and marked as not tested by hand; the packaging recipe makes the Mac app only
on a Mac and gives the Windows program its icon; the README says all of it.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_workflow_builds_three_systems_into_a_draft_release():
    flow = (ROOT / ".github" / "workflows" / "release-builds.yml").read_text(encoding="utf-8")
    for os_name in ("macos-latest", "windows-latest", "ubuntu-22.04"):
        assert os_name in flow
    assert 'tags: ["v*"]' in flow and "--draft" in flow
    assert flow.count("AUTOMATIC-BUILD") >= 3 and "packaging/AUTOMATIC-BUILD.txt" in flow
    assert "AUTOMATIC_BUILD=1" in flow
    assert "AUTOMATIC-BUILD.txt" in (ROOT / "scripts" / "build_mac_app.sh").read_text(encoding="utf-8")


def test_every_automatic_build_warns():
    text = (ROOT / "packaging" / "AUTOMATIC-BUILD.txt").read_text(encoding="utf-8")
    assert "NOT TESTED BY HAND" in text and "WITHOUT ANY WARRANTY" in text
    notes = (ROOT / "packaging" / "RELEASE-NOTES.md").read_text(encoding="utf-8")
    assert "Automatic builds are not tested by hand" in notes
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Automatic builds are not tested by hand" in readme and "### Beyond vehicles" in readme


def test_the_recipe_and_the_windows_icon():
    spec = (ROOT / "packaging" / "DendriteHELMS.spec").read_text(encoding="utf-8")
    assert 'if sys.platform == "darwin":\n  app = BUNDLE(' in spec
    assert 'AppIcon.ico") if sys.platform == "win32"' in spec
    from PIL import Image
    ico = Image.open(ROOT / "resources" / "AppIcon.ico")
    assert ico.format == "ICO" and (256, 256) in ico.info["sizes"]
