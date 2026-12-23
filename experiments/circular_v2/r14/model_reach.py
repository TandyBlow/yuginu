"""Model 2: tactical reachability probability F(D,G,h).

Three explicitly separated estimators:
  * exists: fraction of h-card physical hands from which SOME legal route
    (existential over favorable internal draw outcomes) reaches G;
  * mdp:    expected optimal reachability probability over h-card hands and
    random future deck order, with visible-information adaptive policy
    (exact Fractions for small virtual decks);
  * mc:     fixed-seed sampling estimator for exists, with Wilson CI.
"""
import random
import time
from fractions import Fraction
from math import comb

from .common import wilson_ci
from .hand_combos import (clean_deck, denominator, enumerate_hand_multisets,
                          physical_deck)
from .vgame_engine import MDP, Oracle
from .vgame_state import initial_state

def _oracle(rules, base_state, goal, oracle_kwargs):
    base = base_state or initial_state(hand={}, deck={})
    return Oracle(rules, base, goal, **(oracle_kwargs or {}))


def reach_exists_fraction(rules, deck, goal, h, *, base_state=None,
                          oracle_kwargs=None):
    t0 = time.perf_counter()
    deck = clean_deck(deck)
    den = denominator(deck, h)
    oracle = _oracle(rules, base_state, goal, oracle_kwargs)
    w_reach = w_unreach = w_unknown = 0
    hands_reach = hands_total = 0
    witness = None
    for hand, rem, weight in enumerate_hand_multisets(deck, h):
        hands_total += 1
        res = oracle.can_achieve(hand, rem)
        if res["status"] == "reachable":
            w_reach += weight
            hands_reach += 1
            if witness is None:
                witness = {"hand": hand, "remaining_deck": rem,
                           "actions": res["witness"]}
        elif res["status"] == "unknown":
            w_unknown += weight
        else:
            w_unreach += weight
    return {
        "method": "exact_exists_enumeration",
        "h": h, "deck_size": sum(deck.values()),
        "denominator": den, "hands_total_multisets": hands_total,
        "hands_reachable_multisets": hands_reach,
        "reachable_numerator": w_reach,
        "unreachable_numerator": w_unreach,
        "unknown_numerator": w_unknown,
        "probability": round(w_reach / den, 10) if den else 0.0,
        "unknown_probability": round(w_unknown / den, 10) if den else 0.0,
        "resolved": w_unknown == 0,
        "witness": witness,
        "oracle_calls": oracle.calls,
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }


def reach_mdp_probability(rules, deck, goal, h, *, base_state=None,
                          oracle_kwargs=None):
    """Exact E[optimal visible-info success prob] over h-card hands."""
    t0 = time.perf_counter()
    deck = clean_deck(deck)
    den = denominator(deck, h)
    base = base_state or initial_state(hand={}, deck={})
    mdp = MDP(rules, goal)
    total = Fraction(0)
    w_sure = w_partial = w_zero = 0
    hand_values = []
    for hand, rem, weight in enumerate_hand_multisets(deck, h):
        st = base.__class__(**{**base.__dict__, "hand": _freeze(hand),
                               "deck": _freeze(rem)})
        val = mdp.value(st)
        total += val * weight
        if val == 1:
            w_sure += weight
        elif val == 0:
            w_zero += weight
        else:
            w_partial += weight
        if len(hand_values) < 12:
            hand_values.append({"hand": hand, "value": str(val)})
    prob = total / den if den else Fraction(0)
    return {
        "method": "exact_mdp_visible_policy",
        "h": h, "deck_size": sum(deck.values()), "denominator": den,
        "probability": round(float(prob), 10),
        "probability_fraction": str(prob),
        "sure_hand_weight": w_sure, "partial_hand_weight": w_partial,
        "zero_hand_weight": w_zero,
        "sample_hand_values": hand_values,
        "mdp_calls": mdp.calls,
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }


def _freeze(mapping):
    from .vgame_state import freeze
    return freeze(mapping)


def reach_exists_mc(rules, deck, goal, h, samples=2000, seed=0, *,
                    base_state=None, oracle_kwargs=None):
    t0 = time.perf_counter()
    deck = clean_deck(deck)
    physical = physical_deck(deck)
    n = len(physical)
    if h > n:
        raise ValueError("h > deck size")
    rng = random.Random(seed)
    oracle = _oracle(rules, base_state, goal, oracle_kwargs)
    hit = miss = unknown = 0
    for _ in range(int(samples)):
        chosen = set(rng.sample(range(n), h))
        hand = {}
        for i in chosen:
            hand[physical[i]] = hand.get(physical[i], 0) + 1
        rem = {k: v for k, v in deck.items()}
        for k, v in hand.items():
            rem[k] -= v
            if rem[k] == 0:
                del rem[k]
        res = oracle.can_achieve(hand, rem)
        if res["status"] == "reachable":
            hit += 1
        elif res["status"] == "unknown":
            unknown += 1
        else:
            miss += 1
    lo, hi = wilson_ci(hit, samples)
    p = hit / samples if samples else 0.0
    return {
        "method": "mc_sampling_exists", "h": h, "deck_size": n,
        "samples": int(samples), "seed": int(seed),
        "reachable": hit, "unreachable": miss, "unknown": unknown,
        "probability": round(p, 8),
        "wilson_95_ci": [lo, hi],
        "oracle_calls": oracle.calls,
        "cache_hits": int(samples - oracle.calls),
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }


def hand_curve(rules, deck, goal, hs, *, method="exact_exists",
               samples=2000, seed=0, base_state=None, oracle_kwargs=None):
    out = []
    for h in hs:
        if method == "exact_exists":
            r = reach_exists_fraction(rules, deck, goal, h,
                                      base_state=base_state,
                                      oracle_kwargs=oracle_kwargs)
        elif method == "mdp":
            r = reach_mdp_probability(rules, deck, goal, h,
                                      base_state=base_state,
                                      oracle_kwargs=oracle_kwargs)
        elif method == "mc":
            r = reach_exists_mc(rules, deck, goal, h, samples=samples,
                                seed=seed, base_state=base_state,
                                oracle_kwargs=oracle_kwargs)
        else:
            raise ValueError("unknown method")
        r = dict(r); r["h"] = h
        out.append(r)
    return out


def physical_bruteforce(rules, deck, goal, h, *, base_state=None):
    """Independent C(N,h) subset enumeration for cross-validation."""
    from itertools import combinations
    from .vgame_engine import Oracle
    from .vgame_state import initial_state
    deck = clean_deck(deck)
    physical = physical_deck(deck)
    n = len(physical)
    base = base_state or initial_state(hand={}, deck={})
    oracle = Oracle(rules, base, goal)
    fav = 0
    total = 0
    for idxs in combinations(range(n), h):
        total += 1
        hand = {}
        for i in idxs:
            hand[physical[i]] = hand.get(physical[i], 0) + 1
        rem = {k: v for k, v in deck.items()}
        for k, v in hand.items():
            rem[k] -= v
            if rem[k] == 0:
                del rem[k]
        if oracle.can_achieve(hand, rem)["status"] == "reachable":
            fav += 1
    return {"numerator": fav, "denominator": total,
            "probability": fav / total if total else 0.0,
            "matches_comb_denominator": total == comb(n, h)}
