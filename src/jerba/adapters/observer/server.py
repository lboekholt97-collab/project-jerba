"""Loopback HTTP boundary for the local administrator."""

import json
import re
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
    "/pictures.js": ("pictures.js", "text/javascript"),
    "/figures.js": ("figures.js", "text/javascript"),
    "/furniture.js": ("furniture.js", "text/javascript"),
}

# Pictures made by jerba.tools.assets (ADR 0013). Shared ones live in Git; an
# inhabitant's private folder wins over a shared one with the same id.
REPOSITORY = Path(__file__).resolve().parents[4]
PICTURE = re.compile(
    r"/assets/(?:shared/(furniture|items)"
    r"|inhabitants/([a-z0-9_]{1,40})/(sprites|items))/([a-z0-9_-]{1,40})\.png"
)


def _names(folder: Path) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(f.stem for f in folder.glob("*.png") if re.fullmatch(r"[a-z0-9_-]{1,40}", f.stem))


class Pictures:
    """Only files under the two asset roots, only for inhabitants of this world."""

    def __init__(self, root: Path, inhabitants: set[str]) -> None:
        self.shared = root / "assets" / "shared"
        self.private = root / "config" / "private" / "inhabitants"
        self.inhabitants = inhabitants

    def folders(self, inhabitant: str, kind: str) -> list[Path]:
        return [self.private / inhabitant / kind, self.shared / "inhabitants" / inhabitant / kind]

    def listing(self) -> dict:
        people = {}
        for inhabitant in sorted(self.inhabitants):
            found = {}
            for kind in ("sprites", "items"):
                names: set[str] = set()
                for folder in self.folders(inhabitant, kind):
                    names.update(_names(folder))
                if names:
                    found[kind] = sorted(names)
            if found:
                people[inhabitant] = found
        shared = {kind: _names(self.shared / kind) for kind in ("furniture", "items")}
        return {"shared": shared, "inhabitants": people}

    def find(self, path: str) -> Path | None:
        match = PICTURE.fullmatch(path)
        if match is None:
            return None
        shared_kind, inhabitant, kind, name = match.groups()
        if shared_kind:
            candidates = [(self.shared, self.shared / shared_kind / f"{name}.png")]
        elif inhabitant in self.inhabitants:
            candidates = [
                (folder.parents[1], folder / f"{name}.png")
                for folder in self.folders(inhabitant, kind)
            ]
        else:
            return None
        for root, candidate in candidates:
            resolved = candidate.resolve()
            # A link or junction must not lead out of the asset root.
            if resolved.is_file() and resolved.is_relative_to(root.resolve()):
                return resolved
        return None


def viewer_server(path: Path, port: int, root: Path = REPOSITORY) -> ThreadingHTTPServer:
    # Fail at startup for a missing or incompatible world. Inhabitants never change.
    first = snapshot(path)
    assert first is not None
    pictures = Pictures(root, {actor["id"] for actor in first["actors"]})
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
            if url.path == "/api/assets":
                body = json.dumps(pictures.listing()).encode("utf-8")
                self.respond(200, "application/json", body)
                return
            if url.path.startswith("/assets/"):
                found = pictures.find(url.path)
                if found is None:
                    self.send_error(404)
                else:
                    self.respond(200, "image/png", found.read_bytes())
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
            text = not mime.startswith("image/")
            self.send_header("Content-Type", mime + ("; charset=utf-8" if text else ""))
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
