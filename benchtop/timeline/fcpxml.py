"""FCPXML: read a timeline Resolve exported, write one Resolve can import.

Resolve: File > Export > Timeline > FCPXML, and File > Import > Timeline to bring ours back.
Written as FCPXML 1.10, which Resolve 18 to 21 import.
"""
from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from fractions import Fraction
from typing import Dict, Iterable, Optional
from urllib.parse import quote, unquote, urlparse

from ..timecode import to_fps
from .model import Clip, Marker, Segment, Timeline

# --------------------------------------------------------------------------- time helpers


def parse_time(value: Optional[str]) -> Fraction:
    """'1001/24000s', '10s', '0s' -> seconds as a Fraction."""
    if not value:
        return Fraction(0)
    v = value.strip().rstrip("s")
    if "/" in v:
        n, d = v.split("/", 1)
        return Fraction(int(n), int(d))
    return Fraction(v)


def fmt_time(frames: int, fps: Fraction) -> str:
    """Frames -> exact rational seconds string, frame aligned."""
    t = Fraction(int(frames)) / fps
    if t.denominator == 1:
        return f"{t.numerator}s"
    return f"{t.numerator}/{t.denominator}s"


def fmt_secs(t: Fraction) -> str:
    t = Fraction(t)
    if t.denominator == 1:
        return f"{t.numerator}s"
    return f"{t.numerator}/{t.denominator}s"


def _frames(t: Fraction, fps: Fraction) -> int:
    return int(round(t * fps))


def url_to_path(url: str) -> str:
    if not url:
        return ""
    if not url.startswith("file:"):
        return unquote(url)
    p = urlparse(url)
    path = unquote(p.path)
    if p.netloc and p.netloc not in ("", "localhost"):
        path = f"//{p.netloc}{path}"           # UNC share
    if re.match(r"^/[A-Za-z]:/", path):          # file:///C:/...
        path = path[1:]
    return path


def path_to_url(path: str) -> str:
    p = path.replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", p):
        p = "/" + p
    return "file://" + quote(p, safe="/:")


# --------------------------------------------------------------------------- reading


def read_fcpxml(path: str) -> Timeline:
    tree = ET.parse(path)
    root = tree.getroot()
    formats: Dict[str, ET.Element] = {}
    assets: Dict[str, dict] = {}
    for el in root.iter():
        if el.tag == "format" and el.get("id"):
            formats[el.get("id")] = el
    for el in root.iter("asset"):
        src = el.get("src", "")
        rep = el.find("media-rep")
        if rep is not None and rep.get("src"):
            src = rep.get("src")
        assets[el.get("id")] = {
            "name": el.get("name", ""),
            "path": url_to_path(src),
            "start": parse_time(el.get("start")),
            "has_video": el.get("hasVideo", "0") == "1",
            "has_audio": el.get("hasAudio", "0") == "1",
        }

    seq = next(root.iter("sequence"), None)
    if seq is None:
        raise ValueError("No sequence found in this FCPXML")
    project = next((p for p in root.iter("project") if p.find("sequence") is seq), None)
    fmt = formats.get(seq.get("format", ""))
    fd = parse_time(fmt.get("frameDuration")) if fmt is not None and fmt.get("frameDuration") else Fraction(1, 24)
    fps = to_fps(1 / fd)
    width = int(fmt.get("width", 1920)) if fmt is not None else 1920
    height = int(fmt.get("height", 1080)) if fmt is not None else 1080
    tc_start = parse_time(seq.get("tcStart"))
    tl = Timeline(
        name=(project.get("name") if project is not None else "") or "Timeline",
        fps=fps, width=width, height=height,
        start_frame=_frames(tc_start, fps), source_file=path, source_format="fcpxml",
    )
    spine = seq.find("spine")
    if spine is None:
        return tl

    def walk(container: ET.Element, base_rec: Fraction, base_src: Fraction, lane_offset: int, in_spine: bool):
        """base_rec/base_src map this container's time into sequence time."""
        for el in container:
            tag = el.tag
            if tag not in ("asset-clip", "clip", "gap", "ref-clip", "mc-clip", "sync-clip", "title", "video", "audio", "spine"):
                if tag == "marker" or tag == "chapter-marker":
                    pass  # handled by the parent
                continue
            if tag == "spine":  # secondary storyline
                walk(el, base_rec + parse_time(el.get("offset")) - base_src, Fraction(0), lane_offset + int(el.get("lane", 0) or 0), True)
                continue
            offset = parse_time(el.get("offset"))
            start = parse_time(el.get("start"))
            dur = parse_time(el.get("duration"))
            lane = int(el.get("lane", 0) or 0) + lane_offset
            rec = base_rec + (offset - base_src)          # sequence time of this element's start
            enabled = el.get("enabled", "1") != "0"
            ref = el.get("ref")
            if tag in ("asset-clip", "video", "audio") and ref in assets and enabled:
                a = assets[ref]
                tc0 = _frames(a["start"], fps)
                src_in = _frames(start, fps) - tc0 if el.get("start") else 0
                n = _frames(dur, fps)
                rec_in = _frames(rec, fps) - tl.start_frame
                kinds = []
                if tag == "video" or (tag == "asset-clip" and a["has_video"]):
                    kinds.append("video")
                if tag == "audio" or (tag == "asset-clip" and a["has_audio"] and (lane <= 0 or not a["has_video"])):
                    kinds.append("audio")
                for kind in kinds:
                    track = (lane + 1) if kind == "video" and lane >= 0 else (abs(min(lane, 0)) + 1)
                    tl.clips.append(Clip(
                        name=el.get("name") or a["name"], path=a["path"], src_in=src_in, src_out=src_in + n,
                        rec_in=rec_in, track=max(1, track), kind=kind, source_tc_start=tc0,
                        extra={"asset": ref},
                    ))
            # markers on this element: their start is in the element's own (source) time
            for m in el:
                if m.tag in ("marker", "chapter-marker"):
                    mt = parse_time(m.get("start"))
                    frame = _frames(rec + (mt - start), fps) - tl.start_frame
                    tl.markers.append(Marker(
                        frame=frame, name=m.get("value", ""), note=m.get("note", ""),
                        color=_marker_color(m), duration=max(1, _frames(parse_time(m.get("duration")), fps)),
                    ))
            # connected clips live inside, timed in this element's source time
            walk(el, rec, start, lane, False)

    walk(spine, Fraction(0), Fraction(0), 0, True)
    tl.markers.sort(key=lambda m: m.frame)
    return tl


_COLOR_WORDS = ("Blue", "Cyan", "Green", "Yellow", "Red", "Pink", "Purple", "Fuchsia", "Rose",
                "Lavender", "Sky", "Mint", "Lemon", "Sand", "Cocoa", "Cream")


def _marker_color(el: ET.Element) -> str:
    for attr in ("color", "markerColor"):
        if el.get(attr):
            return el.get(attr).title()
    note = el.get("note", "")
    for c in _COLOR_WORDS:
        if c.lower() in note.lower().split():
            return c
    return "Blue"


# --------------------------------------------------------------------------- writing


def write_fcpxml(out_path: str, name: str, segments: Iterable[Segment], fps, width: int = 1920, height: int = 1080,
                 start_frame: int = 0, markers: Iterable[Marker] = (), media_info: Optional[Dict[str, dict]] = None) -> str:
    """Write segments back to back on one track as an importable timeline."""
    fps = to_fps(fps)
    segments = [s for s in segments if s.duration > 0]
    media_info = media_info or {}
    root = ET.Element("fcpxml", version="1.10")
    res = ET.SubElement(root, "resources")
    fmt_id = "r1"
    ET.SubElement(res, "format", id=fmt_id, name=_format_name(fps, width, height),
                  frameDuration=fmt_time(1, fps), width=str(width), height=str(height))
    asset_ids: Dict[str, str] = {}
    for seg in segments:
        if seg.path in asset_ids:
            continue
        aid = f"r{len(asset_ids) + 2}"
        asset_ids[seg.path] = aid
        info = media_info.get(seg.path, {})
        rate = seg.src_rate or fps
        longest = max(Fraction(s.src_out) / (s.src_rate or fps) for s in segments if s.path == seg.path)
        asset_len = max(Fraction(info.get("duration", 0)).limit_denominator(100000), longest)
        asset_len = Fraction(int((asset_len * fps).__ceil__())) / fps
        asset = ET.SubElement(res, "asset", id=aid, name=os.path.basename(seg.path),
                              start=fmt_secs(Fraction(seg.source_tc_start) / rate), duration=fmt_secs(asset_len),
                              hasVideo="1" if info.get("has_video", True) else "0",
                              hasAudio="1" if info.get("has_audio", True) else "0",
                              format=fmt_id, audioSources="1",
                              audioChannels=str(info.get("audio_channels") or 2),
                              audioRate=str(info.get("sample_rate") or 48000))
        ET.SubElement(asset, "media-rep", kind="original-media", src=path_to_url(seg.path))

    lib = ET.SubElement(root, "library")
    event = ET.SubElement(lib, "event", name="Benchtop")
    project = ET.SubElement(event, "project", name=name)
    total = sum(s.timeline_frames(fps) for s in segments)
    seq = ET.SubElement(project, "sequence", format=fmt_id, duration=fmt_time(total, fps),
                        tcStart=fmt_time(start_frame, fps), tcFormat="NDF", audioLayout="stereo", audioRate="48k")
    spine = ET.SubElement(seq, "spine")
    markers = sorted(markers, key=lambda m: m.frame)
    rec = 0
    for seg in segments:
        rate = seg.src_rate or fps
        n = seg.timeline_frames(fps)
        src_start = Fraction(seg.source_tc_start + seg.src_in) / rate
        clip = ET.SubElement(spine, "asset-clip", ref=asset_ids[seg.path], name=seg.name or os.path.basename(seg.path),
                             offset=fmt_time(start_frame + rec, fps), start=fmt_secs(src_start),
                             duration=fmt_time(n, fps), format=fmt_id, tcFormat="NDF")
        for m in markers:
            if rec <= m.frame < rec + n:
                ET.SubElement(clip, "marker", start=fmt_secs(src_start + Fraction(m.frame - rec) / fps),
                              duration=fmt_time(max(1, m.duration), fps), value=m.name or "Marker", note=m.note or "")
        rec += n
    _indent(root)
    xml = ET.tostring(root, encoding="unicode")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n\n')
        f.write(xml)
        f.write("\n")
    return out_path


def rewrite_paths(src_path: str, out_path: str, mapping: Dict[str, str]) -> int:
    """Copy an FCPXML, pointing media at new files. Returns how many references changed."""
    tree = ET.parse(src_path)
    changed = 0
    for el in tree.getroot().iter():
        if el.tag in ("media-rep", "asset") and el.get("src"):
            old = url_to_path(el.get("src"))
            if old in mapping:
                el.set("src", path_to_url(mapping[old]))
                changed += 1
    with open(out_path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n\n')
        f.write(ET.tostring(tree.getroot(), encoding="unicode"))
        f.write("\n")
    return changed


def _format_name(fps: Fraction, width: int, height: int) -> str:
    rates = {Fraction(24000, 1001): "2398", Fraction(24): "24", Fraction(25): "25", Fraction(30000, 1001): "2997",
             Fraction(30): "30", Fraction(50): "50", Fraction(60000, 1001): "5994", Fraction(60): "60"}
    sizes = {(1920, 1080): "1080p", (1280, 720): "720p", (3840, 2160): "2160p"}
    if fps in rates and (width, height) in sizes:
        return f"FFVideoFormat{sizes[(width, height)]}{rates[fps]}"
    return f"FFVideoFormat{width}x{height}p{rates.get(fps, str(round(float(fps))))}"


def _indent(elem: ET.Element, level: int = 0) -> None:
    pad = "\n" + "    " * level
    if len(elem):
        if not (elem.text or "").strip():
            elem.text = pad + "    "
        for child in elem:
            _indent(child, level + 1)
        if not (child.tail or "").strip():
            child.tail = pad
    if level and not (elem.tail or "").strip():
        elem.tail = pad
