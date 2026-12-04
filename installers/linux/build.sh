#!/usr/bin/env bash
# Build Benchtop for Linux: dist/Benchtop-<version>-linux-x86_64.tar.gz with an installer inside.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
python3 -m venv .build-venv
source .build-venv/bin/activate
pip install -q -U pip pyinstaller "faster-whisper>=1.0"

mkdir -p build/ffmpeg
if [ ! -x build/ffmpeg/ffmpeg ]; then
  curl -fsSL -o build/ffmpeg/ff.tar.xz \
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz"
  tar -xJf build/ffmpeg/ff.tar.xz -C build/ffmpeg --strip-components=2 --wildcards "*/bin/ffmpeg" "*/bin/ffprobe"
fi

pyinstaller installers/benchtop.spec --noconfirm --distpath dist --workpath build/pyi
VERSION="$(python -c 'import benchtop; print(benchtop.__version__)')"
cp installers/linux/install.sh installers/linux/benchtop.desktop installers/icons/icon-256.png dist/Benchtop/
tar -czf "dist/Benchtop-${VERSION}-linux-x86_64.tar.gz" -C dist Benchtop
echo "Done: dist/Benchtop-${VERSION}-linux-x86_64.tar.gz"
