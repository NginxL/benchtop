"""CMX 3600 EDL writer (used for VFX pulls, which every vendor can read)."""
from __future__ import annotations

import os
import re
from typing import Iterable

from ..timecode import frames_to_tc


def reel_name(path: str, limit: int = 32) -> str:
    stem = os.path.splitext(os.path.basename(path))[0]
    return (re.sub(r"[^A-Za-z0-9_]", "_", stem) or "AX")[:limit]


def write_edl(out_path: str, title: str, events: Iterable[dict], fps) -> str:
    """events: dicts with path, src_in_tc_frames, src_out_tc_frames, rec_in_frames, rec_out_frames, shot, note."""
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    for i, e in enumerate(events, 1):
        lines.append(
            f"{i:03d}  {reel_name(e['path']):<8} V     C        "
            f"{frames_to_tc(e['src_in'], fps)} {frames_to_tc(e['src_out'], fps)} "
            f"{frames_to_tc(e['rec_in'], fps)} {frames_to_tc(e['rec_out'], fps)}"
        )
        lines.append(f"* FROM CLIP NAME: {os.path.basename(e['path'])}")
        if e.get("shot"):
            lines.append(f"* LOC: {frames_to_tc(e['rec_in'], fps)} YELLOW  {e['shot']}")
        if e.get("note"):
            lines.append(f"* COMMENT: {e['note']}")
        lines.extend(e.get("comments", []))
        lines.append("")
    with open(out_path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines))
    return out_path
