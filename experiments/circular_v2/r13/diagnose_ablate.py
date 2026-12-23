"""Ablation and summary helpers for R13 diagnosis."""
import time

from ..r12 import retrieve_engine, retrieve_solve, retrieve_target
from ..r12.retrieve_rank import _rank_option as RANK_OPTION
from .diagnose_trace import FROZEN, KNOWN, TARGET

KNOWN_IDS = list(KNOWN)


def _route_cards(r):
    ids = set()
    for p in r.get("providers") or []:
        try:
            ids.add(int(str(p).split(":")[0]))
        except Exception:
            pass
    for q in r.get("requirements") or []:
        ch = q.get("chosen") or {}
        for field in ("provider", "transform"):
            cid = (ch.get(field) or {}).get("card_id")
            if cid:
                ids.add(int(cid))
    return ids


def summarize_result(res, elapsed):
    meta = res.get("meta") or {}
    routes = res.get("routes") or []
    cands = res.get("candidates") or []
    hits = {str(cid): 0 for cid in KNOWN_IDS}
    chosen = {}
    for r in routes:
        ids = _route_cards(r)
        for cid in KNOWN_IDS:
            if cid in ids:
                hits[str(cid)] += 1
        evq = next((q for q in r.get("requirements") or []
                    if str(q.get("goal_key") or "").startswith("event")),
                   None)
        if evq:
            ch = evq.get("chosen") or {}
            pr, tr = ch.get("provider") or {}, ch.get("transform") or {}
            k = "%s:%s|%s:%s" % (
                pr.get("card_id"), pr.get("effect_id"),
                tr.get("card_id"), tr.get("effect_id"))
            d = chosen.setdefault(str(r.get("effect_id")), {})
            d[k] = d.get(k, 0) + 1
    cand_hits = {}
    for c in cands:
        cid = c.get("card_id")
        if cid in KNOWN_IDS:
            d = cand_hits.setdefault(
                str(cid), {"n": 0, "satisfied": 0, "kinds": {}})
            d["n"] += 1
            d["satisfied"] += int(bool(c.get("satisfied")))
            k = str(c.get("kind"))
            d["kinds"][k] = d["kinds"].get(k, 0) + 1
    return {
        "elapsed_sec": round(elapsed, 3),
        "meta_elapsed_sec": meta.get("elapsed_sec"),
        "rss_mb": meta.get("rss_mb"),
        "expansions": meta.get("expansions"),
        "budget_exhausted": meta.get("budget_exhausted"),
        "truncated": dict(meta.get("truncated") or {}),
        "pruned_cycles": meta.get("pruned_cycles"),
        "incomplete": dict(meta.get("incomplete") or {}),
        "n_candidates": meta.get("n_candidates_raw", len(cands)),
        "n_routes": len(routes),
        "n_routes_total": res.get("n_routes_total"),
        "n_e1_routes": sum(1 for r in routes
                           if r.get("effect_id") == "e1"),
        "n_e2_routes": sum(1 for r in routes
                           if r.get("effect_id") == "e2"),
        "n_e3_routes": sum(1 for r in routes
                           if r.get("effect_id") == "e3"),
        "route_known_card_hits": hits,
        "chosen_event_providers": chosen,
        "candidate_known_cards": cand_hits,
    }


class _Rev:
    __slots__ = ("k",)

    def __init__(self, k):
        self.k = k

    def __lt__(self, other):
        return self.k > other.k


def run_ablation(name, depth, overrides, time_limit, mode=None,
                 max_routes=120):
    kw = dict(FROZEN)
    kw.update(overrides)
    kw["time_limit"] = float(time_limit)
    orig_pick = retrieve_solve._pick_options
    orig_rank = retrieve_engine._rank_option
    try:
        if mode == "no_pick":
            retrieve_solve._pick_options = lambda opts, per: list(opts)
        elif mode == "rev_rank":
            retrieve_engine._rank_option = lambda o: _Rev(RANK_OPTION(o))
        t0 = time.perf_counter()
        res = retrieve_target.discover(TARGET, depth=depth, ret_kwargs=kw,
                                       max_routes=max_routes)
        elapsed = time.perf_counter() - t0
    finally:
        retrieve_solve._pick_options = orig_pick
        retrieve_engine._rank_option = orig_rank
    s = summarize_result(res, elapsed)
    s["config"] = {
        "name": name, "depth": depth, "overrides": overrides,
        "time_limit": time_limit, "mode": mode, "max_routes": max_routes,
        "ret_kwargs": kw,
    }
    return s


ABLATIONS = [
    ("depth1_frozen", 1, {}, 60, None, 120),
    ("depth2_frozen", 2, {}, 60, None, 120),
    ("depth4_frozen_tl45", 4, {}, 45, None, 120),
    ("depth3_max_options64_keep16_combo32", 3,
     {"max_options": 64, "keep_child_options": 16, "max_combo": 32},
     45, None, 120),
    ("depth2_no_pick_all_options_mr2000", 2, {}, 40, "no_pick", 2000),
    ("depth3_no_pick_all_options_mr2000", 3, {}, 65, "no_pick", 2000),
    ("depth3_max_transform0", 3, {"max_transform": 0}, 60, None, 120),
    ("depth3_max_transform300", 3, {"max_transform": 300}, 45, None, 120),
    ("depth3_max_providers500", 3, {"max_providers": 500}, 45, None, 120),
    ("depth3_rank_reverse", 3, {}, 45, "rev_rank", 120),
]


def run_all_ablations(log=None):
    out = []
    for name, depth, overrides, tl, mode, mr in ABLATIONS:
        if log:
            log("[ablation] %s ..." % name)
        s = run_ablation(name, depth, overrides, tl, mode, mr)
        out.append(s)
        if log:
            log("  routes=%s hits=%s elapsed=%.1fs budget=%s" % (
                s["n_routes"], s["route_known_card_hits"],
                s["elapsed_sec"], s["budget_exhausted"]))
    return out
