"""Read-only, local-by-default HTTP API for a trusted synthetic experiment database."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs, urlsplit

from visiontrack.storage import database, list_runs, run_details

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/assets/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
          "/assets/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8")}

RUN_PATH = re.compile(r"/api/runs/([0-9a-f]{64})\Z")


def route(db_path, target):
    """Resolve a bounded API request without exposing filesystem paths."""
    if len(target) > 2048 or not target.startswith("/") or target.startswith("//"):
        return 400, {"error": "Invalid request target"}
    try:
        parsed = urlsplit(target)
        if parsed.fragment:
            raise ValueError
        if parsed.path == "/api/runs":
            query = parse_qs(parsed.query, strict_parsing=True, max_num_fields=2)
            if set(query) - {"limit", "offset"} or any(len(v) != 1 for v in query.values()):
                raise ValueError
            limit = int(query.get("limit", ["50"])[0])
            offset = int(query.get("offset", ["0"])[0])
            with database(db_path, readonly=True) as db:
                return 200, {"synthetic_only": True, "limit": limit, "offset": offset,
                             "runs": list_runs(db, limit, offset)}
        match = RUN_PATH.fullmatch(parsed.path)
        if match:
            if parsed.query:
                raise ValueError
            with database(db_path, readonly=True) as db:
                result = run_details(db, match.group(1))
            return (200, result) if result is not None else (404, {"error": "Run not found"})
        if parsed.path == "/api/health" and not parsed.query:
            with database(db_path, readonly=True) as db:
                db.execute("SELECT id FROM runs LIMIT 1").fetchall()
            return 200, {"status": "ok", "synthetic_only": True}
        return 404, {"error": "Endpoint not found"}
    except ValueError:
        return 400, {"error": "Invalid query or database schema"}
    except sqlite3.Error:
        return 503, {"error": "Experiment database unavailable"}


class Handler(BaseHTTPRequestHandler):
    server_version = "VisionTrack"
    sys_version = ""

    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def reply(self, status, value, *, head=False):
        body = json.dumps(value, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def request_get(self, head=False):
        # Exact Host validation restricts browser DNS-rebinding attempts.
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.reply(400, {"error": "Use the local IP and server port"}, head=head)
            return
        if self.path in ASSETS:
            filename, content_type = ASSETS[self.path]
            try:
                body = (WEB / filename).read_bytes()
            except OSError:
                self.reply(503, {"error": "Dashboard assets unavailable"}, head=head)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'self'; style-src 'self'; "
                             "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            if not head:
                self.wfile.write(body)
            return
        status, value = route(self.server.db_path, self.path)
        self.reply(status, value, head=head)

    def do_GET(self):
        self.request_get()

    def do_HEAD(self):
        self.request_get(head=True)

    def reject_write(self):
        self.reply(405, {"error": "Read-only API"})

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = reject_write

    def log_message(self, *_args):
        # Do not log arbitrary caller-supplied request targets.
        pass


def create_server(path, port=8765, *, container=False):
    if type(container) is not bool:
        raise ValueError("Invalid container binding option")
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError("Invalid TCP port")
    path = Path(path).resolve()
    with database(path, readonly=True) as db:
        db.execute("SELECT id FROM runs LIMIT 1").fetchall()
    server = HTTPServer(("0.0.0.0" if container else "127.0.0.1", port), Handler)
    server.db_path = path
    return server


def serve(path, port=8765, *, container=False):
    with create_server(path, port, container=container) as server:
        print(f"VisionTrack local analytics: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
