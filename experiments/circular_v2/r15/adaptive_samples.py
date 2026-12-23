"""Paired opening-state sample distribution for adaptive budget allocation."""
from collections import Counter

from .interval_core import solve_interval
from .pair_coupling import all_permutations, diff_slots, physical_cards
from .pair_coupling import make_opening_state
from .ref_solver import evaluate_opening, solve_vec

DECK0 = {"res": 2, "starter": 1, "big": 1, "burn2": 1, "blank": 1}
DECK1 = {"res": 2, "draw2": 1, "big": 1, "burn2": 1, "blank": 1}
OPP = {"res": 2, "neg": 1, "big": 1}
HAND = 3
HORIZON = 2
LP = 2000
REMOVE = "starter"
ADD = "draw2"


def _summary_state(s):
    from ..r14.vgame_state import thaw
    return {"hand": [thaw(s.hand[0]), thaw(s.hand[1])],
            "deck": [thaw(s.deck[0]), thaw(s.deck[1])],
            "lp": list(s.lp), "ply": s.ply, "active": s.active}


def build_samples(verbose=False):
    sl = diff_slots(DECK0, REMOVE, ADD)
    cards0, cards1 = sl["cards0"], sl["cards1"]
    opp_cards = physical_cards(OPP)
    n0, n1 = len(cards0), len(opp_cards)
    total = 1
    import math
    total = math.factorial(n0) * math.factorial(n1)
    counts = Counter()
    for p0 in all_permutations(n0):
        for p1 in all_permutations(n1):
            s0, _d0 = make_opening_state(cards0, opp_cards, list(p0),
                                         list(p1), hand_size=HAND,
                                         horizon=HORIZON, lp=LP)
            s1, _d1 = make_opening_state(cards1, opp_cards, list(p0),
                                         list(p1), hand_size=HAND,
                                         horizon=HORIZON, lp=LP)
            counts[(s0, s1)] += 1
    exact_memo = {}
    samples = []
    full_cost = 0
    merged_zero = 0
    for idx, ((s0, s1), c) in enumerate(sorted(
            counts.items(), key=lambda it: (-it[1], repr(it[0][0])))):
        w0 = solve_vec(s0, "greedy", "greedy", exact_memo)[0]
        w1 = solve_vec(s1, "greedy", "greedy", exact_memo)[0]
        r0 = solve_interval(s0, "greedy", "greedy", budget_nodes=None)
        r1 = solve_interval(s1, "greedy", "greedy", budget_nodes=None)
        ok = abs(r0["L"] - w0) < 1e-9 and abs(r1["L"] - w1) < 1e-9
        if not ok:
            raise RuntimeError("interval full mismatch on sample %d" % idx)
        n0s, n1s = r0["stats"]["nodes"], r1["stats"]["nodes"]
        full_cost += n0s + n1s
        samples.append({
            "id": idx, "weight": c / total, "count": c,
            "state0": s0, "state1": s1,
            "exact_w0": w0, "exact_w1": w1,
            "exact_delta": w1 - w0,
            "full_nodes0": n0s, "full_nodes1": n1s,
            "summary0": _summary_state(s0), "summary1": _summary_state(s1),
        })
    ex0 = evaluate_opening(DECK0, OPP, hand_size=HAND, horizon=HORIZON, lp=LP,
                           self_policy="greedy", opp_policy="greedy")
    ex1 = evaluate_opening(DECK1, OPP, hand_size=HAND, horizon=HORIZON, lp=LP,
                           self_policy="greedy", opp_policy="greedy")
    exact_delta = ex1["p_self_win"] - ex0["p_self_win"]
    weighted_delta = sum(s["weight"] * s["exact_delta"] for s in samples)
    out = {
        "schema": "r15_adaptive_samples_v1",
        "config": {"deck0": DECK0, "deck1": DECK1, "opponent": OPP,
                   "hand_size": HAND, "horizon": HORIZON, "lp": LP,
                   "remove_card": REMOVE, "add_card": ADD,
                   "self_policy": "greedy", "opp_policy": "greedy"},
        "permutations_total": total,
        "unique_state_pairs": len(samples),
        "weight_values": sorted(set(s["count"] for s in samples)),
        "full_cost_total_nodes": full_cost,
        "exact_W0": round(ex0["p_self_win"], 10),
        "exact_W1": round(ex1["p_self_win"], 10),
        "exact_delta": round(exact_delta, 10),
        "weighted_samples_delta": round(weighted_delta, 10),
        "delta_consistent": abs(weighted_delta - exact_delta) < 1e-9,
        "samples": samples,
    }
    if verbose:
        print("adaptive samples:", len(samples), "perms", total,
              "weights", out["weight_values"], "full_cost", full_cost,
              "exact_delta", out["exact_delta"])
    return out
