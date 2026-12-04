"""Rebuild docs/images/banner.png and social-preview.png from docs/brand and the hub screenshots.

    python scripts/screenshots.py     # first, so the hub screenshots are current
    python scripts/brand.py
"""
from __future__ import annotations

import asyncio
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "images")
BRAND = os.path.join(ROOT, "docs", "brand")
FONTS = os.path.join(ROOT, "benchtop", "ui", "fonts")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def tile():
    svg = read(os.path.join(BRAND, "icon-small.svg"))
    return svg.replace('viewBox="0 0 1024 1024" width="1024" height="1024"', 'viewBox="100 100 824 824" style="width:100%;height:100%;display:block"')


def page(w, h, body, css):
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:Outfit;font-weight:400;src:url(file://{FONTS}/outfit-latin-400-normal.woff2)}}
@font-face{{font-family:Outfit;font-weight:500;src:url(file://{FONTS}/outfit-latin-500-normal.woff2)}}
@font-face{{font-family:Outfit;font-weight:600;src:url(file://{FONTS}/outfit-latin-600-normal.woff2)}}
@font-face{{font-family:JB;font-weight:400;src:url(file://{FONTS}/jetbrains-mono-latin-400-normal.woff2)}}
*{{box-sizing:border-box;margin:0}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:#07080f;color:#e8ebf1;font-family:Outfit,sans-serif}}
.bg{{position:absolute;inset:0;background:
  radial-gradient(900px 520px at 88% 0%,rgba(0,174,239,.20),transparent 70%),
  radial-gradient(700px 500px at 0% 100%,rgba(10,116,201,.14),transparent 70%),#07080f}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(rgba(0,174,239,.055) 1px,transparent 1px),linear-gradient(90deg,rgba(0,174,239,.055) 1px,transparent 1px);
  background-size:40px 40px;-webkit-mask-image:linear-gradient(100deg,transparent 30%,#000 80%);mask-image:linear-gradient(100deg,transparent 30%,#000 80%)}}
.accent{{color:#5fd2ff}}
.chip{{display:inline-flex;align-items:center;gap:12px;padding:14px 26px;border-radius:999px;background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.12);font-size:30px;font-weight:500;white-space:nowrap}}
.chip i{{width:10px;height:10px;border-radius:50%;background:#00aeef}}
.mono{{font-family:JB,monospace;color:#7d8794;letter-spacing:.02em}}
.mono b{{font-weight:400;color:#5fd2ff}}
.shot{{position:absolute;border-radius:28px;border:1px solid rgba(255,255,255,.14);box-shadow:0 60px 120px -30px rgba(0,0,0,.9),0 0 0 1px rgba(0,174,239,.12);transform:perspective(2600px) rotateY(-9deg) rotateX(3deg);transform-origin:left center}}
{css}</style><div class="bg"></div><div class="grid"></div>{body}"""


def banner():
    icon = tile()
    wm = read(os.path.join(BRAND, "wm-dark-line.svg"))
    chips = "".join(f'<span class="chip"><i></i>{t}</span>' for t in
                    ("Silence &amp; filler cutter", "VFX pull list", "Deliverables pack", "Media doctor", "Auto Color"))
    body = f"""
<div style="position:absolute;left:130px;top:104px;display:flex;align-items:center;gap:40px"><div style="width:176px;height:176px">{icon}</div>
 <div style="height:128px">{wm.replace('<svg ', '<svg style="height:128px;width:auto" ', 1)}</div></div>
<div style="position:absolute;left:130px;top:340px;font-size:68px;font-weight:500;letter-spacing:-.02em">The free toolkit for <span class="accent">DaVinci Resolve</span></div>
<div style="position:absolute;left:130px;top:470px;width:1180px;display:flex;flex-wrap:wrap;gap:20px">{chips}</div>
<div class="mono" style="position:absolute;left:130px;top:760px;font-size:28px">Studio <b>live</b> · Free via <b>timeline files</b> · macOS · Windows · Linux · MIT</div>
<div class="shot" style="left:1380px;top:96px;width:1500px;height:900px;overflow:hidden"><img src="file://{IMG}/color-applied.png" style="position:absolute;width:1500px;left:0;top:-300px"></div>"""
    return page(2560, 880, body, "")


def social():
    icon = tile()
    wm = read(os.path.join(BRAND, "wm-dark-line.svg"))
    body = f"""
<div style="position:absolute;left:64px;top:64px;width:140px;height:140px">{icon}</div>
<div style="position:absolute;left:64px;top:232px;height:92px">{wm.replace('<svg ', '<svg style="height:92px;width:auto" ', 1)}</div>
<div style="position:absolute;left:64px;top:360px;font-size:40px;font-weight:500;line-height:1.2;letter-spacing:-.01em">The free toolkit<br>for <span class="accent">DaVinci Resolve</span></div>
<div class="mono" style="position:absolute;left:64px;top:548px;font-size:19px">Auto Color · Silence cutter · VFX pull list<br>Deliverables · Media doctor · MIT</div>
<div class="shot" style="left:600px;top:96px;width:760px;height:430px;overflow:hidden;border-radius:18px"><img src="file://{IMG}/color-applied.png" style="position:absolute;width:1180px;left:-393px;top:-340px"></div>"""
    return page(1280, 640, body, "")


async def main(chrome):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=chrome) if chrome else await p.chromium.launch()
        for name, html, (w, h) in (("banner.png", banner(), (2560, 880)), ("social-preview.png", social(), (1280, 640))):
            pg = await b.new_page(viewport={"width": w, "height": h})
            tmp = os.path.join(IMG, "_tmp.html")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(html)
            await pg.goto("file://" + tmp)
            await pg.wait_for_timeout(600)
            await pg.screenshot(path=os.path.join(IMG, name))
            os.remove(tmp)
            await pg.close()
        await b.close()


if __name__ == "__main__":
    asyncio.run(main(os.environ.get("CHROME")))
