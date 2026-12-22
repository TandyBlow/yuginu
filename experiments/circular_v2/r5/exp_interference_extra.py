"""Conditional hand-trap, hidden-information, and deck-order studies."""
import hashlib
import json

from ..r4.interference_api import visible_state
from ..r4.search import run_search
from . import specs
from .criteria import best_terminal, classify_search, criteria_of, terminal_summary
from .exp_interference import run_opening, summarize_opening
from .interference_core import (evaluate_interference_route, label_code,
                                option_key)
from .io_utils import item_cache
from .windows import enumerate_windows

TRAP_CARDS = (14558127, 23434538, 59438930, 94145021, 97268402, 42141493)


def conditional_trap(deck_name, deck, hand, trap, seed, root, corpus, cfg,
                     opp_deck, names, cache_dir, replan_nodes=8,
                     replan_time=8.0):
    key = ("cond", deck_name, tuple(hand), trap, seed, cfg.node_budget,
           cfg.time_budget, replan_nodes)
    def fn():
        spec = specs.hand_spec(
            deck, hand, seed=seed, opp_deck=opp_deck,
            opp_hand=specs.conditional_opp_hand(trap, seed), opp_seed=seed + 33,
            name=f"cond_{trap}")
        res = run_opening(deck_name, spec, root, corpus, cfg,
                          replan_nodes=replan_nodes, replan_time=replan_time,
                          max_windows=6, max_options=2, max_routes=1)
        wins = []
        for route in res["routes"]:
            for w in route["interference"]["windows"]:
                codes = sorted({label_code(l) for l in w["active_choices"]})
                wins.append({"step": w["step"], "prompt": w["prompt"],
                             "active_codes": codes, "trap_legal": trap in codes})
        res["trap"] = {"code": trap, "name": names.get(trap, str(trap)),
                       "legal_windows": sum(1 for w in wins if w["trap_legal"]),
                       "windows": wins, "spec_seed": seed}
        res["summary"] = summarize_opening(res)
        return res
    return item_cache(cache_dir, key, fn)


def _public_hash(vis):
    raw = json.dumps(vis, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def hidden_variant(deck_name, deck, hand, opp_hand, seed, root, corpus, cfg,
                   opp_deck, replan_nodes=8, replan_time=8.0):
    spec = specs.hand_spec(deck, hand, seed=seed, opp_deck=opp_deck,
                           opp_hand=opp_hand, opp_seed=seed + 99,
                           name=f"hidden_{deck_name}")
    res = run_search(spec, cfg, root=root, corpus=corpus)["result"]
    terms = res.get("terminals", ())
    best = best_terminal(terms)
    if best is None:
        return {"ok": False, "reason": "no_terminal", "hand": list(hand)}
    prefix = best["prefix"]
    wi = enumerate_windows(spec, prefix, cfg, root, corpus=corpus,
                           include_snap=True)
    fw = None
    if wi["ok"] and wi["windows"]:
        w = wi["windows"][0]
        vis = visible_state(w["snapshot_before"], viewer=1)
        fw = {
            "step": w["step"], "prompt": w["prompt"],
            "public_hash": _public_hash(vis),
            "active_choices": sorted(set(w["active_choices"])),
            "visible_keys": sorted(vis.keys()) if vis else None,
            "our_hidden_hand": vis["zones"]["0"]["hand"] if vis else None,
            "our_hand_count": vis["opponent_hand_count"] if vis else None,
        }
    ev = evaluate_interference_route(
        spec, prefix, cfg, root, corpus=corpus, max_windows=3,
        max_options=1, replan_nodes=replan_nodes, replan_time=replan_time)
    return {
        "ok": True, "deck": deck_name, "hand": list(hand), "seed": seed,
        "baseline_criteria": criteria_of(best.get("features")),
        "baseline_status": classify_search(res["stats"], terms),
        "first_window": fw, "full_info": ev.get("full_info"),
        "public": ev.get("public"),
    }


def compare_hidden(a, b):
    if not a.get("ok") or not b.get("ok"):
        return {"comparable": False}
    fa, fb = a.get("first_window"), b.get("first_window")
    same_public = bool(fa and fb and fa["public_hash"] == fb["public_hash"] and
                       fa["prompt"] == fb["prompt"] and
                       fa["active_choices"] == fb["active_choices"])
    def _pub(r):
        out = {}
        for trig in ("first_window", "first_own_chain"):
            p = (r.get("public") or {}).get(trig) or {}
            out[trig] = {"acted": p.get("acted"),
                         "step": p.get("window_step"),
                         "choice": p.get("choice")}
        return out
    pub_a, pub_b = _pub(a), _pub(b)
    fi_a, fi_b = a.get("full_info") or {}, b.get("full_info") or {}
    return {
        "comparable": True, "same_public_state_at_first_window": same_public,
        "public_choices": {"a": pub_a, "b": pub_b,
                           "same": pub_a == pub_b},
        "full_info_choices": {
            "a": {"step": fi_a.get("window_step"), "choice": fi_a.get("choice")},
            "b": {"step": fi_b.get("window_step"), "choice": fi_b.get("choice")},
            "same": (fi_a.get("window_step"), fi_a.get("choice")) ==
                    (fi_b.get("window_step"), fi_b.get("choice"))},
        "first_window_a": fa, "first_window_b": fb,
    }


def deck_order_study(deck_name, deck, hand, root, corpus, cfg, opp_deck,
                     seeds=(11, 12, 13), opp_seed=888):
    rows = []
    for s in seeds:
        spec = specs.hand_spec(deck, hand, seed=s, opp_deck=opp_deck,
                               opp_seed=opp_seed, name=f"order_{deck_name}_{s}")
        res = run_search(spec, cfg, root=root, corpus=corpus)["result"]
        terms = res.get("terminals", ())
        best = best_terminal(terms)
        rows.append({
            "seed": s, "status": classify_search(res["stats"], terms),
            "best": terminal_summary(best) if best else None,
            "terminals": len(terms),
            "nodes": res["stats"].get("nodes_explored"),
        })
    return {"deck": deck_name, "hand": list(hand), "rows": rows,
            "variance_found": sorted({bool((r["best"] or {}).get("criteria", {})
                                           .get("extension")) for r in rows}),
            "activation_counts": [(r["best"] or {}).get("activation_count")
                                  for r in rows]}
