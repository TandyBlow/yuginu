"""32-subset entity counterfactual analysis (delta, interaction, Shapley)."""
from itertools import combinations
from math import factorial

from . import model as MD
from . import predicates as PR
from . import solver as SV
from .routes_util import _cap_items

G_PREDS = ("started", "field_value", "two_same_level",
           "extra_summon_possible", "terminal_interaction",
           "normal_slot_and_field", "has_usable_hand",
           "retained_interaction_ge2", "grind_resource",
           "continues_after_cost")
WIN_PREDS = ("effective", "terminal_interaction", "field_value")


def eval_subset(deck, cards, opts=None, solver=None, depth=2, budget=60,
                choice_cap=1):
    sv = solver or SV.Solver(choice_cap=choice_cap)
    st = MD.build_state(deck, cards, opts)
    res = sv.dfs(st, depth=depth, budget=budget)
    recs = [r for r in res.get("records") or ()
            if not r.get("path_stochastic")]
    items, cap_count, effective = set(), 0, False
    gv = {p: False for p in G_PREDS}
    for r in recs:
        cap = r["capability"]
        items |= _cap_items(cap)
        cap_count = max(cap_count, int(cap["cap_count"]))
        if cap["effective"]:
            effective = True
        for p in G_PREDS:
            if p == "continues_after_cost":
                if PR.eval_trace_predicate(p, r):
                    gv[p] = True
            elif not gv[p] and PR.eval_predicate(p, r["state"]):
                gv[p] = True
    gv["effective"] = effective
    gv["cap_ge1"] = cap_count >= 1
    return {"hand": [int(x) for x in cards], "n_cards": len(cards),
            "nodes": res["nodes"], "truncated": res["truncated"],
            "effective": effective, "cap_count": cap_count,
            "cap_items": sorted(repr(x) for x in items), "g": gv,
            "g_set": sorted(k for k, v in gv.items() if v)}


def _shapley(values, n, key):
    """Exact Shapley value of key for each card index over all 2^n subsets."""
    out = [0.0] * n
    fact = [factorial(k) for k in range(n + 1)]
    for i in range(n):
        for mask in range(1 << n):
            if mask & (1 << i):
                continue
            s = bin(mask).count("1")
            w = fact[s] * fact[n - s - 1] / fact[n]
            if key == "cap_count":
                d = values[mask | (1 << i)]["cap_count"] - \
                    values[mask]["cap_count"]
            else:
                d = (1 if values[mask | (1 << i)]["g"][key] else 0) - \
                    (1 if values[mask]["g"][key] else 0)
            out[i] += w * d
    return [round(x, 4) for x in out]


def _marginal(values, n, i, key):
    """Delta_i(S) for all S not containing i (S over remaining cards)."""
    out = {}
    for mask in range(1 << n):
        if mask & (1 << i):
            continue
        m2 = mask | (1 << i)
        if key == "cap_count":
            out[str(mask)] = values[m2]["cap_count"] - \
                values[mask]["cap_count"]
        else:
            out[str(mask)] = int(bool(values[m2]["g"][key])) - \
                int(bool(values[mask]["g"][key]))
    return out


def minimal_winning(values, n, key):
    wins = []
    for mask in range(1 << n):
        ok = (values[mask]["cap_count"] >= 1 if key == "cap_ge1"
              else bool(values[mask]["g"].get(key)))
        if not ok:
            continue
        sub = True
        for m2 in wins:
            if (m2 & mask) == m2:
                sub = False
                break
        if sub:
            wins = [m for m in wins if (mask & m) != m]
            wins.append(mask)
    return wins


def _mask_cards(mask, n):
    return [i for i in range(n) if mask & (1 << i)]


def analyze_hand(deck, hand, opts=None, solver=None, depth=2, budget=60,
                 choice_cap=1, cache=True):
    hand = [int(x) for x in hand]
    n = len(hand)
    sv = solver or SV.Solver(choice_cap=choice_cap, use_cache=cache)
    start_hits = sv.cache_hits
    values = {}
    for mask in range(1 << n):
        cards = [hand[i] for i in range(n) if mask & (1 << i)]
        values[mask] = eval_subset(deck, cards, opts, solver=sv,
                                   depth=depth, budget=budget,
                                   choice_cap=choice_cap)
    results = {
        "hand": hand, "n": n, "subsets": {
            str(m): {"present": _mask_cards(m, n),
                     "n_cards": values[m]["n_cards"],
                     "effective": values[m]["effective"],
                     "cap_count": values[m]["cap_count"],
                     "g_set": values[m]["g_set"],
                     "truncated": values[m]["truncated"]}
            for m in range(1 << n)},
        "marginals": {}, "interactions": {}, "minimal_winning": {},
        "shapley": {}, "card_summary": [],
        "cache_hits": sv.cache_hits - start_hits,
        "total_nodes": sum(v["nodes"] for v in values.values()),
        "negative_deltas": 0, "all_32_computed": n == 5,
    }
    neg = 0
    keys = ("cap_count",) + tuple(G_PREDS) + ("effective", "cap_ge1")
    for key in keys:
        marg = {i: _marginal(values, n, i, key) for i in range(n)}
        if key in ("cap_count",) + G_PREDS:
            for i in range(n):
                neg += sum(1 for d in marg[i].values() if d < 0)
        inter = {}
        for i, j in combinations(range(n), 2):
            ds = {}
            for mask in range(1 << n):
                if mask & (1 << i) or mask & (1 << j):
                    continue
                base = marg[i][str(mask)]
                withj = marg[i][str(mask | (1 << j))]
                ds[str(mask)] = withj - base
            inter[f"{i},{j}"] = ds
        results["marginals"][key] = {str(i): marg[i] for i in range(n)}
        if key in ("cap_count", "effective", "cap_ge1") + tuple(G_PREDS) + (
                "field_value",):
            results["interactions"][key] = inter
            results["minimal_winning"][key] = [
                _mask_cards(m, n) for m in minimal_winning(values, n, key)]
            results["shapley"][key] = _shapley(values, n, key)
    results["negative_deltas"] = neg
    for i in range(n):
        full = (1 << n) - 1
        alone = values[1 << i]["cap_count"] - values[0]["cap_count"]
        without = full & ~(1 << i)
        marg_full = values[full]["cap_count"] - values[without]["cap_count"]
        results["card_summary"].append({
            "i": i, "cid": hand[i], "alone_delta": alone,
            "full_marginal": marg_full,
            "in_minimal_winning": {
                k: sum(1 for w in results["minimal_winning"][k] if i in w)
                for k in results["minimal_winning"]},
        })
    return results
