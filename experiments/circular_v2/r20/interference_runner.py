"""Real-engine interference helpers and fixed-route runner."""
import time

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r16.verify_route import verify_route
from ..r17.arena import ArenaRunner
from ..r19 import fairness as F


def _resource_snap(snap):
    out = {}
    for p in ("0", "1"):
        z = snap["zones"][p]
        out[p] = {k: len(z.get(k) or []) for k in
                  ("hand", "mzone", "szone", "grave", "removed", "extra")}
    out["lp"] = list(snap.get("lp") or [])
    return out


def resource_diff(before, after):
    diff = {"lp": [after.get("lp"), before.get("lp")]}
    zones = {}
    for p in ("0", "1"):
        zones[p] = {k: (after[p][k] - before[p][k])
                    for k in before[p] if after[p][k] != before[p][k]}
    diff["zones"] = zones
    return diff


def find_interference(legal, card_code):
    tok = f"c{int(card_code)}"
    for c in legal:
        lab = c.get("label") or ""
        if lab.startswith(("chain:", "activate:")) and tok in lab:
            return c
    return None


def _verify(spec, route, viewer, corpus):
    try:
        chk = verify_route(spec, route, viewer, corpus=corpus)
        win = chk.get("win") or {}
        return bool(chk.get("ok") and win.get("status") == "WIN_SELF")
    except Exception:
        return False


def run_fixed_ops_interference(spec, root, plan, card_code, viewer=1,
                               corpus=None):
    """Fixed viewer action list from plan ops, no semantic adaptation."""
    t0 = time.perf_counter()
    ops = plan.get("ops") or []
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    executed, acts, div, oi = [], [], None, 0
    start_t, start_p = r.state.get("turn_count"), r.state.get("turn_player")
    try:
        while True:
            win = r.win_info()
            if win:
                break
            if r.ev["kind"] != "prompt":
                div = div or {"reason": "engine_end"}
                break
            if (r.state.get("turn_count") != start_t or
                    r.state.get("turn_player") != start_p):
                div = div or {"reason": "turn_changed"}
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                div = div or {"reason": "blocked_or_no_legal"}
                break
            if p.get("player") != viewer:
                inter = find_interference(legal, card_code)
                if inter is not None:
                    before = _resource_snap(r.snapshot2())
                    entry, retry = _do(r, inter, p)
                    after = _resource_snap(r.snapshot2())
                    if retry:
                        div = {"reason": "opp_retry"}
                        break
                    acts.append({"step": len(executed),
                                 "prompt": p.get("name"),
                                 "label": inter.get("label"),
                                 "turn": r.state.get("turn_count"),
                                 "lost_resources": resource_diff(before, after)})
                    executed.append(entry)
                    continue
                ch = policy_decline(r, p, legal) or legal[0]
                entry, retry = _do(r, ch, p)
                if retry:
                    div = {"reason": "opp_retry"}
                    break
                executed.append(entry)
                continue
            while oi < len(ops) and ops[oi].get("prompt") != p.get("name"):
                oi += 1
            if oi >= len(ops):
                div = {"reason": "no_next_op", "prompt": p.get("name")}
                break
            ch = F._match_choice(legal, ops[oi].get("label"))
            if ch is None:
                div = {"reason": "no_match", "want": ops[oi].get("label"),
                       "prompt": p.get("name"),
                       "legal": [c["label"] for c in legal][:8]}
                break
            entry, retry = _do(r, ch, p)
            if retry:
                div = {"reason": "retry"}
                break
            executed.append(entry)
            oi += 1
        win = r.win_info()
        ok = bool(win and win.get("winner") == viewer)
        route = list(root) + executed
        return {"method": "fixed_route_ops", "win": ok,
                "verified_ok": _verify(spec, route, viewer, corpus) if ok
                else False,
                "activations": acts, "n_activations": len(acts),
                "divergence": div, "route_len": len(route),
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    except Exception as exc:
        return {"method": "fixed_route_ops", "win": False,
                "verified_ok": False, "activations": acts,
                "divergence": {"reason": f"{type(exc).__name__}: {exc}"},
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    finally:
        r.close()


def run_fixed_interference(spec, route, card_code, viewer=1, corpus=None):
    t0 = time.perf_counter()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=(), stop_gc=True)
    prefix, acts, div = [], [], None
    used = 0
    try:
        for idx, ent in enumerate(route):
            if r.win_info():
                break
            if r.ev["kind"] != "prompt":
                div = {"at": idx, "reason": "not_prompt"}
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                div = {"at": idx, "reason": "blocked_or_no_legal"}
                break
            if p.get("player") != viewer:
                inter = find_interference(legal, card_code)
                if inter is not None:
                    before = _resource_snap(r.snapshot2())
                    entry, retry = _do(r, inter, p)
                    after = _resource_snap(r.snapshot2())
                    if retry:
                        div = {"at": idx, "reason": "retry"}
                        break
                    used += 1
                    acts.append({
                        "step": idx, "prompt": p.get("name"),
                        "label": inter.get("label"),
                        "turn": (r.state or {}).get("turn_count"),
                        "lost_resources": resource_diff(before, after)})
                    prefix.append(entry)
                    continue
                ch = F._match_choice(legal, ent.get("label"))
                if ch is None:
                    ch = policy_decline(r, p, legal)
                if ch is None:
                    ch = legal[0]
            else:
                ch = F._match_choice(legal, ent.get("label"))
                if ch is None:
                    div = {"at": idx, "reason": "no_match",
                           "want": ent.get("label"),
                           "legal": [c["label"] for c in legal][:6]}
                    break
            entry, retry = _do(r, ch, p)
            if retry:
                div = {"at": idx, "reason": "retry"}
                break
            prefix.append(entry)
        win = r.win_info()
        ok = bool(win and win.get("winner") == viewer)
        return {"method": "fixed_route", "win": ok,
                "verified_ok": _verify(spec, prefix, viewer, corpus) if ok
                else False,
                "activations": acts, "n_activations": used,
                "divergence": div, "route_len": len(prefix),
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    except Exception as exc:
        return {"method": "fixed_route", "win": False, "verified_ok": False,
                "activations": acts, "divergence": {
                    "reason": f"{type(exc).__name__}: {exc}"},
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    finally:
        r.close()
