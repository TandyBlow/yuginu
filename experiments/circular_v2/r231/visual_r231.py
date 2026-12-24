"""Local R23.1 visual analysis server for arbitrary YDK decks."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from experiments.circular_v2.r23 import identity as ID

from . import decks as DK
from . import patches
from . import paths
from . import role_v2 as R
from . import static_roles as SR


def _parse_text(text):
    main, extra, side = [], [], []
    cur = main
    for line in text.splitlines():
        s = line.strip()
        if s == "#main":
            cur = main
        elif s == "#extra":
            cur = extra
        elif s == "!side":
            cur = side
        elif s and not s.startswith(("#", "!")):
            try:
                cur.append(int(s))
            except ValueError:
                pass
    return {"name": "uploaded", "main": main, "extra": extra, "side": side,
            "path": "uploaded"}


def _eff_summary(e):
    return {"eid": e.get("eid"), "kind": e.get("kind"),
            "zones": e.get("zones"), "demands": e.get("demands"),
            "supplies": e.get("supplies"), "locks": e.get("locks"),
            "hopt_key": e.get("hopt_key"), "status": e.get("status"),
            "unmodeled": e.get("unmodeled")}


def _engine(cid):
    p = paths.OUT / "engine_validation_r231.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = [r for r in d.get("probes") or () if r.get("card") == int(cid)]
    return rows or None


def analyze(deck, cid):
    patches.install()
    cid = int(cid)
    a = R.analyze_card(cid, deck, depth=3, budget=150)
    ident = ID.identity(cid)
    cs = patches._semantics(cid)
    ctxs = {}
    for n, v in (a.get("contexts") or {}).items():
        ctxs[n] = {"effective": v.get("effective"),
                   "baseline_effective": v.get("baseline_effective"),
                   "improves": v.get("improves"), "gain": v.get("gain"),
                   "new_items": v.get("new_items"), "nodes": v.get("nodes"),
                   "budget_exhausted": v.get("budget_exhausted"),
                   "depth_exhausted": v.get("depth_exhausted"),
                   "trace": v.get("trace"),
                   "capability": v.get("capability")}
    extra = []
    for ecid in sorted(set(deck.get("extra") or ())):
        ei = ID.identity(ecid)
        ecs = patches._semantics(ecid)
        extra.append({"cid": ecid, "name": ei.get("name"),
                      "effects": len(ecs.get("effects") or ()),
                      "locks": bool(ecs.get("locks"))})
    st = a.get("static") or {}
    return {
        "card": cid, "name": ident.get("name"), "desc": ident.get("desc"),
        "type": ident.get("type"), "flags": ident.get("flags"),
        "level": ident.get("level"), "rank": ident.get("rank"),
        "link": ident.get("link"), "atk": ident.get("atk"),
        "def": ident.get("def"), "attr": ident.get("attr"),
        "race": ident.get("race"),
        "roles": a.get("roles"), "evidence": a.get("evidence"),
        "static": st, "contexts": ctxs,
        "effects": [_eff_summary(e) for e in cs.get("effects") or ()],
        "related": {"called_by": st.get("called_by"),
                    "extra_material_for": st.get("extra_material_for"),
                    "extra_material_candidates": st.get("extra_material_candidates")},
        "extra_deck": extra,
        "engine_evidence": _engine(cid),
        "unknown": {"semantic_status": st.get("semantic_status"),
                    "unmodeled": st.get("unmodeled"),
                    "budget_exhausted": any(
                        (v or {}).get("budget_exhausted") or
                        (v or {}).get("depth_exhausted")
                        for v in (a.get("contexts") or {}).values())},
    }


def counterfactual(deck, cid):
    from . import counterfactual_v2 as CF
    cid = int(cid)
    full = R.analyze_card(cid, deck, depth=3, budget=150)
    ident = CF._effectless(cid, deck)
    return {"A_allow": full.get("roles"), "B_disable": ident.get("roles"),
            "C_neutral_hand": CF._hand_cap(deck, True),
            "empty_hand": CF._hand_cap(deck, False)}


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
            html = (Path(__file__).parent / "visual_r231.html").read_bytes()
            return self._send(200, html, "text/html")
        if u.path == "/api/decks":
            return self._send(200, {n: paths.DECK_LABELS.get(n, n)
                                    for n in paths.all_deck_names()})
        q = parse_qs(u.query)
        if u.path == "/api/deck":
            name = (q.get("name") or [""])[0]
            try:
                d = DK.load_deck(name)
                return self._send(200, {"name": name,
                                        "cards": DK.deck_cards(d)})
            except Exception as exc:
                return self._send(400, {"error": str(exc)})
        if u.path == "/api/analyze":
            try:
                deck = DK.load_deck((q.get("deck") or [""])[0])
                return self._send(200, analyze(deck, int((q.get("card") or [0])[0])))
            except Exception as exc:
                return self._send(400, {"error": str(exc)})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception as exc:
            return self._send(400, {"error": str(exc)})
        try:
            deck = _parse_text(body.get("ydk_text") or "") if body.get(
                "ydk_text") else DK.load_deck(body.get("deck"))
            if self.path == "/api/analyze_ydk":
                return self._send(200, analyze(deck, int(body["card"])))
            if self.path == "/api/counterfactual":
                return self._send(200, counterfactual(deck, int(body["card"])))
            if self.path == "/api/hand":
                from . import hand_eval as HE
                ev = HE.evaluate(deck, [int(x) for x in body.get("hand") or ()],
                                 body.get("state") or {})
                return self._send(200, ev)
        except Exception as exc:
            return self._send(400, {"error": str(exc)})
        return self._send(404, {"error": "not found"})

    def log_message(self, *args):
        pass


def serve(port=8765):
    srv = HTTPServer(("127.0.0.1", int(port)), Handler)
    print("http://127.0.0.1:%d/" % int(port), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
