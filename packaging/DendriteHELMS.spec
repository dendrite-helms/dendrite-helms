# SPDX-License-Identifier: AGPL-3.0-or-later
# PyInstaller recipe for Dendrite HELMS: the Mac app (Dendrite HELMS.app, built by
# scripts/build_mac_app.sh — run that on a Mac), and a folder with the program on
# Windows and Linux (the automatic builds, .github/workflows/release-builds.yml, §185).
# ruff: noqa
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(ROOT))
from app.utils.constants import APP_NAME, APP_VERSION  # noqa: E402

datas = [
    (str(ROOT / "seeds" / "components.json"), "seeds"),
    (str(ROOT / "LICENSE"), "."),                       # Help → About → Licence… (§183)
    (str(ROOT / "docs" / "guide"), "docs/guide"),         # the guide window's pages and pictures (§186)
    (str(ROOT / "resources" / "examples"), "resources/examples"),   # Help → Open Example Project
    (str(ROOT / "app" / "windows" / "panels" / "model_view.qml"), "app/windows/panels"),
]
datas += collect_data_files("reportlab")            # its fonts (PDF export)
binaries = []
hiddenimports = collect_submodules("app")            # many parts are imported only when used
hiddenimports += collect_submodules("uvicorn")       # AI access (Claude Code)

# OpenCASCADE (STEP models): one package of many compiled parts sharing libraries.
ocp_datas, ocp_binaries, ocp_hidden = collect_all("OCP")
datas += ocp_datas
binaries += ocp_binaries
hiddenimports += ocp_hidden

a = Analysis(
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "_pytest", "pyright", "ruff", "nodeenv", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Dendrite HELMS",
    console=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    icon=str(ROOT / "resources" / "AppIcon.ico") if sys.platform == "win32" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Dendrite HELMS")

if sys.platform == "darwin":
  app = BUNDLE(
    coll,
    name="Dendrite HELMS.app",
    icon=str(ROOT / "resources" / "AppIcon.icns"),
    bundle_identifier="com.dendritehelms.app",
    version=APP_VERSION,
    info_plist={
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleShortVersionString": APP_VERSION,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "13.0",
        "NSHumanReadableCopyright": "Dendrite HELMS",
        # Double-click a .dhelms file in Finder to open it in Dendrite.
        "CFBundleDocumentTypes": [{
            "CFBundleTypeName": "Dendrite HELMS Project",
            "CFBundleTypeRole": "Editor",
            "LSHandlerRank": "Owner",
            "LSItemContentTypes": ["com.dendritehelms.project"],
            "CFBundleTypeIconFile": "AppIcon.icns",
        }],
        "UTExportedTypeDeclarations": [{
            "UTTypeIdentifier": "com.dendritehelms.project",
            "UTTypeDescription": "Dendrite HELMS Project",
            "UTTypeConformsTo": ["public.data"],
            "UTTypeIconFile": "AppIcon.icns",
            "UTTypeTagSpecification": {"public.filename-extension": ["dhelms"]},
        }],
    },
)
