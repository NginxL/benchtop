"""Files Auto Color hands to Resolve: input, output and per-shot LUTs, and before/after previews."""
from __future__ import annotations

import os
import platform
import subprocess
from typing import Optional

import numpy as np

from .. import media
from . import spaces as S
from .cdl import write_cube
from .grade import ShotGrade


def input_lut(path: str, curve: str, gamut: str, working: str) -> str:
    """Camera code values -> working space. Goes on the INPUT CST node."""
    return write_cube(path, lambda rgb: S.to_working(rgb, curve, gamut, working), 65,
                      f"{curve}/{gamut} to {S.WORKING[working]['label']}")


def output_lut(path: str, working: str) -> str:
    """Working space -> Rec.709 gamma 2.4 display. Goes on the OUTPUT CST node."""
    return write_cube(path, lambda rgb: S.display_rec709(rgb, working)[0], 65, f"{S.WORKING[working]['label']} to Rec.709")


def grade_lut(path: str, g: ShotGrade) -> str:
    """This shot's BALANCE + CONTRAST + MATCH as one working-space LUT, for your own pipeline."""
    chain = g.chain()
    return write_cube(path, lambda rgb: chain.apply(rgb), 33, f"Auto Color {g.key}")


def full_lut(path: str, g: ShotGrade) -> str:
    """Camera code values -> graded Rec.709, one LUT on one node. The fallback when no template is installed."""
    chain = g.chain()

    def fn(rgb):
        return S.display_rec709(chain.apply(S.to_working(rgb, g.curve, g.gamut, g.working)), g.working)[0]

    return write_cube(path, fn, 65, f"Auto Color {g.key}")


def write_png(path: str, rgb01: np.ndarray) -> Optional[str]:
    """Save a float RGB image as an 8-bit PNG through ffmpeg (no imaging library needed)."""
    exe = media.ffmpeg()
    if not exe:
        return None
    h, w = rgb01.shape[:2]
    data = (np.clip(rgb01, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    kw = {"creationflags": 0x08000000} if platform.system() == "Windows" else {}
    res = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{w}x{h}", "-i", "-", "-frames:v", "1", path], input=data, capture_output=True, **kw)
    return path if res.returncode == 0 and os.path.exists(path) else None


def previews(folder: str, key: str, frame: np.ndarray, g: ShotGrade) -> dict:
    """Before (the camera log through the same display transform, no correction) and after."""
    wk = S.to_working(frame, g.curve, g.gamut, g.working)
    before, _ = S.display_rec709(wk, g.working)
    after, _ = S.display_rec709(g.chain().apply(wk), g.working)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)
    return {"before": write_png(os.path.join(folder, f"{safe}_before.png"), before),
            "after": write_png(os.path.join(folder, f"{safe}_after.png"), after),
            "log": write_png(os.path.join(folder, f"{safe}_log.png"), frame)}
