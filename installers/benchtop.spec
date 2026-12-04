# PyInstaller spec for Benchtop. Run from the repo root:  pyinstaller installers/benchtop.spec --noconfirm
# Put ffmpeg and ffprobe in build/ffmpeg/ first (the build scripts do this).
import os
import sys
from PyInstaller.utils.hooks import collect_all

root = os.path.abspath(".")
datas = [(os.path.join(root, "benchtop", "ui"), os.path.join("benchtop", "ui")),
         (os.path.join(root, "benchtop", "color", "rules.toml"), os.path.join("benchtop", "color")),
         (os.path.join(root, "benchtop", "demo_assets"), os.path.join("benchtop", "demo_assets"))]
if os.path.isdir(os.path.join(root, "benchtop", "color", "templates")):
    datas.append((os.path.join(root, "benchtop", "color", "templates"), os.path.join("benchtop", "color", "templates")))
binaries = []
hidden = []
for tool in ("ffmpeg", "ffprobe"):
    exe = tool + (".exe" if sys.platform == "win32" else "")
    p = os.path.join(root, "build", "ffmpeg", exe)
    if os.path.exists(p):
        binaries.append((p, "bin"))
for pkg in ("faster_whisper", "ctranslate2", "tokenizers", "webview"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hidden += h
    except Exception:
        pass

icon = os.path.join(root, "installers", "icons", "Benchtop.icns" if sys.platform == "darwin" else "Benchtop.ico")

a = Analysis([os.path.join(root, "installers", "benchtop_entry.py")], pathex=[root], binaries=binaries, datas=datas,
             hiddenimports=hidden, excludes=["tkinter", "matplotlib", "pytest"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Benchtop", console=False, icon=icon,
          codesign_identity=os.environ.get("SIGN_ID") or None,
          entitlements_file=os.path.join(root, "installers", "macos", "entitlements.plist") if sys.platform == "darwin" else None)
coll = COLLECT(exe, a.binaries, a.datas, name="Benchtop")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Benchtop.app", icon=icon, bundle_identifier="com.cinegach.benchtop",
                 info_plist={"CFBundleShortVersionString": __import__("benchtop").__version__,
                             "CFBundleDisplayName": "Benchtop", "NSHighResolutionCapable": True,
                             "LSMinimumSystemVersion": "11.0"})
