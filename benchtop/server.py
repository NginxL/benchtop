"""The hub's local server: serves the UI and a small JSON API on 127.0.0.1.

Every API call must carry the per-launch token (header X-Benchtop-Token). Web pages from other
origins can't set that header without a CORS preflight, which this server never approves.
"""
from __future__ import annotations

import json
import mimetypes
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import urlparse

from . import __version__, dialogs, integration, tools
from .jobs import JobRunner
from .session import Session

UI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")


class Hub:
    def __init__(self, session: Session):
        self.session = session
        self.jobs = JobRunner()
        self.token = secrets.token_urlsafe(18)
        self.last_ping = time.time()
        self.on_focus = None
        self.allowed_roots = set()   # folders the hub may show files from (tool outputs)

    def _register(self, result):
        for key in ("wrote",):
            p = (result or {}).get(key)
            if isinstance(p, str) and p:
                self.allowed_roots.add(os.path.realpath(p if os.path.isdir(p) else os.path.dirname(p)))
        return result

    def file_allowed(self, path: str) -> bool:
        real = os.path.realpath(path)
        return os.path.isfile(real) and any(real.startswith(r + os.sep) for r in self.allowed_roots)

    # -------------------------------------------------------------- API
    def api(self, method: str, path: str, body: dict) -> dict:
        parts = [p for p in path.split("/") if p][1:]  # drop "api"
        if not parts:
            return {"version": __version__}
        head = parts[0]
        if head == "ping":
            self.last_ping = time.time()
            return {"ok": True}
        if head == "status":
            return self.session.status()
        if head == "connect":
            self.session.refresh()
            return self.session.status()
        if head == "meta":
            meta = tools.meta()
            if self.session.demo:
                from .demo import demo_dir
                meta["doctor"]["searchFolders"] = [demo_dir()]
            return {"tools": meta, "menu": integration.status()}
        if head == "tools" and len(parts) == 3 and method == "POST":
            name, action = parts[1], parts[2]
            job = self.jobs.start(name, action, lambda j: self._register(tools.run(name, self.session, action, body, j)))
            return job.to_dict()
        if head == "jobs" and len(parts) >= 2:
            job = self.jobs.get(parts[1])
            if not job:
                raise KeyError("No such job")
            if len(parts) == 3 and parts[2] == "cancel":
                job.cancel()
            return job.to_dict()
        if head == "pick":
            path = dialogs.pick(body.get("kind", "file"), body.get("title", "Choose"), body.get("types"), body.get("start", ""))
            return {"path": path}
        if head == "reveal":
            return {"ok": dialogs.reveal(body.get("path", ""))}
        if head == "open":
            url = str(body.get("url", ""))
            if not url.startswith("https://github.com/"):
                raise KeyError("Only GitHub links open from here")
            import webbrowser
            webbrowser.open(url)
            return {"ok": True}
        if head == "menu":
            if method == "POST":
                integration.install() if body.get("install", True) else integration.remove()
            return integration.status()
        if head == "engines" and len(parts) == 3 and parts[2] == "install" and parts[1] == "fillers":
            from .tools import fillers
            job = self.jobs.start("fillers", "install", lambda j: {"path": fillers.install(j.sub(0, 1))})
            return job.to_dict()
        if head == "focus":
            if self.on_focus:
                self.on_focus()
            return {"ok": True}
        raise KeyError(f"Unknown endpoint {path}")


def make_handler(hub: Hub):
    class Handler(BaseHTTPRequestHandler):
        server_version = "Benchtop"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet
            pass

        def _send(self, code: int, data: bytes, ctype: str, extra: Optional[dict] = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, default=str).encode(), "application/json")

        def _authorized(self) -> bool:
            return secrets.compare_digest(self.headers.get("X-Benchtop-Token", ""), hub.token)

        def _handle_api(self, method: str):
            if not self._authorized():
                return self._json(403, {"error": "forbidden"})
            body = {}
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                except json.JSONDecodeError:
                    return self._json(400, {"error": "bad json"})
            try:
                self._json(200, hub.api(method, urlparse(self.path).path, body))
            except KeyError as e:
                self._json(404, {"error": str(e).strip("'")})
            except Exception as e:  # noqa: BLE001
                self._json(500, {"error": str(e)})

        def do_POST(self):  # noqa: N802
            if self.path.startswith("/api/"):
                return self._handle_api("POST")
            self._json(404, {"error": "not found"})

        def do_GET(self):  # noqa: N802
            path = urlparse(self.path).path
            if path.startswith("/api/"):
                return self._handle_api("GET")
            if path == "/file":
                from urllib.parse import parse_qs
                q = parse_qs(urlparse(self.path).query)
                tok, fp = (q.get("t") or [""])[0], (q.get("p") or [""])[0]
                if not secrets.compare_digest(tok, hub.token) or not hub.file_allowed(fp):
                    return self._json(403, {"error": "forbidden"})
                ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), ctype)
            if path in ("/", "/index.html"):
                with open(os.path.join(UI_DIR, "index.html"), "rb") as f:
                    page = f.read().replace(b"__BENCHTOP_TOKEN__", hub.token.encode())
                return self._send(200, page, "text/html; charset=utf-8",
                                  {"Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; script-src 'self'"})
            full = os.path.normpath(os.path.join(UI_DIR, path.lstrip("/")))
            if not full.startswith(UI_DIR) or not os.path.isfile(full):
                return self._json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if full.endswith(".woff2"):
                ctype = "font/woff2"
            with open(full, "rb") as f:
                self._send(200, f.read(), ctype)

    return Handler


def serve(hub: Hub, port: int = 0) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(hub))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True, name="benchtop-http").start()
    return httpd
