"""Stages 2 and 3: decide what each shot needs and express it as CDLs on labeled nodes.

AC-0 uses plain math, no trained model:
  BALANCE   exposure to a target grey, plus white balance from near-neutral midtones
  CONTRAST  slope around mid grey, nudging the shot's spread toward a natural range
  MATCH     small offsets that pull shots of one scene toward their shared average
Every value is a CDL in the working space (DaVinci Intermediate or ACEScct), where an offset is an
exact exposure change in stops.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from . import spaces as S
from .cdl import CDL, combine
from .perceive import ShotProfile
from .rules import noise_level

NODE_LABELS = ["NR", "INPUT CST", "BALANCE", "CONTRAST", "MATCH", "SKIN", "LOOK", "COLORIST", "OUTPUT CST"]


@dataclass
class ShotGrade:
    key: str
    working: str
    curve: str
    gamut: str
    nr: str = "off"
    exposure_stops: float = 0.0
    wb_stops: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    slope: float = 1.0
    match_stops: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    nodes: Dict[str, CDL] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    low_key: bool = False

    def chain(self) -> CDL:
        return combine([self.nodes[k] for k in ("BALANCE", "CONTRAST", "MATCH") if k in self.nodes])

    def to_dict(self) -> dict:
        return {"key": self.key, "working": self.working, "nr": self.nr, "exposure": round(self.exposure_stops, 2),
                "wb": [round(x, 2) for x in self.wb_stops], "contrast": round(self.slope, 3),
                "match": [round(x, 2) for x in self.match_stops], "notes": self.notes, "lowKey": self.low_key,
                "nodes": {k: v.to_dict() for k, v in self.nodes.items()}}


def _work(shot: ShotProfile, working: str) -> List[np.ndarray]:
    cam = shot.camera
    return [S.to_working(f, cam["curve"], cam["gamut"], working) for f in shot.frames]


def _luma_lin(work: np.ndarray, working: str) -> np.ndarray:
    lin = S.working_to_linear(work, working)
    return lin @ S.luminance_weights(S.WORKING[working]["gamut"])


def balance(shot: ShotProfile, rules: dict, working: str, strength: float = 1.0) -> ShotGrade:
    cam = shot.camera
    g = ShotGrade(key=shot.key, working=working, curve=cam["curve"], gamut=cam["gamut"])
    g.nr = noise_level(rules, shot.noise_cv10, shot.bit_depth)
    b = rules.get("balance", {})
    per_stop = S.log_offset_per_stop(working)
    work = _work(shot, working)
    lin = np.concatenate([S.working_to_linear(w, working).reshape(-1, 3) for w in work])
    wts = S.luminance_weights(S.WORKING[working]["gamut"])
    y = lin @ wts

    # exposure: log-average of the shot without its extremes
    lo, hi = np.percentile(y, 3), np.percentile(y, 97)
    yc = np.clip(y, max(lo, 1e-5), max(hi, 2e-5))
    mid = float(np.exp(np.mean(np.log(yc))))
    target = float(b.get("target_grey", 0.18))
    gain = float(b.get("exposure_strength", 0.8)) * strength
    dark = float(np.mean(y < target / 8))
    if dark > float(b.get("low_key_dark_fraction", 0.45)):
        # low key: expose for the lit subject, not the average, so the shadows stay where they were put
        g.low_key = True
        anchor = float(np.percentile(y, float(b.get("low_key_anchor_pct", 98))))
        stops = np.log2(float(b.get("low_key_target", 0.18)) / max(anchor, 1e-5)) * gain
        klim = float(b.get("low_key_limit_stops", 1.0))
        stops = float(np.clip(stops, -klim, klim))
        g.notes.append("Low key: exposed for the lit subject, shadows kept")
    else:
        stops = np.log2(target / max(mid, 1e-5)) * gain
    lim = float(b.get("max_exposure_stops", 2.0))
    if abs(stops) >= lim:
        g.notes.append(f"Exposure correction capped at {lim:g} stops")
    g.exposure_stops = float(np.clip(stops, -lim, lim))

    # white balance: weighted grey world over midtones, near-neutral pixels count most
    m = (y > mid / 4) & (y < min(mid * 4, hi))
    px = np.clip(lin[m], 1e-6, None) if m.sum() > 500 else np.clip(lin, 1e-6, None)
    mx, mn = px.max(axis=1), px.min(axis=1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    w = np.exp(-((sat / 0.18) ** 2))
    mean = (px * w[:, None]).sum(axis=0) / max(w.sum(), 1e-9)
    gains = mean[1] / np.maximum(mean, 1e-9)
    st = np.log2(gains) * float(b.get("wb_strength", 0.85)) * strength
    wlim = float(b.get("max_wb_stops", 1.0))
    st = np.clip(st, -wlim, wlim)
    st -= np.log2(float(np.dot(wts, 2.0 ** st)))         # white balance doesn't change brightness
    if np.max(np.abs(st)) > 0.6:
        g.notes.append("Strong colour cast corrected; check mixed lighting")
    g.wb_stops = [float(x) for x in st]
    g.nodes["BALANCE"] = CDL.offset_only([(g.exposure_stops + s) * per_stop for s in st])

    # contrast around mid grey
    c = rules.get("contrast", {})
    balanced = [g.nodes["BALANCE"].apply(wk) for wk in work]
    yb = np.concatenate([_luma_lin(wk, working).ravel() for wk in balanced])
    yb = np.clip(yb, 1e-5, None)
    spread = float(np.log2(np.percentile(yb, 95)) - np.log2(np.percentile(yb, 5)))
    want = float(c.get("target_spread_stops", 6.5))
    slope = (want / max(spread, 0.5)) ** (float(c.get("strength", 0.35)) * strength)
    g.slope = float(np.clip(slope, float(c.get("min_slope", 0.9)), float(c.get("max_slope", 1.15))))
    pivot = float(S.CURVES[S.WORKING[working]["curve"]][1](np.array(0.18)))
    g.nodes["CONTRAST"] = CDL.contrast(g.slope, pivot)
    g.nodes["MATCH"] = CDL()
    return g


def scene_groups(shots: List[ShotProfile], grades: Dict[str, ShotGrade], rules: dict) -> List[List[str]]:
    """Consecutive shots (timeline order, per track) whose balanced look is close count as one scene."""
    thr = float(rules.get("match", {}).get("group_delta_e", 9.0))
    groups: List[List[str]] = []
    labs = {}
    for s in shots:
        if s.key in grades:
            labs[s.key] = mean_lab(s, grades[s.key])
    order = sorted((s for s in shots if s.key in grades), key=lambda s: (s.track, s.rec_in))
    for s in order:
        if groups and labs[groups[-1][0]] is not None and s.track == _track_of(shots, groups[-1][0]):
            anchor = np.median(np.stack([labs[k] for k in groups[-1]]), axis=0)
            if float(S.delta_e2000(anchor, labs[s.key])) < thr:
                groups[-1].append(s.key)
                continue
        groups.append([s.key])
    return groups


def _track_of(shots, key):
    return next(s.track for s in shots if s.key == key)


def mean_lab(shot: ShotProfile, g: ShotGrade, cdl: Optional[CDL] = None) -> np.ndarray:
    chain = cdl or g.chain()
    labs = []
    for wk in _work(shot, g.working):
        disp, _ = S.display_rec709(chain.apply(wk), g.working)
        labs.append(S.srgb_display_to_lab(disp).reshape(-1, 3).mean(axis=0))
    return np.mean(labs, axis=0)


def match(shots: List[ShotProfile], grades: Dict[str, ShotGrade], rules: dict, strength: float = 1.0) -> List[List[str]]:
    mr = rules.get("match", {})
    groups = scene_groups(shots, grades, rules)
    by_key = {s.key: s for s in shots}
    for grp in groups:
        if len(grp) < 2:
            continue
        means = {}
        for k in grp:
            g = grades[k]
            vals = [combine([g.nodes["BALANCE"], g.nodes["CONTRAST"]]).apply(wk) for wk in _work(by_key[k], g.working)]
            means[k] = np.median(np.concatenate([v.reshape(-1, 3) for v in vals]), axis=0)
        target = np.median(np.stack(list(means.values())), axis=0)
        for k in grp:
            g = grades[k]
            per_stop = S.log_offset_per_stop(g.working)
            lim = float(mr.get("max_offset_stops", 0.5)) * per_stop
            off = np.clip((target - means[k]) * float(mr.get("strength", 0.7)) * strength, -lim, lim)
            g.nodes["MATCH"] = CDL.offset_only(off)
            g.match_stops = [float(x / per_stop) for x in off]
    return groups
