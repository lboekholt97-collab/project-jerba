"""Loopback HTTP boundary for the local administrator."""

import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from jerba.adapters.observer.projection import snapshot

ASSETS = {
    "/": ("index.html", "text/html"),
    "/viewer.css": ("viewer.css", "text/css"),
    "/viewer.js": ("viewer.js", "text/javascript"),
    "/scene.js": ("scene.js", "text/javascript"),
    "/neighborhood.js": ("neighborhood.js", "text/javascript"),
}


def viewer_server(path: Path, port: int) -> ThreadingHTTPServer:
    snapshot(path)  # Fail at startup for a missing or incompatible world.
    assets = Path(__file__).with_name("static")

    class Handler(BaseHTTPRequestHandler):
        # Browsers open idle speculative connections; never let one block a request thread.
        timeout = 10

        def log_request(self, *args: object) -> None:
            pass  # Polling should not flood the terminal.

        def do_GET(self) -> None:
            port = self.server.server_port
            local = {f"127.0.0.1:{port}", f"localhost:{port}"}
            if port == 80:
                local.update({"127.0.0.1", "localhost"})
            cross_site = self.headers.get("Sec-Fetch-Site") == "cross-site"
            if self.headers.get("Host") not in local or cross_site:
                self.send_error(403)
                return
            url = urlsplit(self.path)
            if url.path in ASSETS:
                filename, mime = ASSETS[url.path]
                self.respond(200, mime, (assets / filename).read_bytes())
                return
            if url.path != "/api/world":
                self.send_error(404)
                return
            try:
                params = parse_qs(url.query, strict_parsing=True, keep_blank_values=True)
                since = None
                if params:
                    if set(params) != {"since"} or len(params["since"]) != 1:
                        raise ValueError
                    since = int(params["since"][0])
                    if since < 0:
                        raise ValueError
            except ValueError:
                self.send_error(400)
                return
            try:
                result = snapshot(path, since)
            except OSError, sqlite3.Error, ValueError:
                self.send_error(503, "Wereld tijdelijk niet beschikbaar")
                return
            if result is None:
                self.respond(204, "application/json", b"")
            else:
                body = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.respond(200, "application/json", body)

        def respond(self, status: int, mime: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"
            )
            if status != 204:
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    # Ctrl+C must stop the viewer at once: do not join request threads on close.
    # Handlers only read SQLite, so abandoning one mid-request loses nothing.
    server.daemon_threads = True
    server.block_on_close = False
    return server
