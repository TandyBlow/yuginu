"""Effect-level and deck-inclusion value operations."""
import copy
import random
import time
from dataclasses import replace
from fractions import Fraction
from math import comb

from . import common
from .hand_combos import (clean_deck, enumerate_hand_multisets,
                          physical_deck, replace_card)
from .model_equiv import equivalent_hand_count, equivalent_change
from .model_hand_size import min_hand_size
from .model_reach import reach_exists_fraction
from .model_waiting import waiting_exact
from .vgame_engine import MDP, Oracle
from .vgame_state import freeze, initial_state


def rules_without_effect(rules, card, eid):
    r = copy.deepcopy(rules)
    effs = r["cards"].get(card, {}).get("effects", [])
    r["cards"][card]["effects"] = [e for e in effs if e.get("eid") != eid]
    return r


def mdp_state_value(rules, hand, deck, goal, *, lp_opp=8000,
                    base_state=None):
    base = base_state or initial_state(hand={}, deck={}, lp_opp=lp_opp)
    m = MDP(rules, goal)
    st = replace(base, hand=freeze(hand), deck=freeze(deck))
    val = m.value(st)
    return val


def fixed_state_effect_value(rules, hand, deck, goal, card, eid, *,
                             lp_opp=8000, base_state=None):
    """Value of allowing minus forbidding an effect at one fixed state."""
    full = mdp_state_value(rules, hand, deck, goal, lp_opp=lp_opp,
                           base_state=base_state)
    r2 = rules_without_effect(rules, card, eid)
    off = mdp_state_value(r2, hand, deck, goal, lp_opp=lp_opp,
                          base_state=base_state)
    return {
        "card": card, "effect": eid, "hand": hand, "deck": deck,
        "goal": goal, "lp_opp": lp_opp,
        "allowed_value": str(full), "allowed_probability": round(float(full), 8),
        "forbidden_value": str(off), "forbidden_probability": round(float(off), 8),
        "delta_probability": round(float(full - off), 8),
    }


def _deck_metrics(rules, deck, goal, hs=(1, 2, 3, 4)):
    deck = clean_deck(deck)
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal,
                    max_nodes=20000, time_limit=10.0)
    curve = []
    for h in hs:
        curve.append({"h": h,
                      "probability": reach_exists_fraction(
                          rules, deck, goal, h)["probability"]})
    f = lambda hand, rem: oracle.can_achieve(hand, rem)["status"]
    wt = waiting_exact(f, {}, deck, H_values=(0, 1, 2, 3, 4, 5, 6))
    k = min_hand_size(rules, deck, goal)
    return {
        "deck": deck, "deck_size": sum(deck.values()),
        "K": k.get("k"), "K_status": k.get("status"),
        "F_curve": curve,
        "F_by_h": {str(r["h"]): r["probability"] for r in curve},
        "R_H4": wt["H_sensitivity"]["4"]["R_H"],
        "R_H6": wt["H_sensitivity"]["6"]["R_H"],
        "P_T_infinity": wt["P_T_infinity"],
        "waiting_ok": wt["probability_sums_to_one"],
    }


def paired_mc_variants(rules, variants, goal, h, samples=3000, seed=7):
    """Common-random-number sampling across deck variants (paired seeds)."""
    t0 = time.perf_counter()
    decks = {k: clean_deck(v) for k, v in variants.items()}
    n = next(iter(decks.values()))
    size = sum(n.values())
    physicals = {k: physical_deck(v) for k, v in decks.items()}
    oracles = {k: Oracle(rules, initial_state(hand={}, deck={}), goal)
               for k in decks}
    rng = random.Random(seed)
    ind = {k: [] for k in decks}
    for _ in range(int(samples)):
        idxs = sorted(rng.sample(range(size), h))
        for k, v in decks.items():
            phy = physicals[k]
            hand = {}
            for i in idxs:
                hand[phy[i]] = hand.get(phy[i], 0) + 1
            rem = dict(v)
            for c, cnum in hand.items():
                rem[c] -= cnum
                if rem[c] == 0:
                    del rem[c]
            ind[k].append(1 if oracles[k].can_achieve(hand, rem)["status"] ==
                          "reachable" else 0)
    summary = {}
    means = {}
    for k, vals in ind.items():
        m = sum(vals) / len(vals)
        means[k] = m
        summary[k] = {
            "samples": len(vals), "mean": round(m, 8),
            "wilson_ci": common.wilson_ci(sum(vals), len(vals)),
        }
    keys = list(ind)
    if "AB" in ind and "A" in ind and "B" in ind and "00" in ind:
        vals = [a - b - c + d for a, b, c, d in
                zip(ind["AB"], ind["A"], ind["B"], ind["00"])]
        m = sum(vals) / len(vals)
        var = sum((x - m) ** 2 for x in vals) / max(1, len(vals) - 1)
        se = (var / len(vals)) ** 0.5
        summary["interaction_paired"] = {
            "mean": round(m, 8),
            "ci95": [round(m - 1.96 * se, 8), round(m + 1.96 * se, 8)],
            "se": round(se, 8),
        }
    return {"seed": int(seed), "h": h, "samples": int(samples),
            "variants": summary, "means": means,
            "elapsed_sec": round(time.perf_counter() - t0, 4)}


def reoptimize_deck(rules, goal, fixed_counts, variable_pool, total_size,
                    h_metric=3, max_solutions=5):
    """Exhaustively enumerate remaining counts (no deck shrinkage)."""
    t0 = time.perf_counter()
    fixed = clean_deck(fixed_counts)
    left = int(total_size) - sum(fixed.values())
    if left < 0:
        raise ValueError("fixed counts exceed total size")
    pool = [c for c in sorted(set(variable_pool)) if c not in fixed]
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal,
                    max_nodes=20000)
    results = []
    n_evals = 0

    def f_score(deck):
        nonlocal n_evals
        n_evals += 1
        return reach_exists_fraction(rules, deck, goal, h_metric)["probability"]

    def rec(i, left, cur):
        if i == len(pool):
            if left == 0:
                deck = dict(fixed)
                for k, v in cur.items():
                    if v:
                        deck[k] = deck.get(k, 0) + v
                results.append((f_score(deck), dict(deck)))
            return
        name = pool[i]
        for k in range(0, min(3, left) + 1):
            if k:
                cur[name] = k
            rec(i + 1, left - k, cur)
            if k:
                del cur[name]

    rec(0, left, {})
    results.sort(key=lambda x: (-x[0], str(sorted(x[1].items()))))
    top = [{"F_h%d" % h_metric: round(sc, 10), "deck": d}
           for sc, d in results[:max_solutions]]
    return {
        "fixed_counts": fixed, "variable_pool": pool,
        "total_size": total_size, "h_metric": h_metric,
        "evaluated_decks": n_evals, "top": top,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
