#!/usr/bin/env bash
# Build Benchtop.app, sign it with your Developer ID, notarize it, and wrap it in a DMG.
#
# One-time setup on your Mac:
#   1. Xcode command line tools:            xcode-select --install
#   2. Your "Developer ID Application" certificate in Keychain (Xcode > Settings > Accounts > Manage Certificates)
#   3. A notary profile (app-specific password from appleid.apple.com):
#        xcrun notarytool store-credentials benchtop-notary --apple-id YOU@EMAIL --team-id TEAMID --password APP-SPECIFIC-PW
#
# Then:
#   SIGN_ID="Developer ID Application: Your Name (TEAMID)" ./installers/macos/build.sh
#
# Leave SIGN_ID empty for an unsigned local test build.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
ARCH="$(uname -m)"                         # arm64 or x86_64
FF_ARCH=$([ "$ARCH" = "arm64" ] && echo arm64 || echo amd64)
NOTARY_PROFILE="${NOTARY_PROFILE:-benchtop-notary}"
VERSION="$(python3 -c 'import benchtop; print(benchtop.__version__)')"
DMG="dist/Benchtop-${VERSION}-mac-${ARCH}.dmg"

echo "==> Python environment"
python3 -m venv .build-venv
source .build-venv/bin/activate
pip install -q -U pip pyinstaller "pywebview>=5" "faster-whisper>=1.0"

echo "==> ffmpeg ($FF_ARCH)"
mkdir -p build/ffmpeg
for tool in ffmpeg ffprobe; do
  if [ ! -x "build/ffmpeg/$tool" ]; then
    curl -fsSL -o "build/ffmpeg/$tool.zip" "https://ffmpeg.martin-riedl.de/redirect/latest/macos/${FF_ARCH}/release/${tool}.zip"
    unzip -o -q "build/ffmpeg/$tool.zip" -d build/ffmpeg
    chmod +x "build/ffmpeg/$tool"
  fi
done
if [ -n "${SIGN_ID:-}" ]; then
  codesign --force --options runtime --timestamp --sign "$SIGN_ID" build/ffmpeg/ffmpeg build/ffmpeg/ffprobe
fi

echo "==> Build Benchtop.app"
rm -rf build/Benchtop dist/Benchtop dist/Benchtop.app
pyinstaller installers/benchtop.spec --noconfirm --distpath dist --workpath build/pyi

if [ -n "${SIGN_ID:-}" ]; then
  echo "==> Sign"
  codesign --force --deep --options runtime --timestamp \
    --entitlements installers/macos/entitlements.plist --sign "$SIGN_ID" dist/Benchtop.app
  codesign --verify --deep --strict --verbose=2 dist/Benchtop.app
fi

echo "==> DMG"
STAGE="build/dmg"
rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
cp -R dist/Benchtop.app "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Benchtop" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null

if [ -n "${SIGN_ID:-}" ]; then
  codesign --force --timestamp --sign "$SIGN_ID" "$DMG"
  echo "==> Notarize (a few minutes)"
  xcrun notarytool submit "$DMG" --keychain-profile "$NOTARY_PROFILE" --wait
  xcrun stapler staple "$DMG"
  spctl --assess --type open --context context:primary-signature -v "$DMG"
fi

echo "==> Done: $DMG"
