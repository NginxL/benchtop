import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


@pytest.fixture(autouse=True)
def _isolated_data(tmp_path, monkeypatch):
    """Every test gets its own Benchtop data folder."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "data"))
    monkeypatch.setenv("BENCHTOP_DEMO_DIR", str(tmp_path / "demo"))
    monkeypatch.setenv("BENCHTOP_DATA_DIR", str(tmp_path / "data" / "benchtop"))
    monkeypatch.delenv("BENCHTOP_TEMPLATE_DIR", raising=False)
    import benchtop.demo
    import benchtop.media
    import benchtop.tools.autocolor
    benchtop.media.find_tool.cache_clear()
    benchtop.demo._LIVE = None
    benchtop.tools.autocolor._LAST.clear()
    yield


@pytest.fixture
def speech_clip(tmp_path):
    """3 s tone, 1.2 s silence, 2 s tone, 0.4 s silence, 1.5 s tone, at 24 fps, TC 01:00:00:00."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    path = str(tmp_path / "clip.mov")
    expr = "if(lt(t,3)+between(t,4.2,6.2)+gt(t,6.6),0.5*sin(2*PI*220*t),0)"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=24:d=8.1",
                    "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d=8.1",
                    "-c:v", "mpeg4", "-c:a", "pcm_s16le", "-shortest", "-metadata", "timecode=01:00:00:00", path],
                   check=True)
    return path
