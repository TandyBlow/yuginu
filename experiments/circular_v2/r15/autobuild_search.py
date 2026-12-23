"""Budgeted local search and interval-pruned replacement search for R15."""
import random

from .autobuild_core import (ALL_DECKS, OPPONENT, HAND_SIZE, HORIZON,
                             LP, eval_interval, neighbors, swap_distance)
from .pair_sim import run_paired_trial

TOL = 1e-9
_DIST = swap_distance


def _paired_diag(deck0, deck1, trials=40, seed=11):
    """Paired slot-coupled MC diagnostic (greedy policies, not exact truth)."""
    n10 = n01 = n11 = n00 = merged = 0
    for k in range(trials):
        r = run_paired_trial(
            list(deck0), list(deck1), [c for c, n in sorted(OPPONENT.items())
                                       for _ in range(n)],
            seed * 1000 + k, hand_size=HAND_SIZE, horizon=HORIZON, lp=LP,
            self_policy="greedy", opp_policy="greedy")
        a, b = r["w0"], r["w1"]
        if a and b:
            n11 += 1
        elif a and not b:
            n10 += 1
        elif b and not a:
            n01 += 1
        else:
            n00 += 1
        merged += int(r["merged"])
    return {"trials": trials, "w10_win_to_loss": n10,
            "w01_loss_to_win": n01, "w11": n11, "w00": n00,
            "merged": merged, "mc_delta": round((n01 - n10) / trials, 4)}


def local_search(start, max_steps=8, paired_diag=True, diag_seed=11):
    cur = tuple(sorted(start))
    cur_res = eval_interval(cur)
    steps = []
    proof = {"evaluated": 0, "proven_improve": 0,
             "rejected_proven": 0, "undecided": 0}
    for _ in range(max_steps):
        neigh = neighbors(cur, ALL_DECKS, k=1)
        best = None
        best_res = None
        for cand in neigh:
            r = eval_interval(cand)
            proof["evaluated"] += 1
            if r["L"] > cur_res["U"] + TOL or \
                    (abs(r["L"] - r["U"]) <= 1e-12 and r["L"] > cur_res["L"] + TOL):
                proof["proven_improve"] += 1
                if best is None or r["L"] > best_res["L"] + TOL:
                    best, best_res = cand, r
            elif r["U"] <= cur_res["L"] + TOL:
                proof["rejected_proven"] += 1
            elif abs(r["L"] - r["U"]) <= 1e-12:
                proof["rejected_proven"] += 1
            else:
                proof["undecided"] += 1
        if best is None:
            break
        rec = {
            "from": list(cur), "to": list(best),
            "removed": list(sorted(set(cur) - set(best))),
            "added": list(sorted(set(best) - set(cur))),
            "before_L": cur_res["L"], "before_U": cur_res["U"],
            "after_L": best_res["L"], "after_U": best_res["U"],
            "delta_exact": round(best_res["L"] - cur_res["L"], 10),
            "proof": "proven_by_interval_bounds",
            "paired_samples": _paired_diag(cur, best, seed=diag_seed + len(steps))
            if paired_diag else None,
            "replanning": {
                "opening_states_before": cur_res["opening_states"],
                "opening_states_after": best_res["opening_states"],
                "nodes_before": cur_res["nodes_used"],
                "nodes_after": best_res["nodes_used"],
                "memo_states_after": best_res["memo_size"],
                "solver": "full interval DP re-solve of candidate deck",
            },
        }
        steps.append(rec)
        cur, cur_res = best, best_res
    return {"final": list(cur), "W": cur_res["L"],
            "outcomes": None, "steps": steps, "proof": proof,
            "final_eval": {k: cur_res[k] for k in
                           ("L", "U", "opening_states", "nodes_used",
                            "memo_size", "elapsed_sec")}}


def mixed_search(deck, seed=0, n2=16, n3=16, prune_budget=80, max_rounds=2):
    """Two/three-card replacement search with interval pruning."""
    rnd = random.Random(seed)
    cur = tuple(sorted(deck))
    cur_res = eval_interval(cur)
    steps = []
    stats = {"sampled2": 0, "sampled3": 0, "budget_evals": 0,
             "pruned_by_upper": 0, "proven_improve": 0,
             "full_resolved": 0, "rejected_after_full": 0,
             "undecided": 0}
    for rnd_i in range(max_rounds):
        pool2 = [d for d in ALL_DECKS if d != cur and
                 _DIST(cur, d) == 2]
        pool3 = [d for d in ALL_DECKS if d != cur and
                 _DIST(cur, d) == 3]
        cands = rnd.sample(pool2, min(n2, len(pool2))) + \
            rnd.sample(pool3, min(n3, len(pool3)))
        stats["sampled2"] += min(n2, len(pool2))
        stats["sampled3"] += min(n3, len(pool3))
        best, best_res = None, None
        for cand in cands:
            part = eval_interval(cand, budget_nodes=prune_budget)
            stats["budget_evals"] += 1
            if part["U"] <= cur_res["L"] + TOL:
                stats["pruned_by_upper"] += 1
                continue
            if part["L"] > cur_res["U"] + TOL:
                stats["proven_improve"] += 1
            full = eval_interval(cand)
            stats["full_resolved"] += 1
            if full["L"] <= cur_res["L"] + TOL:
                stats["rejected_after_full"] += 1
                continue
            if best is None or full["L"] > best_res["L"] + TOL:
                best, best_res = cand, full
        if best is None:
            break
        k = _DIST(cur, best)
        steps.append({
            "from": list(cur), "to": list(best), "k": k,
            "removed": list(sorted(set(cur) - set(best))),
            "added": list(sorted(set(best) - set(cur))),
            "before_L": cur_res["L"], "before_U": cur_res["U"],
            "after_L": best_res["L"], "after_U": best_res["U"],
            "delta_exact": round(best_res["L"] - cur_res["L"], 10),
            "proof": "proven_by_interval_bounds",
            "paired_samples": _paired_diag(cur, best, seed=seed + 100 + rnd_i)
            if k == 1 else None,
            "replanning": {
                "opening_states_before": cur_res["opening_states"],
                "opening_states_after": best_res["opening_states"],
                "nodes_before": cur_res["nodes_used"],
                "nodes_after": best_res["nodes_used"],
                "memo_states_after": best_res["memo_size"],
                "solver": "full interval DP re-solve after budget screening",
            },
        })
        cur, cur_res = best, best_res
    return {"final": list(cur), "W": cur_res["L"], "steps": steps,
            "stats": stats,
            "final_eval": {k: cur_res[k] for k in
                           ("L", "U", "opening_states", "nodes_used",
                            "memo_size", "elapsed_sec")}}
