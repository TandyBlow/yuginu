"""Deck-level interval evaluation over exact opening-hand distribution."""
import random
import time

from .interval_core import solve_interval
from .ref_state import opening_states


def ordered_openings(deck0, deck1, *, hand_size=3, hand1_size=None,
                     horizon=4, lp=4000, active=0, allocation="mass",
                     seed=0):
    items = list(opening_states(deck0, deck1, hand_size=hand_size,
                                hand1_size=hand1_size, horizon=horizon,
                                lp=lp, active=active))
    if allocation == "mass":
        items.sort(key=lambda it: (-it[1], repr(it[0])))
    elif allocation == "random":
        rnd = random.Random(seed)
        rnd.shuffle(items)
    elif allocation == "given":
        pass
    else:
        raise ValueError("unknown allocation " + str(allocation))
    return items


def evaluate_interval_deck(deck0, deck1, *, hand_size=3, hand1_size=None,
                           horizon=4, lp=4000, active=0,
                           self_rule="max", opp_rule="min",
                           budget_nodes=None, allocation="mass", seed=0,
                           memo=None):
    t0 = time.perf_counter()
    memo = memo if memo is not None else {}
    items = ordered_openings(deck0, deck1, hand_size=hand_size,
                             hand1_size=hand1_size, horizon=horizon,
                             lp=lp, active=active, allocation=allocation,
                             seed=seed)
    budget = None if budget_nodes is None else int(budget_nodes)
    used = 0
    L = U = 0.0
    exact_states = partial_states = 0
    hits = 0
    for st, p in items:
        remaining = None if budget is None else max(0, budget - used)
        # solve_interval consumes only nonterminal expansions; terminals free
        res = solve_interval(st, self_rule, opp_rule, budget_nodes=remaining,
                             memo=memo)
        used += res["stats"]["nodes"]
        hits += res["stats"]["memo_hits"]
        L += p * res["L"]
        U += p * res["U"]
        if res["complete"]:
            exact_states += 1
        else:
            partial_states += 1
    return {
        "L": round(L, 12), "U": round(U, 12),
        "width": round(U - L, 12),
        "exact": abs(U - L) <= 1e-9,
        "complete": partial_states == 0,
        "opening_states": len(items),
        "states_exact": exact_states, "states_partial": partial_states,
        "nodes_used": used, "budget_nodes": budget,
        "memo_hits": hits, "memo_size": len(memo),
        "allocation": allocation, "self_rule": self_rule,
        "opp_rule": opp_rule,
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }
