"""Stage 1: look at each shot. Camera and log curve, bit depth, exposure, noise. No guessing.

Frames come from ffmpeg as 16-bit RGB, video levels already scaled to 0..1 (what Resolve shows
with data levels on Auto).
"""
from __future__ import annotations

import json
import os
import platform
import re
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from .. import media
from . import rules as R

RAW_EXT = {".braw", ".r3d", ".ari", ".arx", ".crm", ".nev", ".dng"}
SAMPLE_WIDTH = 480


@dataclass
class ShotProfile:
    key: str
    name: str
    path: str
    track: int = 1
    rec_in: int = 0
    rec_out: int = 0
    src_in: int = 0
    src_out: int = 0
    rate: float = 24.0
    camera: Optional[dict] = None          # the rulebook entry
    detected_by: str = ""                  # "file name", "metadata", "Resolve", "you", "default"
    looks_log: bool = False
    bit_depth: int = 8
    codec: str = ""
    size: tuple = (0, 0)
    noise_cv10: float = 0.0
    luma: dict = field(default_factory=dict)
    error: str = ""
    frames: List[np.ndarray] = field(default_factory=list, repr=False)
    thumb_frame: Optional[np.ndarray] = field(default=None, repr=False)

    def to_dict(self) -> dict:
        cam = self.camera or {}
        return {"key": self.key, "name": self.name, "path": self.path, "track": self.track, "recIn": self.rec_in,
                "recOut": self.rec_out, "camera": cam.get("id", ""), "cameraLabel": cam.get("label", "Unknown"),
                "detectedBy": self.detected_by, "looksLog": self.looks_log, "bitDepth": self.bit_depth,
                "codec": self.codec, "size": list(self.size), "noise": round(self.noise_cv10, 2),
                "luma": {k: round(v, 4) for k, v in self.luma.items()}, "error": self.error}


def _run(cmd: List[str], timeout: float = 60) -> subprocess.CompletedProcess:
    kw = {"creationflags": 0x08000000} if platform.system() == "Windows" else {}
    return subprocess.run(cmd, capture_output=True, timeout=timeout, **kw)


def probe_color(path: str) -> dict:
    """Pixel format, bit depth, color tags and every metadata tag, from ffprobe."""
    exe = media.ffprobe()
    if not exe:
        raise media.MediaError("ffprobe not found")
    res = _run([exe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path])
    if res.returncode != 0:
        raise media.MediaError(res.stderr.decode(errors="replace").strip() or f"Could not read {path}")
    data = json.loads(res.stdout or b"{}")
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if v is None:
        raise media.MediaError("No picture in this file")
    pix = v.get("pix_fmt", "") or ""
    depth = 8
    for d in (16, 14, 12, 10):
        if f"p{d}" in pix or f"{d}le" in pix or f"{d}be" in pix:
            depth = d
            break
    if v.get("bits_per_raw_sample", "").isdigit():
        depth = max(depth, int(v["bits_per_raw_sample"]))
    tags = {}
    for src in [data.get("format", {}).get("tags", {})] + [s.get("tags", {}) for s in data.get("streams", [])]:
        for k, val in (src or {}).items():
            tags[k] = str(val)
    return {"pix_fmt": pix, "bit_depth": depth, "codec": v.get("codec_name", ""), "width": int(v.get("width", 0)),
            "height": int(v.get("height", 0)), "transfer": v.get("color_transfer", ""),
            "primaries": v.get("color_primaries", ""), "matrix": v.get("color_space", ""),
            "range": v.get("color_range", ""), "tags": tags}


def grab_rgb(path: str, seconds: float, width: int = SAMPLE_WIDTH, crop: Optional[tuple] = None,
             src_size: tuple = (1920, 1080)) -> Optional[np.ndarray]:
    """One frame as float RGB 0..1: scaled to `width`, or a native-resolution centre crop (w, h)."""
    exe = media.ffmpeg()
    if not exe:
        raise media.MediaError("ffmpeg not found")
    sw, sh = src_size
    if crop:
        w, h = min(crop[0], sw), min(crop[1], sh)
        vf = f"crop={w}:{h}"
    else:
        w = min(width, sw) if sw else width
        h = max(2, int(round(w * sh / max(1, sw) / 2)) * 2) if sw else int(width * 9 / 16)
        vf = f"scale={w}:{h}:flags=area"
    res = _run([exe, "-hide_banner", "-nostdin", "-loglevel", "error", "-ss", f"{max(0.0, seconds):.4f}", "-i", path,
                "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"])
    need = w * h * 3 * 2
    if res.returncode != 0 or len(res.stdout) < need:
        return None
    return np.frombuffer(res.stdout[:need], dtype="<u2").reshape(h, w, 3).astype(np.float64) / 65535.0


def _has_word(text: str, word: str) -> bool:
    """True when `word` appears in `text` as a whole word ('log' is not in 'd-log', 'c' is not in 'cine')."""
    return re.search(r"(?<![a-z0-9.\-])" + re.escape(word) + r"(?![a-z0-9\-])", text) is not None


def detect_camera(rules: dict, haystacks: Dict[str, str]) -> tuple:
    """(rulebook entry or None, where it was found). A hint matches when all its words appear."""
    texts = {src: re.sub(r"[_/\\]+", " ", t.lower()) for src, t in haystacks.items()}
    for cam in rules.get("camera", []):
        for source, t in texts.items():
            for hint in cam.get("hints", []):
                if all(_has_word(t, tok) for tok in hint.lower().split()):
                    return cam, source
    return None, ""


def noise_sigma(frame: np.ndarray) -> float:
    """Noise in 10-bit code values: robust spread of the fine detail on flat, mid-level areas."""
    y = frame @ np.array([0.2126, 0.7152, 0.0722])
    if y.shape[0] < 8 or y.shape[1] < 8:
        return 0.0
    p = np.pad(y, 1, mode="edge")
    box = sum(p[i:i + y.shape[0], j:j + y.shape[1]] for i in range(3) for j in range(3)) / 9.0
    resid = (y - box)[1:-1, 1:-1]
    gy, gx = np.gradient(box)
    grad = np.hypot(gx, gy)[1:-1, 1:-1]
    yy = y[1:-1, 1:-1]
    mask = (yy > 0.08) & (yy < 0.9) & (grad < np.percentile(grad, 30))
    if mask.sum() < 200:
        return 0.0
    r = resid[mask]
    mad = np.median(np.abs(r - np.median(r))) * 1.4826
    return float(mad / np.sqrt(8.0 / 9.0) * 1023.0)


def luma_stats(frames: List[np.ndarray]) -> dict:
    y = np.concatenate([(f @ np.array([0.2126, 0.7152, 0.0722])).ravel() for f in frames])
    sat = np.concatenate([(f.max(axis=-1) - f.min(axis=-1)).ravel() for f in frames])
    return {"p1": float(np.percentile(y, 1)), "p50": float(np.percentile(y, 50)), "p99": float(np.percentile(y, 99)),
            "sat": float(np.mean(sat))}


def looks_like_log(st: dict) -> bool:
    return st["p1"] > 0.05 and st["p99"] < 0.9 and st["sat"] < 0.12 and (st["p99"] - st["p1"]) < 0.72


def perceive(shot: ShotProfile, rules: dict, resolve_meta: Optional[Dict[str, str]] = None,
             override: Optional[str] = None, samples: int = 8) -> ShotProfile:
    ext = os.path.splitext(shot.path)[1].lower()
    if ext in RAW_EXT:
        shot.error = "Raw camera file: ffmpeg can't decode it. Grade this one from Resolve's render (coming in AC-1)."
        return shot
    if not os.path.exists(shot.path):
        shot.error = "Media offline. Run Media Doctor first."
        return shot
    try:
        info = probe_color(shot.path)
    except media.MediaError as e:
        shot.error = str(e)
        return shot
    shot.bit_depth, shot.codec, shot.size = info["bit_depth"], info["codec"], (info["width"], info["height"])
    if info["transfer"] in ("smpte2084", "arib-std-b67"):
        shot.error = "HDR (PQ/HLG) source. Auto Color AC-0 grades SDR and log sources."
        return shot

    start = shot.src_in / shot.rate
    dur = max(0.04, (shot.src_out - shot.src_in) / shot.rate)
    times = [start + dur * (i + 0.5) / samples for i in range(samples)]
    frames = [f for f in (grab_rgb(shot.path, t, src_size=shot.size) for t in times) if f is not None]
    if not frames:
        shot.error = "Couldn't read frames from this file."
        return shot
    shot.frames = frames
    shot.thumb_frame = frames[len(frames) // 2]
    shot.luma = luma_stats(frames)
    shot.looks_log = looks_like_log(shot.luma)
    crops = [grab_rgb(shot.path, t, crop=(640, 360), src_size=shot.size) for t in times[1::3]]
    sig = [noise_sigma(c) for c in crops if c is not None]
    shot.noise_cv10 = float(np.median(sig)) if sig else 0.0

    by_id = {c["id"]: c for c in rules.get("camera", [])}
    if override and override in by_id:
        shot.camera, shot.detected_by = by_id[override], "you"
        return shot
    hay = {"file name": os.path.basename(shot.path), "metadata": " ".join(f"{k} {v}" for k, v in info["tags"].items())}
    if resolve_meta:
        hay["Resolve"] = " ".join(f"{k} {v}" for k, v in resolve_meta.items() if v)
    cam, src = detect_camera(rules, hay)
    if cam is None and info["transfer"] in ("bt709", "smpte170m", "bt470bg") and not shot.looks_log:
        cam, src = by_id.get("rec709"), "metadata"
    if cam is None and not shot.looks_log:
        cam, src = by_id.get("rec709"), "default"
    shot.camera, shot.detected_by = cam, src
    return shot


def load_rules() -> dict:
    return R.load()
