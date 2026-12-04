"""Native open/save/folder dialogs and "show in Finder", without a GUI toolkit.

The hub runs in a web view, which can't hand back real file paths, so the server asks the OS.
"""
from __future__ import annotations

import os
import platform
import subprocess
from typing import List, Optional

_window = None  # set by app.py when running in a pywebview window


def set_window(win) -> None:
    global _window
    _window = win


def pick(kind: str = "file", title: str = "Choose", types: Optional[List[str]] = None, start: str = "") -> Optional[str]:
    types = [t.lstrip(".").lower() for t in (types or [])]
    if _window is not None:
        try:
            import webview
            mode = {"folder": webview.FOLDER_DIALOG, "save": webview.SAVE_DIALOG}.get(kind, webview.OPEN_DIALOG)
            ft = (f"Files ({';'.join('*.' + t for t in types)})",) if types else ()
            res = _window.create_file_dialog(mode, directory=start or "", file_types=ft)
            if not res:
                return None
            return res if isinstance(res, str) else res[0]
        except Exception:  # noqa: BLE001 - fall through to the OS dialog
            pass
    system = platform.system()
    try:
        if system == "Darwin":
            return _mac(kind, title, types)
        if system == "Windows":
            return _windows(kind, title, types)
        return _linux(kind, title, types)
    except Exception:  # noqa: BLE001
        return None


def _mac(kind: str, title: str, types: List[str]) -> Optional[str]:
    title = title.replace('"', "'")
    if kind == "folder":
        script = f'POSIX path of (choose folder with prompt "{title}")'
    elif kind == "save":
        script = f'POSIX path of (choose file name with prompt "{title}")'
    else:
        of = (" of type {" + ",".join(f'"{t}"' for t in types) + "}") if types else ""
        script = f'POSIX path of (choose file with prompt "{title}"{of})'
    res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    out = res.stdout.strip()
    return out.rstrip("/") if (out and kind == "folder") else (out or None)


def _windows(kind: str, title: str, types: List[str]) -> Optional[str]:
    if kind == "folder":
        ps = ("Add-Type -AssemblyName System.Windows.Forms;"
              "$d=New-Object System.Windows.Forms.FolderBrowserDialog;"
              f"$d.Description='{title}';"
              "if($d.ShowDialog() -eq 'OK'){$d.SelectedPath}")
    else:
        flt = "|".join(f"{t.upper()}|*.{t}" for t in types) or "All files|*.*"
        cls = "SaveFileDialog" if kind == "save" else "OpenFileDialog"
        ps = ("Add-Type -AssemblyName System.Windows.Forms;"
              f"$d=New-Object System.Windows.Forms.{cls};$d.Title='{title}';$d.Filter='{flt}';"
              "if($d.ShowDialog() -eq 'OK'){$d.FileName}")
    res = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True, text=True,
                         creationflags=0x08000000)
    return res.stdout.strip() or None


def _linux(kind: str, title: str, types: List[str]) -> Optional[str]:
    for tool in ("zenity", "kdialog"):
        if subprocess.run(["which", tool], capture_output=True).returncode != 0:
            continue
        if tool == "zenity":
            cmd = ["zenity", "--file-selection", f"--title={title}"]
            if kind == "folder":
                cmd.append("--directory")
            elif kind == "save":
                cmd.append("--save")
            elif types:
                cmd.append("--file-filter=" + " ".join(f"*.{t}" for t in types))
        else:
            cmd = ["kdialog", "--getexistingdirectory" if kind == "folder" else
                   ("--getsavefilename" if kind == "save" else "--getopenfilename"), os.path.expanduser("~")]
        res = subprocess.run(cmd, capture_output=True, text=True)
        return res.stdout.strip() or None
    return None


def reveal(path: str) -> bool:
    if not path or not os.path.exists(path):
        return False
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", "-R", path] if os.path.isfile(path) else ["open", path])
    elif system == "Windows":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)] if os.path.isfile(path) else ["explorer", os.path.normpath(path)])
    else:
        subprocess.Popen(["xdg-open", path if os.path.isdir(path) else os.path.dirname(path)])
    return True
