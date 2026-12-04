"""Record the README walkthrough (docs/images/demo.gif and demo.mp4) from demo mode.

    python scripts/demo_video.py
"""
from __future__ import annotations

import asyncio
import glob
import os
import shutil
import socket
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "images")
W, H = 1320, 860

CURSOR = """
(() => {
  const c = document.createElement('div');
  c.id = '__cursor';
  c.style.cssText = 'position:fixed;left:0;top:0;width:22px;height:22px;z-index:99999;pointer-events:none;transition:transform .08s linear';
  c.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22"><path d="M4 2.5l15 8.6-6.7 1.6-3.2 6.3z" fill="#fff" stroke="#000" stroke-width="1.2" stroke-linejoin="round"/></svg>';
  document.body.appendChild(c);
  const ring = document.createElement('div');
  ring.style.cssText = 'position:fixed;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;border:2px solid rgba(95,210,255,.9);z-index:99998;pointer-events:none;opacity:0;transform:scale(.4)';
  document.body.appendChild(ring);
  addEventListener('mousemove', e => { c.style.transform = `translate(${e.clientX - 3}px, ${e.clientY - 2}px)`; }, true);
  addEventListener('mousedown', e => {
    ring.style.left = e.clientX + 'px'; ring.style.top = e.clientY + 'px';
    ring.animate([{opacity: 1, transform: 'scale(.4)'}, {opacity: 0, transform: 'scale(1.4)'}], {duration: 450, easing: 'ease-out'});
  }, true);
})();
"""


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


async def record(chrome, tmp):
    from playwright.async_api import async_playwright
    port = free_port()
    env = dict(os.environ)
    if os.environ.get("SHOT_HOME"):
        env["HOME"] = os.environ["SHOT_HOME"]
    proc = subprocess.Popen([sys.executable, "-m", "benchtop", "--demo", "--serve-only", "--port", str(port)], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    proc.stdout.readline()
    try:
        async with async_playwright() as p:
            b = await (p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch())
            ctx = await b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                                      record_video_dir=tmp, record_video_size={"width": W, "height": H})
            pg = await ctx.new_page()
            await pg.goto(f"http://127.0.0.1:{port}/")
            await pg.evaluate("localStorage.clear()")
            await pg.reload()
            await pg.wait_for_timeout(900)
            await pg.evaluate(CURSOR)
            pos = [700, 450]
            await pg.mouse.move(*pos)

            async def go(selector, click=True, pause=350):
                box = await pg.locator(selector).first.bounding_box()
                x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
                await pg.mouse.move(x, y, steps=22)
                pos[:] = [x, y]
                await pg.wait_for_timeout(pause)
                if click:
                    await pg.mouse.down()
                    await pg.wait_for_timeout(70)
                    await pg.mouse.up()

            async def wait_job():
                await pg.wait_for_timeout(300)
                for _ in range(400):
                    if await pg.locator("#job").is_hidden():
                        break
                    await pg.wait_for_timeout(100)

            await pg.wait_for_timeout(600)
            await go('[data-bind="silence.preset"][data-value="tight"]')
            await pg.wait_for_timeout(500)
            await go('[data-run="analyze"][data-tool="silence"]')
            await wait_job()
            await pg.wait_for_timeout(2600)

            await go('[data-action="tool"][data-tool="vfx"]')
            await pg.wait_for_timeout(600)
            await go('[data-run="apply"][data-tool="vfx"]')
            await wait_job()
            await pg.wait_for_timeout(2600)

            await go('[data-action="tool"][data-tool="deliver"]')
            await pg.wait_for_timeout(500)
            await go('[data-action="fmt"][data-id="feed_4x5"]')
            await pg.wait_for_timeout(250)
            await go('[data-action="fmt"][data-id="mp3"]')
            await pg.wait_for_timeout(250)
            await go('[data-run="analyze"][data-tool="deliver"]')
            await wait_job()
            await pg.wait_for_timeout(2200)

            await go('[data-action="tool"][data-tool="doctor"]')
            await pg.wait_for_timeout(500)
            await go('[data-run="scan"][data-tool="doctor"]')
            await wait_job()
            await pg.wait_for_timeout(2600)
            await ctx.close()
            await b.close()
    finally:
        proc.terminate()
    return glob.glob(os.path.join(tmp, "*.webm"))[0]


def main():
    chrome = os.environ.get("CHROME")
    tmp = tempfile.mkdtemp()
    webm = asyncio.run(record(chrome, tmp))
    os.makedirs(OUT, exist_ok=True)
    mp4 = os.path.join(OUT, "demo.mp4")
    gif = os.path.join(OUT, "demo.gif")
    # trim the blank first second of page load
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.2", "-i", webm, "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf",
                    "fps=10,scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                    "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", gif], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("wrote", gif, os.path.getsize(gif) // 1024, "KB;", mp4, os.path.getsize(mp4) // 1024, "KB")


if __name__ == "__main__":
    main()
