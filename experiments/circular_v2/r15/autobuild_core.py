"""Shared pool, legal-deck enumeration and neighbor operators for R15 autobuild."""
from collections import Counter
from itertools import product
import time

from .interval_deck import evaluate_interval_deck
from .ref_solver import evaluate_opening

POOL = ("starter", "big", "res", "burn2", "neg", "draw2", "syn_a", "syn_b")
DECK_SIZE = 6
CAP = 3
OPPONENT = {"res": 2, "big": 1, "burn2": 1, "neg": 1}
HAND_SIZE = 3
HORIZON = 2
LP = 2000
SELF_RULE = "max"
OPP_RULE = "min"
SELF_POLICY = "optimal"
OPP_POLICY = "minimax"


def deck_tuple(counts):
    out = []
    for name in POOL:
        out.extend([name] * int(counts.get(name, 0)))
    return tuple(sorted(out))


def counts_of(deck):
    return dict(Counter(deck))


def enumerate_decks(pool=POOL, size=DECK_SIZE, cap=CAP):
    out = []

    def rec(i, left, cur):
        if i == len(pool) - 1:
            if left <= cap:
                d = dict(cur)
                if left:
                    d[pool[i]] = left
                out.append(deck_tuple(d))
            return
        for c in range(min(cap, left) + 1):
            if c:
                cur[pool[i]] = c
            rec(i + 1, left - c, cur)
            cur.pop(pool[i], None)

    rec(0, size, {})
    return sorted(set(out))


def swap_distance(a, b):
    ca, cb = Counter(a), Counter(b)
    return sum(max(0, ca[x] - cb[x]) for x in set(ca) | set(cb))


def distances_ok(a, b, k):
    return swap_distance(a, b) <= k


def neighbors(deck, all_decks, k=1):
    return [d for d in all_decks if d != deck and distances_ok(deck, d, k)]


def to_counts(deck):
    return {k: v for k, v in sorted(Counter(deck).items())}


def eval_interval(deck, budget_nodes=None, allocation="mass", seed=0):
    t0 = time.perf_counter()
    r = evaluate_interval_deck(
        to_counts(deck), OPPONENT, hand_size=HAND_SIZE, horizon=HORIZON,
        lp=LP, self_rule=SELF_RULE, opp_rule=OPP_RULE,
        budget_nodes=budget_nodes, allocation=allocation, seed=seed)
    r["wall_sec"] = round(time.perf_counter() - t0, 5)
    return r


def eval_exact_reference(deck):
    r = evaluate_opening(
        to_counts(deck), OPPONENT, hand_size=HAND_SIZE, horizon=HORIZON,
        lp=LP, self_policy=SELF_POLICY, opp_policy=OPP_POLICY)
    return {
        "deck": list(deck), "W": round(r["p_self_win"], 10),
        "outcomes": {k: round(r[k], 10) for k in
                     ("p_self_win", "p_opp_win", "p_draw",
                      "p_unresolved", "p_target_resolved")},
        "opening_states": r["opening_states"], "memo_states": r["memo_states"],
        "elapsed_sec": r["elapsed_sec"],
    }


ALL_DECKS = enumerate_decks()


def starts(all_decks=None):
    by_key = {tuple(sorted(d)): d for d in (all_decks or ALL_DECKS)}
    fixed = {
        "existing_strong": ("big", "burn2", "neg", "res", "res", "starter"),
        "low_win": ("burn2", "neg", "syn_a", "syn_a", "syn_a", "syn_b"),
        "copies_3_heavy": ("res", "res", "res", "syn_a", "syn_a", "syn_a"),
        "single_tactic": ("burn2", "burn2", "burn2", "neg", "neg", "neg"),
        "diverse": ("big", "burn2", "draw2", "neg", "res", "starter"),
    }
    out = {k: tuple(sorted(v)) for k, v in fixed.items()}
    # legal fallbacks if a fixed tuple breaks cap/size assumptions
    out = {k: v for k, v in out.items() if v in by_key}
    return out
