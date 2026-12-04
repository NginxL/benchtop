"""Filler-word finder ("um", "uh", ...), running on your machine.

Uses faster-whisper (MIT) with word timestamps. The speech model (about 145 MB) downloads once,
on request, into Benchtop's data folder. Nothing is uploaded anywhere.

Speech models tend to clean up disfluencies, so the transcription is primed with a prompt full
of them; that makes "um" and "uh" come through as words with timestamps.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import threading
from typing import Callable, List, Optional

from .. import media

DEFAULT_WORDS = ["um", "uh", "umm", "uhh", "uhm", "er", "erm", "ah", "hmm", "mm"]
MODEL = "base.en"
_PRIME = "Umm, let me think like, hmm... Okay, here's what I'm, like, thinking. Uh, so, um, yeah."

_model = None
_lock = threading.Lock()


def model_dir() -> str:
    return os.path.join(media.data_dir(), "models", f"faster-whisper-{MODEL}")


def available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def model_ready() -> bool:
    d = model_dir()
    return os.path.isfile(os.path.join(d, "model.bin"))


def ready() -> bool:
    return available() and model_ready()


def status() -> dict:
    return {"available": available(), "modelReady": model_ready(), "model": MODEL, "sizeMB": 145}


def install(progress: Optional[Callable[[float], None]] = None) -> str:
    """Download the speech model once."""
    if not available():
        raise RuntimeError("The filler engine isn't in this build. From source: pip install 'benchtop-resolve[fillers]'.")
    from faster_whisper import download_model
    if progress:
        progress(0.05)
    path = download_model(MODEL, output_dir=model_dir())
    if progress:
        progress(1.0)
    return path


def _load():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(model_dir(), device="cpu", compute_type="int8")
        return _model


def norm(word: str) -> str:
    return re.sub(r"[^a-z]", "", word.lower())


def pick(words: List[dict], targets: List[str]) -> List[dict]:
    """Keep the words that are fillers. `words`: [{'word','start','end'}] relative seconds."""
    wanted = {norm(t) for t in targets if norm(t)}
    return [w for w in words if norm(w["word"]) in wanted and w["end"] > w["start"]]


def transcribe_words(path: str, start: float, length: float) -> List[dict]:
    exe = media.ffmpeg()
    if not exe:
        raise RuntimeError("ffmpeg not found")
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}",
                        "-i", path, "-map", "a:0", "-ac", "1", "-ar", "16000", wav], check=True, capture_output=True)
        segments, _ = _load().transcribe(wav, language="en", word_timestamps=True, initial_prompt=_PRIME,
                                         vad_filter=False, condition_on_previous_text=False)
        out = []
        for seg in segments:
            for w in seg.words or []:
                out.append({"word": w.word.strip(), "start": float(w.start), "end": float(w.end)})
        return out


def find(path: str, start: float, length: float, targets: List[str]) -> List[dict]:
    return pick(transcribe_words(path, start, length), targets)
