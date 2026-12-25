"""Local R24 hand-analysis visual server (extends R23.1 visual tool)."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from experiments.circular_v2.r231 import decks as DK
from experiments.circular_v2.r231 import paths as P231

from . import paths
from . import visual_r24_ops as OP

HTML = Path(__file__).parent / "visual_r24.html"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        blob = body if isinstance(body, bytes) else \
            json.dumps(body, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        if u.path == "/":
            return self._send(200, HTML.read_bytes(), "text/html")
        if u.path == "/api/decks":
            return self._send(200, {n: P231.DECK_LABELS.get(n, n)
                                    for n in P231.all_deck_names()})
        q = parse_qs(u.query)
        if u.path == "/api/deck":
            try:
                d = DK.load_deck((q.get("name") or [""])[0])
                return self._send(200, {"name": d.get("name"),
                                        "cards": DK.deck_cards(d)})
            except Exception as exc:
                return self._send(400, {"error": str(exc)})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            deck = OP.load(body)
            if self.path == "/api/deck_info":
                return self._send(200, {"name": deck.get("name"),
                                        "cards": DK.deck_cards(deck)})
            if self.path == "/api/random":
                return self._send(200, OP.random_hand(deck,
                                                      body.get("seed", 1)))
            if self.path == "/api/analyze":
                return self._send(200, OP.analyze(
                    deck, body.get("hand") or [],
                    bool(body.get("opp_window"))))
            if self.path == "/api/disable":
                return self._send(200, OP.disable_effect(
                    deck, body.get("hand") or [], body["cid"],
                    body.get("eid")))
            if self.path == "/api/replace":
                return self._send(200, OP.replace_card(
                    deck, body.get("hand") or [], body["index"],
                    body["new_cid"]))
        except Exception as exc:
            return self._send(400, {"error": str(exc)})
        return self._send(404, {"error": "not found"})

    def log_message(self, *args):
        pass


def serve(port=8766):
    srv = HTTPServer(("127.0.0.1", int(port)), Handler)
    print("http://127.0.0.1:%d/" % int(port), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8766)
