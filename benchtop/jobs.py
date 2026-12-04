"""Background jobs with progress, so the hub never freezes while a tool works."""
from __future__ import annotations

import threading
import time
import traceback
import uuid
from typing import Any, Callable, Dict, List, Optional


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, tool: str, action: str):
        self.id = uuid.uuid4().hex[:10]
        self.tool, self.action = tool, action
        self.state = "running"          # running | done | error | cancelled
        self.progress = 0.0
        self.message = "Starting"
        self.logs: List[str] = []
        self.result: Optional[dict] = None
        self.error: Optional[str] = None
        self.started = time.time()
        self._cancel = threading.Event()
        self._lock = threading.Lock()

    # tools call these
    def update(self, progress: Optional[float] = None, message: Optional[str] = None) -> None:
        with self._lock:
            if progress is not None:
                self.progress = max(0.0, min(1.0, float(progress)))
            if message:
                self.message = message
        self.check()

    def log(self, line: str) -> None:
        with self._lock:
            self.logs.append(line)
            del self.logs[:-200]

    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def check(self) -> None:
        if self._cancel.is_set():
            raise Cancelled()

    def sub(self, lo: float, hi: float) -> Callable[[float], None]:
        """A progress callback mapped into [lo, hi] of this job."""
        return lambda f: self.update(lo + (hi - lo) * max(0.0, min(1.0, f)))

    def cancel(self) -> None:
        self._cancel.set()

    def to_dict(self) -> dict:
        with self._lock:
            return {"id": self.id, "tool": self.tool, "action": self.action, "state": self.state,
                    "progress": round(self.progress, 4), "message": self.message, "logs": list(self.logs[-30:]),
                    "result": self.result, "error": self.error, "elapsed": round(time.time() - self.started, 1)}


class JobRunner:
    def __init__(self):
        self.jobs: Dict[str, Job] = {}

    def start(self, tool: str, action: str, fn: Callable[[Job], Any]) -> Job:
        job = Job(tool, action)
        self.jobs[job.id] = job

        def run():
            try:
                job.result = fn(job) or {}
                job.state, job.progress, job.message = "done", 1.0, "Done"
            except Cancelled:
                job.state, job.message = "cancelled", "Cancelled"
            except Exception as e:  # noqa: BLE001 - surfaced to the hub
                job.state, job.error, job.message = "error", str(e) or e.__class__.__name__, "Failed"
                job.log(traceback.format_exc(limit=4))

        threading.Thread(target=run, daemon=True, name=f"benchtop-{tool}-{action}").start()
        return job

    def get(self, job_id: str) -> Optional[Job]:
        return self.jobs.get(job_id)
