"""Which Resolve Benchtop is working with, and how.

studio  Resolve Studio is running with external scripting on. Tools read and change it live.
free    No scripting available (Resolve Free 21.1+, or Studio with external scripting off).
        Tools take a timeline file you export and give you one to import.
demo    A built-in stand-in project on sample media, for trying Benchtop and for development.
"""
from __future__ import annotations

import os
import platform
import subprocess
import threading
from typing import Any, Optional

from . import __version__, media
from .resolve_bridge import Live, connect, resolve_installed
from .timeline import Timeline, read_timeline_file


def resolve_running() -> bool:
    try:
        if platform.system() == "Windows":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe"], capture_output=True, text=True,
                                 creationflags=0x08000000).stdout
            return "Resolve.exe" in out
        out = subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, text=True).stdout
        return bool(out.strip())
    except Exception:  # noqa: BLE001
        return False


class Session:
    def __init__(self, injected: Any = None, demo: bool = False):
        self.injected = injected
        self.demo = demo
        self.live: Optional[Live] = None
        self._lock = threading.Lock()
        self.refresh()

    def refresh(self) -> None:
        with self._lock:
            if self.demo:
                from .demo import demo_live
                self.live = demo_live()
                return
            if self.live and self.live.alive():
                return
            r = connect(self.injected)
            self.live = Live(r) if r is not None else None
            if self.live and not self.live.alive():
                self.live = None

    @property
    def mode(self) -> str:
        if self.demo:
            return "demo"
        return "studio" if self.live else "free"

    def status(self) -> dict:
        if not self.demo and self.live and not self.live.alive():
            self.live = None
        out = {
            "version": __version__,
            "mode": self.mode,
            "ffmpeg": media.have_ffmpeg(),
            "platform": platform.system(),
        }
        if self.live:
            out["product"] = self.live.product()
            try:
                out.update(self.live.summary())
            except Exception as e:  # noqa: BLE001
                out["warning"] = str(e)
        else:
            running = resolve_running()
            out["resolveInstalled"] = resolve_installed()
            out["resolveRunning"] = running
            # Running but not reachable: Free, or Studio with external scripting off.
            out["hint"] = "external-scripting" if running else ("start-resolve" if resolve_installed() else "")
        try:
            from .tools import fillers
            out["fillerEngine"] = fillers.status()
        except Exception:  # noqa: BLE001
            out["fillerEngine"] = {"available": False}
        return out

    def timeline(self, params: dict) -> Timeline:
        """The timeline a tool should work on: live, or the file the user picked."""
        f = (params or {}).get("timelineFile")
        if self.live and not f:
            return self.live.read_timeline()
        if not f:
            raise ValueError("Pick a timeline file. In Resolve: File > Export > Timeline > FCPXML.")
        if not os.path.exists(f):
            raise FileNotFoundError(f"Can't find {f}")
        return read_timeline_file(f)
