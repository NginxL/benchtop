"""Starts Benchtop: the server, then a window.

Window: a native web view (pywebview) when available, otherwise Chrome/Edge/Brave in app mode,
otherwise the default browser. A second launch focuses the running one.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from typing import Any, Optional

from . import APP_NAME, __version__, integration, media
from .server import Hub, serve
from .session import Session

WIDTH, HEIGHT = 1320, 860


def _lockfile() -> str:
    return os.path.join(media.data_dir(), "hub.json")


def _focus_existing() -> bool:
    try:
        with open(_lockfile(), "r", encoding="utf-8") as f:
            info = json.load(f)
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/focus", data=b"{}", method="POST",
                                     headers={"X-Benchtop-Token": info["token"], "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=1.5)
        return True
    except Exception:  # noqa: BLE001
        return False


def _app_browser() -> Optional[str]:
    system = platform.system()
    if system == "Darwin":
        for app in ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium", "Arc"):
            path = f"/Applications/{app}.app/Contents/MacOS/{app}"
            if os.path.exists(path):
                return path
    elif system == "Windows":
        for base in (os.environ.get("PROGRAMFILES(X86)", ""), os.environ.get("PROGRAMFILES", ""), os.environ.get("LOCALAPPDATA", "")):
            for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                        r"BraveSoftware\Brave-Browser\Application\brave.exe"):
                path = os.path.join(base, rel)
                if base and os.path.exists(path):
                    return path
    else:
        for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
            path = shutil.which(name)
            if path:
                return path
    return None


def open_window(url: str, hub: Hub, use_webview: bool = True) -> None:
    if use_webview:
        try:
            import webview  # pywebview
            from . import dialogs
            win = webview.create_window(APP_NAME, url, width=WIDTH, height=HEIGHT, min_size=(1040, 700),
                                        background_color="#07080C", text_select=True)
            dialogs.set_window(win)
            hub.on_focus = lambda: (win.restore(), win.show())
            webview.start(debug=bool(os.environ.get("BENCHTOP_DEBUG")))
            return
        except Exception:  # noqa: BLE001 - no GUI toolkit: fall back to a browser window
            pass
    browser = _app_browser()
    profile = os.path.join(media.data_dir(), "window-profile")
    if browser:
        subprocess.Popen([browser, f"--app={url}", f"--window-size={WIDTH},{HEIGHT}", f"--user-data-dir={profile}",
                          "--no-first-run", "--no-default-browser-check"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(url)
    hub.on_focus = lambda: (subprocess.Popen([browser, f"--app={url}", f"--user-data-dir={profile}"]) if browser else webbrowser.open(url))
    # Browser windows can't tell us they closed; the page pings, so stop when the pings stop.
    hub.last_ping = time.time() + 30
    while time.time() - hub.last_ping < 45:
        time.sleep(2)


def main(argv: Optional[list] = None, injected: Any = None) -> int:
    ap = argparse.ArgumentParser(prog="benchtop", description="Benchtop: a free toolkit for DaVinci Resolve")
    ap.add_argument("--demo", action="store_true", help="run on a built-in sample project (no Resolve needed)")
    ap.add_argument("--browser", action="store_true", help="use a browser window instead of the native one")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--serve-only", action="store_true", help="start the server and print the URL")
    ap.add_argument("--install-menu", action="store_true", help="add Benchtop to Resolve's Workspace > Scripts menu")
    ap.add_argument("--version", action="version", version=f"Benchtop {__version__}")
    args = ap.parse_args(argv)

    if args.install_menu:
        print(integration.install()["path"])
        return 0
    if not args.serve_only and not args.demo and _focus_existing():
        return 0

    session = Session(injected=injected, demo=args.demo)
    hub = Hub(session)
    httpd = serve(hub, args.port)
    port = httpd.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    if not args.demo:
        with open(_lockfile(), "w", encoding="utf-8") as f:
            json.dump({"port": port, "token": hub.token, "pid": os.getpid()}, f)
        try:  # first run: offer Benchtop in Resolve's Scripts menu
            if not integration.status()["installed"]:
                integration.install()
        except OSError:
            pass
    if args.serve_only:
        print(url, flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0
    try:
        open_window(url, hub, use_webview=not args.browser and injected is None)
    finally:
        httpd.shutdown()
        try:
            if not args.demo:
                os.remove(_lockfile())
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
