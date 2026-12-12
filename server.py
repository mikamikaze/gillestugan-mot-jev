"""Local demo server: serves the page and asks Jev about one claim at a time.

Usage:
  python server.py          then open http://127.0.0.1:8000

The key is read from .env and stays in this process. The browser never sees it.
Only index.html and results.js are served; nothing else in the folder is reachable.
"""
import json
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fetch import HERE, MODEL, URL, load_key, question

PORT = 8000
TIMEOUT_SECONDS = 5
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/results.js": ("results.js", "text/javascript; charset=utf-8"),
}

KEY = load_key()
DATA = json.loads((HERE / "statements.json").read_text(encoding="utf-8"))
TEXTS = {s["id"]: s["text"] for s in DATA["statements"]}


def ask_jev(statement_id):
    """Return (probability, milliseconds) for one claim. Raises on any failure, including a refusal."""
    body = {
        "model": MODEL,
        "state": DATA["state"],
        "questions": {statement_id: question(TEXTS[statement_id])},
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    # Round trip as seen from this machine: connection setup, network, OpenRouter and Jev.
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        raw = response.read()
    milliseconds = round((time.perf_counter() - started) * 1000)
    probability = json.loads(raw)["answers"][statement_id]["noul"]
    if not 0 <= probability <= 1:
        raise ValueError(f"probability out of range: {probability}")
    return probability, milliseconds


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, payload):
        self.send_body(status, "application/json", json.dumps(payload).encode("utf-8"))

    def do_GET(self):
        entry = FILES.get(self.path.split("?")[0])
        if not entry or not (HERE / entry[0]).exists():
            self.send_error(404)
            return
        self.send_body(200, entry[1], (HERE / entry[0]).read_bytes())

    def do_POST(self):
        if self.path != "/ask":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            statement_id = json.loads(self.rfile.read(length))["id"]
            if statement_id not in TEXTS:
                raise KeyError(statement_id)
        except (ValueError, KeyError, TypeError):
            self.send_json(400, {"error": "unknown claim id"})
            return
        try:
            probability, milliseconds = ask_jev(statement_id)
        except Exception as error:  # any failure: the page falls back to the cached answer
            print(f"Jev call failed for {statement_id}: {error!r}")
            self.send_json(502, {"error": "Jev did not answer"})
            return
        print(f"{statement_id}: {probability} in {milliseconds} ms")
        self.send_json(200, {"jev": probability, "ms": milliseconds})

    def log_message(self, format, *args):
        pass  # keep the console to one line per Jev call


if __name__ == "__main__":
    print(f"Open http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
