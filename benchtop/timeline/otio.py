"""OpenTimelineIO (.otio): read what Resolve exports, and repoint its media.

.otio is JSON, so this needs no OTIO library. Resolve: File > Export > Timeline > OpenTimelineIO.
"""
from __future__ import annotations

import json
from fractions import Fraction
from typing import Dict, Optional

from ..timecode import to_fps
from .fcpxml import path_to_url, url_to_path
from .model import Clip, Marker, Timeline


def _rt(obj: Optional[dict]) -> Fraction:
    """RationalTime -> seconds."""
    if not obj:
        return Fraction(0)
    rate = Fraction(obj.get("rate") or 24).limit_denominator(1001)
    return Fraction(obj.get("value") or 0).limit_denominator(1000) / rate


def _schema(obj: dict) -> str:
    return (obj.get("OTIO_SCHEMA") or "").split(".")[0]


def _media_ref(clip: dict) -> dict:
    refs = clip.get("media_references")
    if isinstance(refs, dict) and refs:
        key = clip.get("active_media_reference_key") or "DEFAULT_MEDIA"
        return refs.get(key) or next(iter(refs.values()))
    return clip.get("media_reference") or {}


def read_otio(path: str) -> Timeline:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if _schema(data) != "Timeline":
        raise ValueError("Not an OTIO timeline")
    gst = data.get("global_start_time") or {}
    rate = to_fps(gst.get("rate") or _guess_rate(data) or 24)
    start_s = _rt(gst)
    meta = (data.get("metadata") or {}).get("Resolve_OTIO") or {}
    width, height = 1920, 1080
    res = meta.get("Resolution") or meta.get("resolution")
    if isinstance(res, dict):
        width, height = int(res.get("width", width)), int(res.get("height", height))
    tl = Timeline(name=data.get("name") or "Timeline", fps=rate, width=width, height=height,
                  start_frame=int(round(start_s * rate)), source_file=path, source_format="otio")

    def fr(seconds: Fraction) -> int:
        return int(round(seconds * rate))

    stack = data.get("tracks") or {}
    counters = {"Video": 0, "Audio": 0}
    for track in stack.get("children", []):
        if _schema(track) != "Track":
            continue
        kind = track.get("kind", "Video")
        counters[kind] = counters.get(kind, 0) + 1
        tnum = counters[kind]
        pos = Fraction(0)
        for item in track.get("children", []):
            sch = _schema(item)
            if sch == "Transition":
                continue
            sr = item.get("source_range") or {}
            dur = _rt(sr.get("duration"))
            if sch == "Clip":
                ref = _media_ref(item)
                avail = (ref.get("available_range") or {}).get("start_time")
                media_start = _rt(avail)
                src_start = _rt(sr.get("start_time"))
                enabled = item.get("enabled", True)
                if enabled:
                    tl.clips.append(Clip(
                        name=item.get("name", ""), path=url_to_path(ref.get("target_url", "")),
                        src_in=fr(src_start - media_start), src_out=fr(src_start - media_start) + fr(dur),
                        rec_in=fr(pos), track=tnum, kind="video" if kind == "Video" else "audio",
                        source_tc_start=fr(media_start), extra={"otio": True},
                    ))
                for m in item.get("markers", []):
                    mr = m.get("marked_range") or {}
                    mstart = _rt(mr.get("start_time"))
                    tl.markers.append(_marker(m, fr(pos + (mstart - src_start)), fr(_rt(mr.get("duration")))))
            pos += dur
    for m in stack.get("markers", []):
        mr = m.get("marked_range") or {}
        mstart = _rt(mr.get("start_time"))
        if mstart >= start_s and start_s:
            mstart -= start_s
        tl.markers.append(_marker(m, fr(mstart), fr(_rt(mr.get("duration")))))
    tl.markers.sort(key=lambda mk: mk.frame)
    return tl


def _marker(m: dict, frame: int, duration: int) -> Marker:
    meta = (m.get("metadata") or {}).get("Resolve_OTIO") or {}
    color = (m.get("color") or meta.get("Color") or "BLUE").title()
    return Marker(frame=frame, name=m.get("name", ""), note=meta.get("Note", "") or m.get("comment", ""),
                  color=color, duration=max(1, duration))


def _guess_rate(data: dict) -> Optional[float]:
    def find(o):
        if isinstance(o, dict):
            if "rate" in o and isinstance(o["rate"], (int, float)):
                return o["rate"]
            for v in o.values():
                r = find(v)
                if r:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = find(v)
                if r:
                    return r
        return None
    return find(data)


def rewrite_paths(src_path: str, out_path: str, mapping: Dict[str, str]) -> int:
    with open(src_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    changed = 0

    def visit(o):
        nonlocal changed
        if isinstance(o, dict):
            if _schema(o) == "ExternalReference" and o.get("target_url"):
                old = url_to_path(o["target_url"])
                if old in mapping:
                    o["target_url"] = path_to_url(mapping[old])
                    changed += 1
            for v in o.values():
                visit(v)
        elif isinstance(o, list):
            for v in o:
                visit(v)

    visit(data)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    return changed
