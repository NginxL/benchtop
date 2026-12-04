"""Puts "Benchtop" in Resolve's Workspace > Scripts menu.

The menu entry is a two-line Lua launcher that opens this Benchtop install. Benchtop then connects to
Resolve Studio on its own (Preferences > System > General > External scripting using: Local).
"""
from __future__ import annotations

import os
import platform
import sys

SCRIPT_NAME = "Benchtop.lua"


def scripts_dir() -> str:
    system = platform.system()
    if system == "Darwin":
        return os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility")
    if system == "Windows":
        return os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support",
                            "Fusion", "Scripts", "Utility")
    return os.path.expanduser("~/.local/share/DaVinciResolve/Fusion/Scripts/Utility")


def launch_command() -> str:
    """Shell command that opens this Benchtop install."""
    exe = sys.executable
    system = platform.system()
    if getattr(sys, "frozen", False):
        if system == "Darwin" and ".app/Contents/MacOS" in exe:
            app = exe.split(".app/Contents/MacOS")[0] + ".app"
            return f'open -a "{app}"'
        if system == "Windows":
            return f'start "" "{exe}"'
        return f'"{exe}" >/dev/null 2>&1 &'
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if system == "Windows":
        return f'start "" /D "{root}" "{exe}" -m benchtop'
    return f'cd "{root}" && "{exe}" -m benchtop >/dev/null 2>&1 &'


def lua_source() -> str:
    cmd = launch_command().replace("\\", "\\\\").replace("'", "\\'")
    return (
        "-- Benchtop: opens the Benchtop hub. Installed by Benchtop; remove it from Benchtop's settings.\n"
        f"os.execute('{cmd}')\n"
    )


def status() -> dict:
    path = os.path.join(scripts_dir(), SCRIPT_NAME)
    return {"installed": os.path.exists(path), "path": path}


def install() -> dict:
    d = scripts_dir()
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, SCRIPT_NAME), "w", encoding="utf-8") as f:
        f.write(lua_source())
    return status()


def remove() -> dict:
    path = os.path.join(scripts_dir(), SCRIPT_NAME)
    if os.path.exists(path):
        os.remove(path)
    return status()
