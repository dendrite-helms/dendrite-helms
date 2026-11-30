#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Builds "Dendrite HELMS.app" and a .dmg to install it from.
#
#     scripts/build_mac_app.sh
#
# Result: dist/Dendrite-HELMS-<version>.dmg  (open it, drag the app to Applications).
# Needs the project's venv with PyInstaller (venv/bin/pip install -r requirements-build.txt),
# or PY=<a python with them> scripts/build_mac_app.sh.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PY:-venv/bin/python}           # the automatic build (§185) passes its own Python
VERSION=$($PY -c "from app.utils.constants import APP_VERSION; print(APP_VERSION)")
APP="dist/Dendrite HELMS.app"
DMG="dist/Dendrite-HELMS-$VERSION.dmg"

[ -f resources/AppIcon.icns ] || QT_QPA_PLATFORM=offscreen $PY scripts/make_app_icon.py

echo "== Building the app (a few minutes)"
$PY -m PyInstaller --noconfirm --clean --log-level WARN \
    --distpath dist --workpath build packaging/DendriteHELMS.spec

# A signature made on this Mac ("ad-hoc"): enough for it to run here.
# Not an Apple Developer ID: on first opening macOS asks once (see README).
codesign --force --deep --sign - "$APP"

echo "== Making the disk image"
STAGE=$(mktemp -d)
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
if [ "${AUTOMATIC_BUILD:-0}" = "1" ]; then                # GitHub's automatic build (§185): say so in the image
    cp packaging/AUTOMATIC-BUILD.txt "$STAGE/READ ME FIRST - AUTOMATIC BUILD.txt"
fi
rm -f "$DMG"
hdiutil create -volname "Dendrite HELMS $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null
rm -rf "$STAGE"

echo "== Done: $DMG ($(du -h "$DMG" | cut -f1))"
