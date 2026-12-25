"""Causal route attribution for a specified card/entity (R24 P0-B)."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import capability as CAP

from . import model as MD
from . import solver as SV
from .routes_util import (_baseline, _best_rec, _cap_items, _dedup_routes,
                          _is_starter_step, _summon_meaningful, _trace,
                          _uses_entity)


def analyze_routes(card, deck, state=None, depth=3, budget=150,
                   choice_cap=2, solver=None):
    """Return per-entity start/extension routes tied to the given card."""
    cid = int(card)
    opts = dict(state or {})
    hand = [int(x) for x in (opts.get("hand") or [])]
    if cid not in hand:
        hand = [cid] + hand
    opts["hand"] = hand
    sv = solver or SV.Solver(choice_cap=choice_cap)
    st = MD.build_state(deck, hand, opts)
    res = sv.bfs(st, depth=depth, budget=budget)
    entries = [x for x in st.hand if x["cid"] == cid]
    base = _baseline(deck, hand, opts, sv, depth, budget, cid, choice_cap)
    alone_st = MD.build_state(deck, [cid], opts) if \
        sum(1 for c in hand if c == cid) == 1 else None
    alone_res = sv.bfs(alone_st, depth=depth, budget=budget) \
        if alone_st is not None else None
    alone_eff = bool(alone_res and alone_res.get("effective"))
    out = {"card": cid, "name": ID.name(cid), "deck": deck.get("name"),
           "hand": hand, "instances": [],
           "attribution_rule": {
               "start": "first action of a deterministic trace uses this "
                        "instance's own effect/summon and reaches an "
                        "effective capability",
               "extension": "this instance acts or is consumed at step >= 1 "
                            "OR adds capability items vs hand-without-card",
               "no_global_top_trace": True},
           "global_best_trace": _trace(_best_rec(res)) if _best_rec(res)
           else None}
    for inst in entries:
        uid = inst["uid"]
        starts, exts = [], []
        for rec in res.get("records") or ():
            tr = rec.get("trace") or ()
            if not tr or rec.get("path_stochastic"):
                continue
            cap = _cap_items(rec["capability"])
            new_items = len(cap - base["items"])
            gain = rec["capability"]["cap_count"] - base["max"]
            useful = new_items > 0 or gain > 0 or not base["effective"]
            if not useful:
                continue
            first = tr[0]
            if _is_starter_step(first, uid) and (
                    first.get("action", {}).get("type") not in (
                        "normal_summon", "tribute_summon")
                    or _summon_meaningful(rec, cid)):
                starts.append({
                    "trace": _trace(rec), "depth": rec["depth"],
                    "cap_count": rec["capability"]["cap_count"],
                    "new_items_vs_baseline": new_items,
                    "gain_vs_baseline": gain,
                    "alone_effective": alone_eff,
                    "conditional_on_other_hand": (
                        not alone_eff and len(tr) >= 1
                        and len(hand) > 1),
                    "evidence": "entity_first_action"})
                continue
            if any(_uses_entity(s, uid) for s in tr[1:]):
                exts.append({
                    "trace": _trace(rec), "depth": rec["depth"],
                    "cap_count": rec["capability"]["cap_count"],
                    "new_items_vs_baseline": new_items,
                    "gain_vs_baseline": gain,
                    "used_at_step": next(
                        i for i, s in enumerate(tr) if _uses_entity(s, uid)),
                    "evidence": "entity_used_after_other_action"})
        out["instances"].append({
            "uid": uid, "cid": cid, "name": ID.name(cid),
            "start_routes": _dedup_routes(starts),
            "extension_routes": _dedup_routes(exts),
            "start_route_count": len(starts),
            "extension_route_count": len(exts),
            "alone_effective": alone_eff,
        })
    out["baseline_without_card"] = {"max_cap": base["max"],
                                    "effective": base["effective"]}
    out["search"] = {"truncated": res.get("truncated"),
                     "nodes": res.get("nodes")}
    return out



