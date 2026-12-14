"""mission serve: the page + JSON API on 127.0.0.1 (tailscale serve puts it on the tailnet).

    GET  /             the page
    GET  /api/state    {server, laptop, problems}
    POST /api/push     the laptop's snapshot (header X-Mission: 1)
"""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import problems, status

PORT = 8792
WEB = Path(__file__).parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json",
         ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json"}
MAX_PUSH = 4 * 2**20


def state_dir() -> Path:
    return Path(os.environ.get("MISSION_STATE", "~/.local/state/mission-control")).expanduser()


def config() -> dict:
    path = Path(os.environ.get("MISSION_CONFIG", "~/.config/mission-control/config.json")).expanduser()
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


class Hub:
    def __init__(self, collect=status.collect, folder: Path | None = None, cache_seconds=20):
        self.collect, self.folder, self.cache_seconds = collect, folder or state_dir(), cache_seconds
        self._server, self._at, self._lock = None, 0.0, threading.Lock()

    def server(self) -> dict:
        with self._lock:
            if self._server is None or time.time() - self._at > self.cache_seconds:
                self._server, self._at = self.collect(), time.time()
            return self._server

    def laptop(self) -> dict | None:
        try:
            return json.loads((self.folder / "laptop.json").read_text())
        except (OSError, ValueError):
            return None

    def save_laptop(self, data: dict) -> None:
        if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
            raise ValueError("not a snapshot")
        data["received"] = time.time()
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / "laptop.json.tmp"
        tmp.write_text(json.dumps(data))
        tmp.replace(self.folder / "laptop.json")

    def state(self) -> dict:
        s = {"server": self.server(), "laptop": self.laptop(), "now": time.time(),
             "links": config().get("links", [])}
        s["problems"] = problems.check(s, always_on=config().get("always_on", []))
        return s


def make_server(hub: Hub, port: int = PORT, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def reply(self, code: int, obj) -> None:
            self.send(code, json.dumps(obj).encode(), "application/json")

        def allowed(self) -> bool:
            h = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            # `tailscale serve` adds this header itself for tailnet users.
            return h in ("127.0.0.1", "localhost") or bool(self.headers.get("Tailscale-User-Login"))

        def do_GET(self):
            if not self.allowed():
                return self.reply(403, {"error": "forbidden"})
            path = self.path.split("?", 1)[0]
            if path == "/api/state":
                return self.reply(200, hub.state())
            name = "index.html" if path == "/" else path.lstrip("/")
            f = WEB / name
            if "/" in name or not f.is_file():
                return self.reply(404, {"error": "not found"})
            self.send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))

        def do_POST(self):
            # The custom header keeps web pages from posting here.
            if not self.allowed() or self.headers.get("X-Mission") != "1":
                return self.reply(403, {"error": "forbidden"})
            if self.path != "/api/push":
                return self.reply(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 < length <= MAX_PUSH:
                    raise ValueError("size")
                hub.save_laptop(json.loads(self.rfile.read(length)))
            except ValueError:
                return self.reply(400, {"error": "bad request"})
            self.reply(200, {"ok": True})

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer((host, port), Handler)
