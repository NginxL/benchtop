"""Deliverables pack.

One master in, every version out, each named the same way: web 16:9, vertical 9:16, 4:5,
square, a small review copy, WAV and MP3 audio, and a poster frame.

Studio: can render the master from the current timeline first (ProRes 422 HQ), then fans out.
Free:   point it at the master you rendered on the Deliver page.
"""
from __future__ import annotations

import datetime
import os
import re
from typing import List

from .. import media
from ..jobs import Job

PRESETS = [
    # id, label, kind, width, height, extras
    {"id": "web_1080", "slug": "Web1080",   "label": "Web 1080p",        "group": "Landscape", "w": 1920, "h": 1080, "kind": "video", "crf": 18},
    {"id": "web_2160", "slug": "Web4K",   "label": "Web 4K",           "group": "Landscape", "w": 3840, "h": 2160, "kind": "video", "crf": 18, "needsUHD": True},
    {"id": "x_720", "slug": "X720",      "label": "X / Twitter 720p", "group": "Landscape", "w": 1280, "h": 720,  "kind": "video", "crf": 22},
    {"id": "vertical", "slug": "Vertical",   "label": "Reels · TikTok · Shorts", "group": "Social", "w": 1080, "h": 1920, "kind": "video", "crf": 20},
    {"id": "feed_4x5", "slug": "Feed4x5",   "label": "Feed 4:5",         "group": "Social",    "w": 1080, "h": 1350, "kind": "video", "crf": 20},
    {"id": "square", "slug": "Square",     "label": "Square 1:1",       "group": "Social",    "w": 1080, "h": 1080, "kind": "video", "crf": 20},
    {"id": "review", "slug": "Review",     "label": "Review copy",      "group": "Review",    "w": 1280, "h": 720,  "kind": "video", "crf": 28},
    {"id": "wav", "slug": "Audio",        "label": "Audio WAV 24-bit", "group": "Audio",     "kind": "wav"},
    {"id": "mp3", "slug": "Audio",        "label": "Audio MP3 320",    "group": "Audio",     "kind": "mp3"},
    {"id": "poster", "slug": "Poster",     "label": "Poster frame",     "group": "Stills",    "kind": "still"},
]
BY_ID = {p["id"]: p for p in PRESETS}

DEFAULTS = {
    "masterFile": "",
    "renderMaster": False,
    "presets": ["web_1080", "vertical", "square", "wav"],
    "reframe": "blur",          # crop | blur | fit
    "pattern": "{title}_{deliverable}_{size}_v{version}",
    "title": "",
    "version": 1,
    "loudness": False,          # -14 LUFS for the social versions
    "posterAt": 0.1,            # fraction of the runtime
    "outputDir": "",
}


def settings(params: dict) -> dict:
    p = dict(DEFAULTS)
    p.update({k: v for k, v in (params or {}).items() if v is not None and v != ""})
    return p


def _slug(text: str) -> str:
    return re.sub(r"[^\w\-]+", "_", str(text)).strip("_")


def file_name(p: dict, preset: dict, ext: str) -> str:
    size = f"{preset['w']}x{preset['h']}" if preset.get("w") else {"still": "JPG"}.get(preset["kind"], preset["kind"].upper())
    tokens = {
        "title": _slug(p.get("title") or "Master"),
        "deliverable": preset.get("slug") or _slug(preset["label"]),
        "size": size,
        "version": int(p.get("version") or 1),
        "date": datetime.date.today().isoformat(),
    }
    try:
        base = p["pattern"].format(**tokens)
    except (KeyError, IndexError, ValueError):
        base = DEFAULTS["pattern"].format(**tokens)
    return _slug(base) + ext


def video_filter(mode: str, w: int, h: int) -> List[str]:
    if mode == "crop":
        return ["-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"]
    if mode == "fit":
        return ["-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"]
    return ["-filter_complex",
            f"[0:v]split=2[bg][fg];"
            f"[bg]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=luma_radius=40:luma_power=2,eq=brightness=-0.06[b];"
            f"[fg]scale={w}:{h}:force_original_aspect_ratio=decrease[f];"
            f"[b][f]overlay=(W-w)/2:(H-h)/2,setsar=1[v]",
            "-map", "[v]", "-map", "0:a?"]


def plan(p: dict, info: dict) -> List[dict]:
    """What will be made, and what is skipped and why."""
    out = []
    for pid in p["presets"]:
        pre = BY_ID.get(pid)
        if not pre:
            continue
        item = {"id": pid, "label": pre["label"], "group": pre["group"]}
        if pre["kind"] == "video":
            if not info.get("has_video"):
                item["skip"] = "Master has no video"
            elif pre.get("needsUHD") and info.get("height", 0) < 2160:
                item["skip"] = "Master is smaller than 4K"
            item["name"] = file_name(p, pre, ".mp4")
        elif pre["kind"] in ("wav", "mp3"):
            if not info.get("has_audio"):
                item["skip"] = "Master has no audio"
            item["name"] = file_name(p, pre, "." + pre["kind"])
        else:
            item["name"] = file_name(p, pre, ".jpg")
        out.append(item)
    return out


def run(session, action: str, params: dict, job: Job) -> dict:
    p = settings(params)
    if not media.have_ffmpeg():
        raise RuntimeError("Benchtop needs ffmpeg to make deliverables.")
    master = p.get("masterFile")
    rendered = False
    if not master and getattr(session, "demo", False):
        from ..demo import make_sample_media
        master = make_sample_media()["interview_a"]
    if not master and p.get("renderMaster") and session.live and action == "apply":
        master, rendered = _render_master(session, p, job), True
    if not master:
        if action == "analyze":
            return {"plan": plan(p, {"has_video": True, "has_audio": True, "height": 2160}), "master": None}
        raise RuntimeError("Pick your master file, or turn on Render master (Studio).")
    if not os.path.exists(master):
        raise FileNotFoundError(f"Can't find {master}")
    info = media.probe(master)
    if not p.get("title"):
        p["title"] = re.sub(r"(?i)[_ -]*(master|final|v\d+)$", "", os.path.splitext(os.path.basename(master))[0]) or "Master"
    items = plan(p, info)
    summary = {"master": master, "duration": round(info["duration"], 2),
               "masterSize": f"{info['width']}x{info['height']}", "plan": items}
    if action == "analyze":
        return summary

    out_dir = p.get("outputDir") or os.path.join(os.path.dirname(master), f"{_slug(p['title'])}_Deliverables_v{int(p['version'])}")
    os.makedirs(out_dir, exist_ok=True)
    todo = [i for i in items if not i.get("skip")]
    made = []
    for n, item in enumerate(todo):
        pre = BY_ID[item["id"]]
        target = os.path.join(out_dir, item["name"])
        lo, hi = 0.15 + 0.85 * n / len(todo), 0.15 + 0.85 * (n + 1) / len(todo)
        job.update(lo, f"Making {pre['label']}")
        social = pre["group"] == "Social"
        af = ["-af", "loudnorm=I=-14:TP=-1:LRA=11"] if (p.get("loudness") and social) else []
        if pre["kind"] == "video":
            vf = video_filter(p["reframe"] if social else "fit", pre["w"], pre["h"])
            maps = [] if "-map" in vf else ["-map", "0:v:0", "-map", "0:a?"]
            enc = media.h264_encoder()
            if "-crf" in enc:
                enc[enc.index("-crf") + 1] = str(pre.get("crf", 20))
            args = ["-i", master] + vf + maps + enc + ["-pix_fmt", "yuv420p", "-profile:v", "high"] + af + \
                   ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", target]
            if "-profile:v" in args and "libx264" not in enc:
                i = args.index("-profile:v")
                del args[i:i + 2]
        elif pre["kind"] == "wav":
            args = ["-i", master, "-vn", "-map", "0:a:0", "-c:a", "pcm_s24le", "-ar", "48000", target]
        elif pre["kind"] == "mp3":
            args = ["-i", master, "-vn", "-map", "0:a:0", "-c:a", "libmp3lame", "-b:a", "320k", "-ar", "48000", target]
        else:
            at = max(0.0, float(p.get("posterAt") or 0.1) * info["duration"])
            args = ["-ss", f"{at:.3f}", "-i", master, "-frames:v", "1", "-q:v", "2", target]
        media.run_ffmpeg(args, info["duration"] if pre["kind"] != "still" else 0, job.sub(lo, hi), job.cancelled)
        made.append({"label": pre["label"], "name": item["name"], "path": target,
                     "size": os.path.getsize(target) if os.path.exists(target) else 0})
    _manifest(os.path.join(out_dir, "deliverables.txt"), p, master, made)
    summary.update({"made": made, "wrote": out_dir, "kind": "folder", "renderedMaster": rendered})
    return summary


def _render_master(session, p: dict, job: Job) -> str:
    tl = session.live.read_timeline()
    title = p.get("title") or tl.name
    p["title"] = title
    out_dir = p.get("outputDir") or os.path.expanduser(os.path.join("~", "Movies", f"{_slug(title)}_Deliverables_v{int(p['version'])}"))
    os.makedirs(out_dir, exist_ok=True)
    name = f"{_slug(title)}_Master_v{int(p['version'])}"
    job.update(0.02, "Rendering the master in Resolve")
    jid = session.live.render_whole(name, out_dir, "mov", "ProRes422HQ")
    session.live.run_jobs([jid], job.sub(0.02, 0.15), job.cancelled)
    path = session.live.job_output(jid) or os.path.join(out_dir, name + ".mov")
    p["outputDir"] = out_dir
    return path


def _manifest(path: str, p: dict, master: str, made: List[dict]) -> None:
    lines = [f"{p['title']} deliverables  v{int(p['version'])}  {datetime.date.today().isoformat()}",
             f"Master: {os.path.basename(master)}", ""]
    for m in made:
        lines.append(f"{m['name']:<60} {m['size'] / 1e6:8.1f} MB   {m['label']}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
