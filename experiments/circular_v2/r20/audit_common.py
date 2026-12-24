"""Shared helpers for the R20 per-sample paired audit."""
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r16.verify_route import verify_route
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import coverage_match as CM
from ..r19 import fairness as F
from ..r19 import paths as P19
from . import paths
from . import plan_runner
STATE = {}


def _clean(db):
    out = []
    for t in db.get("tactics") or []:
        if not t.get("ok"):
            continue
        for cl in t.get("clauses") or []:
            cl.pop("_role_ok", None)
        out.append(t)
    return out


def init_worker():
    if "tactics" in STATE:
        return STATE
    STATE["corpus"] = shared_corpus_instance()
    STATE["tactics"] = _clean(paths.read_json(paths.OUT / "tactics_db_fixed.json"))
    STATE["orig_tactics"] = _clean(
        paths.read_json(P19.OUT / "tactics_db_refined.json"))
    plans = paths.read_json(paths.OUT / "plans_db.json")["plans"]
    STATE["plans"] = {p["tactic_id"]: p for p in plans}
    return STATE


def state():
    return STATE if "tactics" in STATE else init_worker()


def deck_counts(path):
    yd = decks.parse_ydk(str(path))
    return (Counter(int(c) for c in yd["main"]),
            Counter(int(c) for c in yd["extra"]))


def match_tactics(hand, deck_c, extra_c, tactics=None):
    tactics = state()["tactics"] if tactics is None else tactics
    hc = Counter(int(c) for c in hand)
    out = []
    for t in tactics:
        if any(CM.hand_clause_ok(dict(cl), hc, deck_c, extra_c)
               for cl in (t.get("clauses") or [t])):
            out.append(t)
    return out


def build_spec(self_deck, opp_deck, seed):
    return decks.build_initial_state(
        str(self_deck), str(opp_deck), seed=int(seed), self_player=1)


def root_and_info(spec, corpus):
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    root = list(adv.get("prefix") or [])
    runner = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                         prefix=root, stop_gc=True)
    try:
        snap = runner.snapshot2()
        st = {"turn_count": runner.state.get("turn_count"),
              "turn_player": runner.state.get("turn_player"),
              "phase": runner.state.get("phase")}
    finally:
        runner.close()
    return root, snap, st


def _cards(cards):
    return [{"fid": c.get("fid"), "code": c.get("code"),
             "sequence": c.get("sequence"), "position": c.get("position")}
            for c in (cards or [])]


def sample_view(spec, snap, meta, root, hand_accept, st):
    own = snap["zones"]["1"]["hand"]
    opp = snap["zones"]["0"]["hand"]
    rem = (Counter(int(c) for c in spec["deck"]) -
           Counter(int(c["code"]) for c in own))
    extra = snap["zones"]["1"]["extra"]
    self_open = [int(c) for c in meta["expected_self_opening"]]
    full = self_open + [int(meta["expected_next_draw_self"])]
    return {
        "deck_id": Path(str(meta.get("self_deck", ""))).name,
        "opp_deck_id": Path(str(meta.get("opp_deck", ""))).name,
        "openings": {
            "self_opening_5": self_open,
            "self_next_draw": int(meta["expected_next_draw_self"]),
            "opp_opening_5": [int(c) for c in meta["expected_opp_opening"]],
            "opp_next_draw": int(meta["expected_next_draw_opp"]),
            "acceptance_opening_6": list(hand_accept),
            "acceptance_matches_meta": list(hand_accept) == full},
        "root_prefix_len": len(root),
        "root_state": st,
        "resources": {
            "main_remaining_total": sum(rem.values()),
            "main_remaining_counts": {str(k): int(v)
                                      for k, v in sorted(rem.items())},
            "extra_remaining_total": len(extra),
            "extra_counts": {str(k): int(v) for k, v in sorted(Counter(
                int(c["code"]) for c in extra).items())},
            "own_hand_instances": _cards(own),
            "opp_hand_instances": _cards(opp)},
    }


def replay_route(spec, route, viewer, corpus, exact, flexible):
    """Replay the full source route from duel start; exact vs semantic match."""
    if not route:
        return {"attempted": True, "ok": False, "replay_ok": False,
                "verified_ok": False, "reason": "empty_route",
                "diverged_at": None, "prefix_len": 0}, []
    res = F.semantic_replay(spec, route, viewer=viewer, corpus=corpus,
                            flexible_hand=flexible, exact=exact,
                            return_prefix=True)
    pref = res.pop("prefix", []) or []
    res.pop("win", None)
    out = {"attempted": True, "replay_ok": bool(res.get("ok")), "ok": False,
           "verified_ok": False, "diverged_at": res.get("diverged_at"),
           "reason": res.get("reason"), "prefix_len": len(pref),
           "route_len": len(route)}
    da = res.get("diverged_at")
    if isinstance(da, int) and 0 <= da < len(route):
        e = route[da]
        out["diverged_prompt"] = e.get("pt")
        out["diverged_player"] = e.get("player")
        out["diverged_label"] = e.get("label")
    if res.get("ok"):
        chk = verify_route(spec, pref, viewer, corpus=corpus)
        win = chk.get("win") or {}
        out["verified_ok"] = bool(chk.get("ok") and
                                  win.get("status") == "WIN_SELF")
        out["verified"] = {"ok": bool(chk.get("ok")),
                           "reason": chk.get("reason"),
                           "win_status": win.get("status")}
        out["ok"] = out["verified_ok"]
    return out, pref


def plan_attempt(spec, tid, tier, root, corpus, time_limit=4.0,
                 max_nodes=200):
    plan = state()["plans"][tid]
    try:
        r = plan_runner.run_plan(
            spec, plan, viewer=1, root_prefix=root, tier=tier,
            time_limit=time_limit, max_nodes=max_nodes, corpus=corpus)
    except Exception as exc:
        return {"attempted": True, "tier": tier, "status": "ERROR",
                "ok": False, "verified_ok": False,
                "error": f"{type(exc).__name__}: {exc}"}, root
    pref = r.get("deepest_prefix")
    if pref is None:
        pref = root
    out = {
        "attempted": True, "tier": tier, "status": r.get("status"),
        "ok": bool(r.get("ok")),
        "verified_ok": bool((r.get("verified") or {}).get("ok"))
        if r.get("ok") else False,
        "route_len": r.get("route_len"), "elapsed_sec": r.get("elapsed_sec"),
        "failure_class": r.get("failure_class"),
        "divergence": r.get("divergence"), "stats": r.get("stats"),
        "executed_ops": r.get("executed_ops"),
        "planned_ops": r.get("planned_ops"),
        "deepest_prefix_len": r.get("deepest_prefix_len"),
    }
    return out, list(pref)


def search_attempt(spec, prefix, viewer, budget, time_limit, corpus):
    rec = run_search(spec, prefix=list(prefix), player=viewer, algo="H1",
                     budget=int(budget), time_limit=float(time_limit),
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    rep = rec.get("independent_replay") or {}
    win = bool(rec.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {
        "attempted": True, "budget": int(budget),
        "time_limit": float(time_limit), "prefix_len": len(prefix),
        "status": rec.get("status"), "win": win, "verified_ok": win,
        "replay_ok": bool(rep.get("ok")),
        "route_len": len(rec.get("route") or []),
        "expansions": (rec.get("stats") or {}).get("decision_expansions"),
        "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec"),
    }
