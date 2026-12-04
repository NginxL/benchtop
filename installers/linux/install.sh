#!/usr/bin/env bash
# Installs Benchtop for this user: ~/.local/opt/benchtop, an app menu entry, and Resolve's Scripts menu entry.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/opt/benchtop"
mkdir -p "$DEST" "$HOME/.local/share/applications" "$HOME/.local/bin"
cp -R "$HERE"/. "$DEST"/
ln -sf "$DEST/Benchtop" "$HOME/.local/bin/benchtop"
sed "s|@DEST@|$DEST|g" "$HERE/benchtop.desktop" > "$HOME/.local/share/applications/benchtop.desktop"
"$DEST/Benchtop" --install-menu >/dev/null
echo "Benchtop installed. Open it from your app menu, or Workspace > Scripts > Benchtop in Resolve."
