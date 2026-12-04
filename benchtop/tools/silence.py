"""Silence and filler cutter.

Finds dead air (and, with the filler engine, "um" and "uh") in the dialogue track and builds a
tightened timeline. Nothing on your original timeline is changed.

Studio: reads the current timeline, builds "<name> - Cut" next to it, or drops markers on the
        original so you can review before cutting.
Free:   reads an exported FCPXML/OTIO and writes "<name> - Cut.fcpxml" to import.
"""
from __future__ import annotations

import math
import os
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple

from .. import media
from ..jobs import Job
from ..timeline.fcpxml import write_fcpxml
from ..timeline.model import Clip, Marker, Segment, Timeline
from . import fillers

PRESETS = {
    "tight":   {"minSilence": 0.30, "padding": 0.06, "minKeep": 0.20},
    "natural": {"minSilence": 0.50, "padding": 0.12, "minKeep": 0.30},
    "gentle":  {"minSilence": 0.90, "padding": 0.20, "minKeep": 0.50},
}

DEFAULTS = {
    "preset": "natural",
    "threshold": "auto",        # dB number, or "auto"
    "track": 0,                 # audio track; 0 = the first one with media
    "fillers": False,
    "fillerWords": list(fillers.DEFAULT_WORDS),
    "output": "timeline",       # timeline | markers
}

Range = Tuple[float, float]


# --------------------------------------------------------------------------- pure logic


def merge(ranges: Sequence[Range], gap: float = 0.0) -> List[Range]:
    out: List[Range] = []
    for a, b in sorted(r for r in ranges if r[1] > r[0]):
        if out and a <= out[-1][1] + gap:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def cuts_from_silences(silences: Sequence[Range], length: float, padding: float, min_cut: float = 0.05) -> List[Range]:
    """Shrink each silence by `padding` on the sides that touch speech."""
    cuts = []
    for s, e in silences:
        a = s if s <= 0.001 else s + padding
        b = e if e >= length - 0.001 else e - padding
        if b - a >= min_cut:
            cuts.append((max(0.0, a), min(length, b)))
    return cuts


def keep_ranges(length: float, cuts: Sequence[Range], min_keep: float) -> List[Range]:
    """Everything not cut, minus slivers shorter than `min_keep`."""
    keeps, pos = [], 0.0
    for a, b in merge(cuts):
        if a > pos:
            keeps.append((pos, a))
        pos = max(pos, b)
    if pos < length:
        keeps.append((pos, length))
    return [(a, b) for a, b in keeps if b - a >= min_keep]


def auto_threshold(envelope: Sequence[float]) -> float:
    """Between the room-tone floor and speech level, from a peak envelope (0..1)."""
    vals = sorted(20 * math.log10(max(v, 1e-5)) for v in envelope if v is not None)
    if len(vals) < 10:
        return -38.0
    floor = vals[int(len(vals) * 0.10)]
    speech = vals[int(len(vals) * 0.90)]
    thr = floor + (speech - floor) * 0.30
    return float(max(-60.0, min(-22.0, round(thr, 1))))


def settings(params: dict) -> dict:
    """Defaults, then the preset, then anything the hub sent explicitly."""
    params = params or {}
    p = dict(DEFAULTS)
    p.update(PRESETS.get(params.get("preset") or DEFAULTS["preset"], PRESETS["natural"]))
    p.update({k: v for k, v in params.items() if v is not None and v != ""})
    return p


# --------------------------------------------------------------------------- analysis


def dialogue_clips(tl: Timeline, track: int = 0) -> List[Clip]:
    if track:
        clips = [c for c in tl.audio(track) if c.path]
    else:
        clips = []
        for t in tl.tracks("audio"):
            clips = [c for c in tl.audio(t) if c.path]
            if clips:
                break
    if not clips:  # no separate audio (some exports): use V1 media
        clips = [c for c in tl.video(1) if c.path]
    return clips


def analyze(tl: Timeline, p: dict, job: Optional[Job] = None) -> dict:
    if not media.have_ffmpeg():
        raise RuntimeError("Benchtop needs ffmpeg to listen to audio. It ships with the app; from source, install ffmpeg.")
    clips = dialogue_clips(tl, int(p.get("track") or 0))
    if not clips:
        raise RuntimeError("No clips with media on the dialogue track.")
    words = [w.strip().lower() for w in p.get("fillerWords", []) if w.strip()]
    use_fillers = bool(p.get("fillers")) and fillers.ready()
    results, total_len, total_keep = [], 0.0, 0.0
    env_all: List[float] = []
    cut_marks: List[dict] = []
    tl_pos = 0.0
    for i, c in enumerate(clips):
        if job:
            job.update(i / len(clips) * 0.95, f"Listening to {c.name}")
        rate = c.rate(tl.fps)
        start = float(Fraction(c.src_in) / rate)
        length = float(Fraction(c.src_out - c.src_in) / rate)
        points = max(40, min(4000, int(length * 24)))
        env = media.loudness_envelope(c.path, start, length, points)
        thr = auto_threshold(env) if str(p.get("threshold")) == "auto" else float(p["threshold"])
        sil = media.detect_silence(c.path, start, length, thr, float(p["minSilence"]))
        cuts = cuts_from_silences(sil, length, float(p["padding"]))
        found_fillers: List[dict] = []
        if use_fillers:
            for w in fillers.find(c.path, start, length, words):
                cuts.append((max(0.0, w["start"] - 0.03), min(length, w["end"] + 0.03)))
                found_fillers.append(w)
        keeps = keep_ranges(length, cuts, float(p["minKeep"]))
        kept = sum(b - a for a, b in keeps)
        # cut ranges as the editor sees them on the original timeline
        rec0 = float(Fraction(c.rec_in) / tl.fps)
        removed = _complement(keeps, length)
        for a, b in removed:
            cut_marks.append({"start": round(rec0 + a, 3), "end": round(rec0 + b, 3),
                              "kind": "filler" if any(w["start"] >= a - 0.05 and w["end"] <= b + 0.05 for w in found_fillers) else "silence"})
        results.append({"clip": c, "keeps": keeps, "length": length, "threshold": thr, "fillers": found_fillers})
        total_len += length
        total_keep += kept
        env_all.extend(env)
        tl_pos += length
    return {
        "clips": results,
        "original": total_len,
        "kept": total_keep,
        "envelope": _resample(env_all, 1400),
        "cuts": cut_marks,
        "timelineSeconds": max([float(Fraction(c.rec_out) / tl.fps) for c in clips] + [total_len]),
    }


def _complement(keeps: Sequence[Range], length: float) -> List[Range]:
    out, pos = [], 0.0
    for a, b in keeps:
        if a > pos + 1e-6:
            out.append((pos, a))
        pos = b
    if pos < length - 1e-6:
        out.append((pos, length))
    return out


def _resample(vals: List[float], n: int) -> List[float]:
    if len(vals) <= n:
        return [round(v, 4) for v in vals]
    step = len(vals) / n
    return [round(max(vals[int(i * step):int((i + 1) * step)] or [0]), 4) for i in range(n)]


def segments_from(analysis: dict, tl: Timeline) -> List[Segment]:
    segs = []
    for r in analysis["clips"]:
        c: Clip = r["clip"]
        rate = c.rate(tl.fps)
        for a, b in r["keeps"]:
            s_in = c.src_in + int(math.floor(a * rate + 1e-6))
            s_out = min(c.src_out, c.src_in + int(math.ceil(b * rate - 1e-6)))
            if s_out > s_in:
                segs.append(Segment(path=c.path, src_in=s_in, src_out=s_out, name=c.name,
                                    source_tc_start=c.source_tc_start, ref=c.media_ref, src_rate=c.src_rate))
    return segs


def _summary(analysis: dict, p: dict) -> dict:
    removed = analysis["original"] - analysis["kept"]
    n_fill = sum(len(r["fillers"]) for r in analysis["clips"])
    return {
        "original": round(analysis["original"], 2),
        "kept": round(analysis["kept"], 2),
        "removed": round(removed, 2),
        "percent": round(100 * removed / analysis["original"], 1) if analysis["original"] else 0,
        "cutCount": len(analysis["cuts"]),
        "fillerCount": n_fill,
        "threshold": analysis["clips"][0]["threshold"] if analysis["clips"] else None,
        "envelope": analysis["envelope"],
        "cuts": analysis["cuts"][:2000],
        "timelineSeconds": analysis["timelineSeconds"],
        "fillersUsed": bool(p.get("fillers")) and fillers.ready(),
    }


# --------------------------------------------------------------------------- actions


def run(session, action: str, params: dict, job: Job) -> dict:
    p = settings(params)
    tl = session.timeline(params)
    job.update(0.02, "Reading timeline")
    analysis = analyze(tl, p, job)
    out = _summary(analysis, p)
    out["timeline"] = tl.name
    if action == "analyze":
        return out

    segs = segments_from(analysis, tl)
    if not segs:
        raise RuntimeError("Everything was silent at this threshold. Try a lower threshold.")
    if session.live and not params.get("timelineFile"):
        if p.get("output") == "markers":
            session.live.clear_benchtop_markers()
            marks = [Marker(frame=int(round(c["start"] * float(tl.fps))), color="Red" if c["kind"] == "silence" else "Yellow",
                            name="Cut" if c["kind"] == "silence" else "Filler", note="benchtop",
                            duration=max(1, int(round((c["end"] - c["start"]) * float(tl.fps)))))
                     for c in analysis["cuts"]]
            n = session.live.add_markers(marks)
            out.update({"wrote": f"{n} markers on {tl.name}", "kind": "markers"})
        else:
            job.update(0.96, "Building the cut in Resolve")
            name = session.live.build_timeline(f"{tl.name} - Cut", segs)
            out.update({"wrote": name, "kind": "timeline"})
        return out

    base = os.path.splitext(tl.source_file)[0] if tl.source_file else os.path.join(os.path.expanduser("~"), tl.name)
    target = params.get("outputFile") or f"{base} - Cut.fcpxml"
    info = {}
    for path in {s.path for s in segs}:
        try:
            info[path] = media.probe(path)
        except Exception:  # noqa: BLE001 - offline media still gets a usable timeline
            pass
    write_fcpxml(target, f"{tl.name} - Cut", segs, tl.fps, tl.width, tl.height, start_frame=tl.start_frame, media_info=info)
    out.update({"wrote": target, "kind": "file",
                "next": "In Resolve: File > Import > Timeline, pick this file."})
    return out
