"""Stage 4: check the grade before anyone sees it. Measures the source and the grade through the
same preview display transform, so every number is a comparison, not an absolute claim.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np

from . import spaces as S
from .grade import ShotGrade, _work, mean_lab
from .perceive import ShotProfile

LEVELS = {"ok": 0, "warn": 1, "fail": 2}


def _frac(mask: np.ndarray) -> float:
    return float(np.mean(mask)) if mask.size else 0.0


def check(shot: ShotProfile, g: ShotGrade, rules: dict, mode: str) -> dict:
    q = rules.get("qc", {})
    chain = g.chain()
    src_clip = out_clip = src_crush = out_crush = oog = src_oog = 0.0
    greys = []
    for wk in _work(shot, g.working):
        sd, sg = S.display_rec709(wk, g.working)
        od, og = S.display_rec709(chain.apply(wk), g.working)
        src_clip += _frac(np.any(sd >= 0.995, axis=-1))
        out_clip += _frac(np.any(od >= 0.995, axis=-1))
        src_crush += _frac(np.all(sd <= 0.004, axis=-1))
        out_crush += _frac(np.all(od <= 0.004, axis=-1))
        oog += _frac(og)
        src_oog += _frac(sg)
        lum = (od @ np.array([0.2126, 0.7152, 0.0722])).ravel()
        greys.append(float(np.percentile(lum, float(rules.get("balance", {}).get("low_key_anchor_pct", 98))) if g.low_key else np.median(lum)))
    n = max(1, len(shot.frames))
    src_clip, out_clip, src_crush, out_crush, oog, src_oog = (v / n for v in (src_clip, out_clip, src_crush, out_crush, oog, src_oog))
    grey = float(np.median(greys)) if greys else 0.0
    checks: List[dict] = []

    def add(name, level, value, note):
        checks.append({"check": name, "level": level, "value": value, "note": note})

    tol = float(q.get("clip_tolerance", 0.005))
    lvl = "fail" if out_clip - src_clip > tol * 4 else "warn" if out_clip - src_clip > tol else "ok"
    add("Highlights", lvl, round(out_clip * 100, 2), f"{out_clip * 100:.1f}% clipped (source {src_clip * 100:.1f}%)")
    tol = float(q.get("crush_tolerance", 0.005))
    lvl = "fail" if out_crush - src_crush > tol * 4 else "warn" if out_crush - src_crush > tol else "ok"
    add("Shadows", lvl, round(out_crush * 100, 2), f"{out_crush * 100:.1f}% crushed (source {src_crush * 100:.1f}%)")
    lvl = "warn" if oog - src_oog > float(q.get("gamut_warn", 0.02)) else "ok"
    add("Gamut", lvl, round(oog * 100, 2), f"{oog * 100:.1f}% outside Rec.709 (source {src_oog * 100:.1f}%)")
    if g.low_key:
        lo, hi = float(q.get("key_low", 0.42)), float(q.get("key_high", 0.78))
        lvl = "ok" if lo <= grey <= hi else "warn"
        add("Exposure", lvl, round(grey, 3), f"Low key kept, subject at {grey * 100:.0f}% of display")
    else:
        lo, hi = float(q.get("grey_low", 0.33)), float(q.get("grey_high", 0.55))
        lvl = "ok" if lo <= grey <= hi else "warn"
        add("Exposure", lvl, round(grey, 3), f"Middle at {grey * 100:.0f}% of display")
    if g.nr != "off":
        if mode == "free":
            add("Noise", "warn", round(shot.noise_cv10, 2), f"Noise {shot.noise_cv10:.1f}: {g.nr} NR recommended (Resolve Studio)")
        else:
            add("Noise", "ok", round(shot.noise_cv10, 2), f"Noise {shot.noise_cv10:.1f}: {g.nr} NR on node 01")
    else:
        add("Noise", "ok", round(shot.noise_cv10, 2), f"Noise {shot.noise_cv10:.1f}: no NR needed")
    worst = max((c["level"] for c in checks), key=lambda x: LEVELS[x], default="ok")
    return {"status": worst, "checks": checks, "grey": grey}


def scene_match(shots: List[ShotProfile], grades: Dict[str, ShotGrade], groups: List[List[str]], rules: dict,
                reports: Dict[str, dict]) -> None:
    q = rules.get("qc", {})
    by_key = {s.key: s for s in shots}
    for grp in groups:
        if len(grp) < 2:
            continue
        labs = {k: mean_lab(by_key[k], grades[k]) for k in grp}
        ref = np.median(np.stack(list(labs.values())), axis=0)
        for k in grp:
            de = float(S.delta_e2000(ref, labs[k]))
            lvl = "fail" if de > float(q.get("match_fail_de", 8)) else "warn" if de > float(q.get("match_warn_de", 4)) else "ok"
            reports[k]["checks"].append({"check": "Scene match", "level": lvl, "value": round(de, 2),
                                         "note": f"ΔE {de:.1f} from the scene average ({len(grp)} shots)"})
            if LEVELS[lvl] > LEVELS[reports[k]["status"]]:
                reports[k]["status"] = lvl


def soften(g: ShotGrade, report: dict) -> bool:
    """One automatic retry for a failing shot: ease contrast and exposure. True if anything changed."""
    failing = {c["check"] for c in report["checks"] if c["level"] == "fail"}
    if not failing & {"Highlights", "Shadows"}:
        return False
    from .cdl import CDL
    per_stop = S.log_offset_per_stop(g.working)
    g.slope = 1.0 + (g.slope - 1.0) * 0.4
    pivot = float(S.CURVES[S.WORKING[g.working]["curve"]][1](np.array(0.18)))
    g.nodes["CONTRAST"] = CDL.contrast(g.slope, pivot)
    if "Highlights" in failing and g.exposure_stops > 0:
        g.exposure_stops *= 0.6
    if "Shadows" in failing and g.exposure_stops < 0:
        g.exposure_stops *= 0.6
    g.nodes["BALANCE"] = CDL.offset_only([(g.exposure_stops + s) * per_stop for s in g.wb_stops])
    g.notes.append("Eased once after QC flagged clipping")
    return True
