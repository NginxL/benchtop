"""Refresh the README screenshots from demo mode.

    pip install playwright && python -m playwright install chromium
    python scripts/screenshots.py            # writes docs/images/*.png

Starts Benchtop in demo mode, runs each tool for real on the sample project, and captures the hub.
"""
from __future__ import annotations

import asyncio
import os
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("SHOT_OUT") or os.path.join(ROOT, "docs", "images")
W, H = 1320, 860


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


async def wait_job(pg, timeout=240):
    await pg.wait_for_timeout(300)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if await pg.locator("#job").is_hidden():
            return
        await pg.wait_for_timeout(300)


async def main(chrome: str | None):
    from playwright.async_api import async_playwright
    os.makedirs(OUT, exist_ok=True)
    port = free_port()
    env = dict(os.environ)
    # Optional: make demo paths look like a real edit bay in the screenshots
    if os.environ.get("SHOT_HOME"):
        env["HOME"] = os.environ["SHOT_HOME"]
    proc = subprocess.Popen([sys.executable, "-m", "benchtop", "--demo", "--serve-only", "--port", str(port)], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    proc.stdout.readline()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=chrome) if chrome else await p.chromium.launch()
            pg = await b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await pg.goto(f"http://127.0.0.1:{port}/")
            await pg.evaluate("localStorage.clear()")
            await pg.reload()
            await pg.wait_for_timeout(1200)

            async def tool(n):
                await pg.click(f'[data-action="tool"][data-tool="{n}"]')
                await pg.wait_for_timeout(400)

            async def run(n, action):
                await pg.click(f'[data-action="run"][data-tool="{n}"][data-run="{action}"]')
                await wait_job(pg)
                await pg.wait_for_timeout(900)
                await pg.evaluate("document.querySelector('#view').scrollTo(0,0)")
                await pg.wait_for_timeout(200)

            await tool("silence")
            await pg.screenshot(path=os.path.join(OUT, "hub-empty.png"))
            await run("silence", "analyze")
            await pg.screenshot(path=os.path.join(OUT, "silence.png"))

            await tool("vfx")
            await run("vfx", "analyze")
            await pg.screenshot(path=os.path.join(OUT, "vfx-shots.png"))
            await run("vfx", "apply")
            await pg.screenshot(path=os.path.join(OUT, "vfx.png"))

            await tool("deliver")
            await run("deliver", "analyze")
            await pg.screenshot(path=os.path.join(OUT, "deliver-plan.png"))
            await run("deliver", "apply")
            await pg.screenshot(path=os.path.join(OUT, "deliver.png"))

            await tool("doctor")
            await run("doctor", "scan")
            await pg.screenshot(path=os.path.join(OUT, "doctor.png"))

            await tool("color")
            await run("color", "analyze")
            await pg.screenshot(path=os.path.join(OUT, "color.png"))
            await run("color", "apply")
            await pg.screenshot(path=os.path.join(OUT, "color-applied.png"))

            await pg.click('[data-action="settings"]')
            await pg.wait_for_timeout(700)
            await pg.screenshot(path=os.path.join(OUT, "settings.png"))
            await b.close()
            if errors:
                print("page errors:", *errors, sep="\n  ")
                return 1
    finally:
        proc.terminate()
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(os.environ.get("CHROME"))))
