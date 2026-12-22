"""Small local web server (standard library only). Nothing is saved or sent online."""
from __future__ import annotations

import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from detector.engine import DEFAULT_K, analyze, compare
from detector.files import load_folder, read_text

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
SAMPLES = ROOT / "samples"

MAX_BODY = 12 * 1024 * 1024
MAX_DOCS = 150
MAX_CHARS = 200_000


class BadRequest(ValueError):
    pass


def _document(item) -> tuple[str, str]:
    if not isinstance(item, dict) or not isinstance(item.get("name"), str) \
            or not isinstance(item.get("text"), str):
        raise BadRequest("Each document needs a name and text.")
    if len(item["text"]) > MAX_CHARS:
        raise BadRequest(f"{item['name']} is too long (limit {MAX_CHARS:,} characters).")
    return item["name"][:200], item["text"]


def _options(body: dict) -> tuple[int, str]:
    k = body.get("k", DEFAULT_K)
    template = body.get("template", "")
    if not isinstance(k, int) or not 2 <= k <= 8:
        raise BadRequest("Shingle size must be a whole number from 2 to 8.")
    if not isinstance(template, str) or len(template) > MAX_CHARS:
        raise BadRequest("The assignment text is too long.")
    return k, template


def api_analyze(body: dict) -> dict:
    documents = body.get("documents")
    if not isinstance(documents, list) or len(documents) < 2:
        raise BadRequest("Add at least two documents.")
    if len(documents) > MAX_DOCS:
        raise BadRequest(f"Compare at most {MAX_DOCS} documents at a time.")
    return analyze([_document(d) for d in documents], *_options(body))


def api_compare(body: dict) -> dict:
    return compare(_document(body.get("a")), _document(body.get("b")), *_options(body))


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",  # some Windows registries get this wrong
        ".css": "text/css",
        ".woff2": "font/woff2",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, *args):  # keep the terminal quiet
        pass

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/sample":
            template = SAMPLES / "assignment" / "question.txt"
            return self._json(200, {
                "documents": [{"name": n, "text": t} for n, t in load_folder(SAMPLES)],
                "template": read_text(template) if template.exists() else "",
            })
        return super().do_GET()

    def do_POST(self):
        route = {"/api/analyze": api_analyze, "/api/compare": api_compare}.get(self.path)
        if route is None:
            return self._json(404, {"error": "Unknown address."})
        try:
            # Requiring JSON stops other websites posting here with a plain form.
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                raise BadRequest("Send JSON.")
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise BadRequest("The upload is empty or larger than 12 MB.")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, dict):
                raise BadRequest("Send a JSON object.")
            self._json(200, route(body))
        except BadRequest as error:
            self._json(400, {"error": str(error)})
        except (ValueError, UnicodeError, RecursionError):
            self._json(400, {"error": "The request could not be read."})


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows this would let two copies share a port
    daemon_threads = True


def create_server(port: int = 8000) -> Server:
    return Server(("127.0.0.1", port), Handler)
