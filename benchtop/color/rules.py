"""The Auto Color rulebook: rules.toml shipped with Benchtop, plus your own overrides."""
from __future__ import annotations

import copy
import os
import tomllib

from .. import media

BUILTIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules.toml")


def user_rules_path() -> str:
    return os.path.join(media.data_dir(), "rules.toml")


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if k == "camera" and isinstance(v, list):
            # your camera entries go first, and replace a built-in one with the same id
            ids = {c.get("id") for c in v}
            out["camera"] = list(v) + [c for c in out.get("camera", []) if c.get("id") not in ids]
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load(extra_path: str = "") -> dict:
    with open(BUILTIN, "rb") as f:
        rules = tomllib.load(f)
    for p in (user_rules_path(), extra_path):
        if p and os.path.isfile(p):
            with open(p, "rb") as f:
                rules = _merge(rules, tomllib.load(f))
    return rules


def noise_level(rules: dict, sigma_cv10: float, bit_depth: int) -> str:
    """off | light | medium, from the measured noise and the source's bit depth."""
    nz = rules.get("noise", {})
    depth = str(min((8, 10, 12), key=lambda d: abs(d - bit_depth)))
    if sigma_cv10 >= float(nz.get("medium", {}).get(depth, 99)):
        return "medium"
    if sigma_cv10 >= float(nz.get("light", {}).get(depth, 99)):
        return "light"
    return "off"
