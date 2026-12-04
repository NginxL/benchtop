"""ASC CDL values, applying and combining them, and writing them as files Resolve reads.

Auto Color expresses every correction it makes as a CDL (slope, offset, power, saturation) in the
working space, so a colorist sees plain primaries values on each labeled node.
"""
from __future__ import annotations

import html
import os
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

REC709_LUMA = np.array([0.2126, 0.7152, 0.0722])  # ASC CDL saturation weights


@dataclass
class CDL:
    slope: List[float] = field(default_factory=lambda: [1.0, 1.0, 1.0])
    offset: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    power: List[float] = field(default_factory=lambda: [1.0, 1.0, 1.0])
    sat: float = 1.0

    def is_identity(self, eps: float = 1e-6) -> bool:
        return (np.allclose(self.slope, 1, atol=eps) and np.allclose(self.offset, 0, atol=eps)
                and np.allclose(self.power, 1, atol=eps) and abs(self.sat - 1) < eps)

    def apply(self, img: np.ndarray) -> np.ndarray:
        out = img * np.asarray(self.slope) + np.asarray(self.offset)
        if not np.allclose(self.power, 1):
            out = np.where(out > 0, np.clip(out, 0, None) ** np.asarray(self.power), out)
        if abs(self.sat - 1) > 1e-9:
            luma = (out * REC709_LUMA).sum(axis=-1, keepdims=True)
            out = luma + self.sat * (out - luma)
        return out

    def to_dict(self) -> dict:
        r = lambda v: [round(float(x), 6) for x in v]  # noqa: E731
        return {"slope": r(self.slope), "offset": r(self.offset), "power": r(self.power), "sat": round(float(self.sat), 6)}

    def resolve_args(self, node: int) -> dict:
        """The dictionary TimelineItem.SetCDL takes."""
        f = lambda v: " ".join(f"{float(x):.6f}" for x in v)  # noqa: E731
        return {"NodeIndex": str(node), "Slope": f(self.slope), "Offset": f(self.offset), "Power": f(self.power),
                "Saturation": f"{float(self.sat):.6f}"}

    @staticmethod
    def offset_only(offsets: Sequence[float]) -> "CDL":
        return CDL(offset=[float(x) for x in offsets])

    @staticmethod
    def contrast(slope: float, pivot: float) -> "CDL":
        """Slope around a pivot (mid grey in the working space), so grey stays put."""
        return CDL(slope=[slope] * 3, offset=[pivot * (1 - slope)] * 3)


def combine(cdls: Sequence[CDL]) -> CDL:
    """One CDL equal to several applied in order. Exact while power and saturation stay at 1."""
    s = np.ones(3)
    o = np.zeros(3)
    for c in cdls:
        if not (np.allclose(c.power, 1) and abs(c.sat - 1) < 1e-9):
            raise ValueError("Only slope and offset CDLs combine exactly")
        s = s * np.asarray(c.slope)
        o = o * np.asarray(c.slope) + np.asarray(c.offset)
    return CDL(slope=list(s), offset=list(o))


# ---------------------------------------------------------------------------- files
def write_cube(path: str, fn: Callable[[np.ndarray], np.ndarray], size: int = 33, title: str = "",
               domain: tuple = (0.0, 1.0)) -> str:
    """Bake a colour function (Nx3 -> Nx3, 0..1 in) into a .cube 3D LUT."""
    lo, hi = domain
    axis = np.linspace(lo, hi, size)
    # .cube order: red changes fastest
    b, g, r = np.meshgrid(axis, axis, axis, indexing="ij")
    rgb = np.stack([r.ravel(), g.ravel(), b.ravel()], axis=-1)
    out = np.asarray(fn(rgb), dtype=np.float64)
    out = np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=0.0)
    lines = [f'TITLE "{title[:60]}"' if title else "", f"LUT_3D_SIZE {size}"]
    if domain != (0.0, 1.0):
        lines += [f"DOMAIN_MIN {lo} {lo} {lo}", f"DOMAIN_MAX {hi} {hi} {hi}"]
    lines = [ln for ln in lines if ln]
    body = "\n".join(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}" for v in out)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="ascii") as f:
        f.write("\n".join(lines) + "\n" + body + "\n")
    return path


def read_cube(path: str) -> tuple:
    size, rows = 0, []
    with open(path, encoding="ascii") as f:
        for line in f:
            t = line.split()
            if not t or t[0].startswith("#"):
                continue
            if t[0] == "LUT_3D_SIZE":
                size = int(t[1])
            elif t[0][0] in "-0123456789.":
                rows.append([float(x) for x in t[:3]])
    return size, np.array(rows)


def write_ccc(path: str, items: Dict[str, CDL]) -> str:
    """ASC ColorCorrectionCollection: one <ColorCorrection> per shot id."""
    e = html.escape
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', '<ColorCorrectionCollection xmlns="urn:ASC:CDL:v1.01">']
    for cid, c in items.items():
        d = c.to_dict()
        parts.append(f'  <ColorCorrection id="{e(cid)}">\n    <SOPNode>\n'
                     f'      <Slope>{" ".join(f"{x:.6f}" for x in d["slope"])}</Slope>\n'
                     f'      <Offset>{" ".join(f"{x:.6f}" for x in d["offset"])}</Offset>\n'
                     f'      <Power>{" ".join(f"{x:.6f}" for x in d["power"])}</Power>\n'
                     f'    </SOPNode>\n    <SatNode>\n      <Saturation>{d["sat"]:.6f}</Saturation>\n    </SatNode>\n'
                     f'  </ColorCorrection>')
    parts.append("</ColorCorrectionCollection>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    return path


def edl_comments(c: CDL) -> List[str]:
    """The *ASC_SOP / *ASC_SAT lines an EDL carries for one event."""
    d = c.to_dict()
    sop = " ".join("(" + " ".join(f"{x:.6f}" for x in d[k]) + ")" for k in ("slope", "offset", "power"))
    return [f"*ASC_SOP {sop}", f"*ASC_SAT {d['sat']:.6f}"]


def parse_ccc_ids(path: str) -> Optional[List[str]]:
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return None
    return [el.get("id") for el in root.iter() if el.tag.endswith("ColorCorrection")]
