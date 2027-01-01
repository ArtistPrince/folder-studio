"""The small local web server behind the window.

It listens on this PC only. Every request that reads or changes anything needs
the random key made at start-up, so web pages open in a browser can't use it.
"""
import base64
import hmac
import json
import os
import secrets
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from folders import Refused, Studio

UI = Path(__file__).parent / "ui"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2"}
MAX_BODY = 200 * 1024 * 1024


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"  # there it would let another app share the port

    def __init__(self, studio=None, start=None, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.studio = studio or Studio()
        self.start = start
        self.token = secrets.token_urlsafe(24)
        self.address = f"127.0.0.1:{self.server_address[1]}"
        self.windows, self.last_seen = 0, None
        self.count = threading.Lock()

    def server_bind(self):
        # The standard version looks up this PC's network name, which can hang.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    @property
    def url(self):
        return f"http://{self.address}/#t={self.token}"

    def close_when_left(self, grace=12):
        """Stops the server soon after the last window is closed."""
        while True:
            time.sleep(1)
            with self.count:
                if self.last_seen and not self.windows and time.monotonic() - self.last_seen > grace:
                    break
        self.shutdown()


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "FolderStudio", ""

    def log_message(self, *args):
        pass

    def _send(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self, given):
        origin = self.headers.get("Origin")
        return (self.headers.get("Host") == self.server.address
                and origin in (None, f"http://{self.server.address}")
                and hmac.compare_digest((given or "").encode(), self.server.token.encode()))

    def do_GET(self):
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not url.path.startswith("/api/"):
            file = UI / (url.path.strip("/") or "index.html")
            if file.parent != UI or file.suffix not in TYPES or not file.is_file():
                return self._send(404, {"error": "Not found."})
            return self._send(200, file.read_bytes(), TYPES[file.suffix])
        # The browser can't add headers to this one, so its key is in the address.
        if not self._allowed(query.get("t") if url.path == "/api/alive" else self.headers.get("X-Token")):
            return self._send(403, {"error": "This window is out of date. Start Folder Studio again."})
        if url.path == "/api/alive":
            return self._alive()
        self._answer(lambda: self._read_api(url.path, query))

    def do_POST(self):
        if not self._allowed(self.headers.get("X-Token")):
            return self._send(403, {"error": "This window is out of date. Start Folder Studio again."})

        def work():
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY:
                raise Refused("That request is too large.")
            return self._write_api(urlsplit(self.path).path, json.loads(self.rfile.read(size)))
        self._answer(work)

    def _answer(self, work):
        try:
            self._send(200, work())
        except Refused as e:
            self._send(400, {"error": str(e)})
        except (ValueError, KeyError, TypeError, AttributeError):
            self._send(400, {"error": "That request was not understood."})
        except OSError as e:
            self._send(500, {"error": f"Windows reported a problem: {e.strerror or e}"})

    def _read_api(self, path, query):
        studio = self.server.studio
        if path == "/api/info":
            home = Path.home()
            places = [{"name": n, "path": str(home / n)} for n in ("Desktop", "OneDrive\\Desktop", "Documents", "OneDrive\\Documents", "Downloads") if (home / n).is_dir()]
            places += [{"name": d, "path": d} for d in studio.win.drives()]
            last = studio.state.get("last")
            start = self.server.start or (last if last and os.path.isdir(last) else None)
            return {"home": str(home), "places": places, "start": start}
        if path == "/api/list":
            return studio.list(query["path"])
        if path == "/api/changed":
            return studio.changed()
        raise Refused("Not found.")

    def _write_api(self, path, body):
        studio = self.server.studio
        if path == "/api/apply":
            def one(item):
                images = {int(s): base64.b64decode(d, validate=True) for s, d in (item.get("pixels") or {}).items()}
                studio.apply(item["path"], item["style"], images, bool(body.get("keepOutOfGit", True)))
            done = self._each([(i["path"], i) for i in body["items"]], one)
            studio.set_last(os.path.dirname(body["items"][0]["path"]))
            return done
        if path == "/api/restore":
            return self._each([(p, p) for p in body["paths"]], studio.restore)
        if path == "/api/open":
            if not os.path.isdir(body["path"]):  # folders only, never a program
                raise Refused("That folder can't be found.")
            studio.win.open_folder(body["path"])
            return {"ok": True}
        raise Refused("Not found.")

    @staticmethod
    def _each(items, work):
        """One folder failing never stops the others."""
        out = []
        for path, arg in items:
            try:
                work(arg)
                out.append({"path": path, "ok": True})
            except Refused as e:
                out.append({"path": path, "ok": False, "error": str(e)})
            except OSError as e:
                out.append({"path": path, "ok": False, "error": f"Windows reported a problem: {e.strerror or e}"})
        return out

    def _alive(self):
        srv = self.server
        with srv.count:
            srv.windows += 1
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while True:
                self.wfile.write(b": here\n\n")
                self.wfile.flush()
                time.sleep(2)
        except OSError:
            pass
        finally:
            with srv.count:
                srv.windows -= 1
                srv.last_seen = time.monotonic()
