"""Demo mode: a stand-in Resolve project on generated sample media.

`python -m benchtop --demo` makes three short clips (interview-like audio with real pauses, plus
B-roll) the first time, then runs every tool for real against a mock Resolve. Good for trying
Benchtop, for screenshots, and for developing without Resolve Studio.
"""
from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import wave

from . import media
from .mock_resolve import demo_resolve
from .resolve_bridge import Live

_LIVE = None


def demo_dir() -> str:
    d = os.environ.get("BENCHTOP_DEMO_DIR") or os.path.join(media.data_dir(), "demo")
    os.makedirs(d, exist_ok=True)
    return d


def _speechy_wav(path: str, seconds: float, seed: int, rate: int = 16000) -> None:
    """Voice-like audio: phrases of uneven syllables with real pauses over a quiet room tone."""
    rnd = random.Random(seed)
    n = int(seconds * rate)
    amp = [0.0] * n
    t = 0.6
    while t < seconds - 0.5:
        phrase_end = min(seconds - 0.3, t + rnd.uniform(1.2, 4.8))
        loud = rnd.uniform(0.55, 1.0)
        while t < phrase_end:
            syl = rnd.uniform(0.09, 0.32)
            peak = loud * rnd.uniform(0.35, 1.0)
            a, b = int(t * rate), int(min(phrase_end, t + syl) * rate)
            span = max(1, b - a)
            for i in range(a, b):
                amp[i] = peak * math.sin(math.pi * (i - a) / span) ** 0.8
            t += syl + rnd.choice([0.0, 0.0, 0.02, 0.05, 0.08])
        t = phrase_end + rnd.choice([0.25, 0.35, 0.6, 0.9, 1.4, 2.2])
    f0 = 118 if seed % 2 else 190
    frames = bytearray()
    phase = 0.0
    for i in range(n):
        tt = i / rate
        v = (rnd.random() - 0.5) * 0.006
        if amp[i] > 0:
            pitch = f0 * (1 + 0.08 * math.sin(2 * math.pi * 0.9 * tt))
            phase += 2 * math.pi * pitch / rate
            v += 0.34 * amp[i] * (math.sin(phase) + 0.5 * math.sin(2 * phase) + 0.25 * math.sin(3 * phase))
        frames += struct.pack("<h", int(max(-1, min(1, v)) * 32767))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


def make_sample_media(force: bool = False) -> dict:
    exe = media.ffmpeg()
    if not exe:
        raise RuntimeError("Demo mode needs ffmpeg")
    d = demo_dir()
    specs = {
        "interview_a": ("Interview_CamA_0412.mp4", "0x16243a", "0xc98b5a", 11),
        "interview_b": ("Interview_CamA_0413.mp4", "0x1c2a33", "0x9fb7a8", 12),
        "broll": ("Broll_Street_0412.mp4", "0x0e1a2b", "0xe0a050", 13),
    }
    out = {}
    for key, (name, c0, c1, seed) in specs.items():
        path = os.path.join(d, name)
        out[key] = path
        if os.path.exists(path) and not force:
            continue
        wav = os.path.join(d, f"{key}.wav")
        _speechy_wav(wav, 60, seed)
        vid = f"gradients=s=1280x720:r=24:c0={c0}:c1={c1}:x0=0:y0=0:x1=1280:y1=720:speed=0.004:d=60"
        cmd = [exe, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", vid, "-i", wav,
               "-c:v", "libx264" if "libx264" in media.encoders() else "mpeg4", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "128k", "-shortest", "-metadata", "timecode=14:22:05:00", path]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:  # older ffmpeg without the gradients source
            cmd[cmd.index("-i") + 1] = "color=c=0x16243a:s=1280x720:r=24:d=60"
            subprocess.run(cmd, check=True, capture_output=True)
        os.remove(wav)
    # a "moved" camera file for the media doctor to find
    moved = os.path.join(d, "Card Backups", "Day2", "A014_C003_0412.mov")
    if not os.path.exists(moved):
        os.makedirs(os.path.dirname(moved), exist_ok=True)
        subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-i", out["broll"], "-t", "3", "-c", "copy", moved],
                       capture_output=True)
    return out


def demo_live() -> Live:
    global _LIVE
    if _LIVE is None:
        _LIVE = Live(demo_resolve(make_sample_media()))
    return _LIVE
