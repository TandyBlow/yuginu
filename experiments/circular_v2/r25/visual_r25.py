"""Local interactive R25 terminal-analysis server (Chinese explanations)."""
import json
import random
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import decks_r25 as DR
from . import discover_plan as DP
from . import discover_score as SC
from . import explain_r25 as EZ
from . import paths
from .discover_accept import Y_ENGINE, Z_ENGINE

HTML = Path(__file__).parent / "visual_r25.html"
DECKS = {
    "zhanji_r25_40_15": paths.OUT / "decks" / "zhanji_r25_40_15.ydk",
    "yaosheng_r25_40_15": paths.OUT / "decks" / "yaosheng_r25_40_15.ydk",
    "zhanji_original": paths.V2 / "r23/decks/zhanji.ydk",
    "yaosheng_original": paths.V2 / "r23/decks/yaosheng.ydk",
}


def _load(body):
    if body.get("ydk_text"):
        return DR.parse_ydk_text(body["ydk_text"]), "pasted_ydk"
    name = body.get("deck_name") or "zhanji_r25_40_15"
    return DR.read_ydk(DECKS[name]), name


def _hand(body):
    h = body.get("hand")
    if isinstance(h, str):
        h = [int(x) for x in h.replace(",", " ").split() if x.strip().isdigit()]
    return [int(x) for x in (h or [])]


def _caps_for_board(b):
    out = []
    from . import cap_cache as CC, layers as LY
    for cid in b.get("field_cids") or ():
        for c in LY.card_caps_field(cid):
            out.append(c.to_dict())
    for cid in b.get("backrow_cids") or ():
        for c in LY.card_caps_field(cid):
            out.append(c.to_dict())
    for cid in b.get("grave_cids") or ():
        for c in LY.card_caps_grave(cid):
            out.append(c.to_dict())
    return out


def analyze(body):
    deck, src = _load(body)
    hand = _hand(body)
    disabled = [int(x) for x in (body.get("disabled") or ())]
    budget = int(body.get("budget") or 200)
    target_units = int(body.get("target_units") or 6)
    if disabled:
        ds = set(disabled)
        deck = {"main": [c for c in deck["main"] if c not in ds],
                "extra": [c for c in deck["extra"] if c not in ds],
                "side": deck.get("side") or []}
        hand = [c for c in hand if c not in ds]
        # replace disabled hand cards with remaining deck cards for a legal hand
        for cid in deck["main"]:
            if len(hand) < 5 and cid not in hand:
                hand.append(cid)
    disc = DP.discover(deck, hand, target_units=target_units,
                       budget=budget)
    mode = body.get("mode") or "C"
    m = disc["modes"].get(mode) or disc["modes"]["C"]
    b = m["best"]
    cards = set(b.get("field_cids") or ()) | set(b.get("backrow_cids") or ())
    emap = Z_ENGINE if src.startswith("zhanji") else Y_ENGINE
    eng = sorted({v for k, v in emap.items() if k in cards})
    cons = m.get("constraints")
    budget_info = {
        "budget": budget, "budget_exhausted": m["budget_exhausted"],
        "depth_exhausted": m["depth_exhausted"], "nodes": m["nodes"],
        "duplicates": m["duplicates"]}
    ans = EZ.answers(b, cons, m["providers"], budget_info, disc["modes"],
                     disabled, eng)
    modes = {}
    for k, x in disc["modes"].items():
        modes[k] = {
            "reached": x["reached"], "nodes": x["nodes"],
            "budget_exhausted": x["budget_exhausted"],
            "impedance": x["best"]["field_impedance"],
            "ready": x["best"]["ready_impedance"],
            "provider_coverage": x["best"]["provider_coverage"],
            "providers_total": x["best"]["providers_total"],
            "field": [EZ._n(c) for c in x["best"]["field_cids"]],
            "backrow": [EZ._n(c) for c in x["best"]["backrow_cids"]],
            "co_usable": (x.get("constraints") or {}).get("co_usable"),
            "steps": EZ.steps_zh(x["best"]["steps"]),
            "assumptions": x["best"].get("assumptions") or []}
    return {
        "schema": "r25_visual_v1", "deck_source": src, "hand": hand,
        "disabled": disabled, "board": EZ.board_zh(b), "mode": mode,
        "budget": budget_info, "constraints": cons,
        "providers": [{"id": c, "name": EZ._n(c)} for c in m["providers"]],
        "steps": EZ.steps_zh(b["steps"]), "answers": ans,
        "modes": modes, "capabilities": _caps_for_board(b),
        "engine_pieces": eng,
        "assumptions": b.get("assumptions") or [],
        "raw_steps": b["steps"], "hand_names": [EZ._n(c) for c in hand]}


def random_hand(body):
    deck, _ = _load(body)
    seed = int(body.get("seed") or 1)
    rnd = random.Random(seed)
    main = list(deck["main"])
    rnd.shuffle(main)
    return {"hand": main[:5]}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        blob = body if isinstance(body, bytes) else json.dumps(
            body, ensure_ascii=False, default=str).encode("utf-8")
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
            return self._send(200, list(DECKS))
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            if self.path == "/api/analyze":
                return self._send(200, analyze(body))
            if self.path == "/api/random":
                return self._send(200, random_hand(body))
        except Exception as exc:
            return self._send(400, {"error": repr(exc)})
        return self._send(404, {"error": "not found"})

    def log_message(self, *args):
        pass


def serve(port=8768):
    srv = HTTPServer(("127.0.0.1", int(port)), Handler)
    print("http://127.0.0.1:%d/" % int(port), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8768)
