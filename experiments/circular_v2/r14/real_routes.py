"""Route-database math for real-deck R14 experiments (no engine calls)."""
import itertools
import random
import time
from collections import Counter
from math import comb
from pathlib import Path

from . import common
from .hand_combos import enumerate_hand_multisets


def load_ydk(path):
    main, extra = Counter(), Counter()
    sec = None
    for ln in Path(path).read_text(encoding="utf-8-sig").splitlines():
        ln = ln.strip()
        if ln.startswith("#main"):
            sec = "main"; continue
        if ln.startswith("#extra"):
            sec = "extra"; continue
        if ln.startswith("#"):
            sec = None; continue
        if ln and sec and ln.lstrip("-").isdigit():
            (main if sec == "main" else extra)[int(ln)] += 1
    return {"main": main, "extra": extra,
            "main_size": sum(main.values()),
            "extra_size": sum(extra.values())}


def _sdict(d):
    return {str(int(k)): int(v) for k, v in dict(d).items() if int(v) > 0}


def route_cond(route):
    hm = tuple(sorted((str(int(k)), int(v)) for k, v in
                      (route.get("hand_min") or {}).items()))
    dm = tuple(sorted((str(int(k)), int(v)) for k, v in
                      (route.get("deck_min") or {}).items()))
    em = tuple(sorted((str(int(k)), int(v)) for k, v in
                      (route.get("extra_min") or {}).items()))
    return {"hand_min": hm, "deck_min": dm, "extra_min": em}


def filter_routes(routes, main, extra):
    """Keep routes whose explicit card requirements fit deck and extra."""
    main_s, extra_s = _sdict(main), _sdict(extra)
    out = []
    for r in routes:
        c = route_cond(r)
        if any(extra_s.get(k, 0) < v for k, v in c["extra_min"]):
            continue
        if any(main_s.get(k, 0) < v + dict(c["hand_min"]).get(k, 0)
               for k, v in c["deck_min"]):
            continue
        if any(main_s.get(k, 0) < v for k, v in c["hand_min"]):
            continue
        out.append(c)
    # dedupe identical explicit requirements
    uniq = {}
    for c in out:
        key = (c["hand_min"], c["deck_min"], c["extra_min"])
        uniq[key] = c
    return list(uniq.values())


def cond_feasible(cond, hand, deck_counts):
    hm = cond["hand_min"]
    for k, v in hm:
        if hand.get(k, 0) < v:
            return False
    for k, v in cond["deck_min"]:
        if deck_counts.get(k, 0) - hand.get(k, 0) < v:
            return False
    return True


def any_feasible(conds, hand, deck_counts):
    for c in conds:
        if cond_feasible(c, hand, deck_counts):
            return True
    return False


def f_curve(conds, deck_counts, hs=(1, 2, 3, 4, 5)):
    t0 = time.perf_counter()
    deck_counts = _sdict(deck_counts)
    n = sum(deck_counts.values())
    out = []
    for h in hs:
        den = comb(n, h)
        good = 0
        hands = 0
        witness = None
        for hand, _rem, w in enumerate_hand_multisets(dict(deck_counts), h):
            hands += 1
            if any_feasible(conds, hand, deck_counts):
                good += w
                if witness is None:
                    witness = {str(k): v for k, v in sorted(hand.items())}
        out.append({"h": h, "probability": round(good / den, 10),
                    "numerator": good, "denominator": den,
                    "hands_multisets": hands, "witness_hand": witness})
    return {"curve": out, "elapsed_sec": round(time.perf_counter() - t0, 4)}


def min_k(conds, deck_counts, max_h=None):
    deck_counts = _sdict(deck_counts)
    n = sum(deck_counts.values())
    max_h = min(max_h or n, n)
    for h in range(0, max_h + 1):
        den = comb(n, h)
        good = 0
        witness = None
        for hand, _rem, w in enumerate_hand_multisets(dict(deck_counts), h):
            if any_feasible(conds, hand, deck_counts):
                good += w
                if witness is None:
                    witness = {str(k): v for k, v in sorted(hand.items())}
        if good > 0:
            return {"k": h, "probability_at_k": round(good / den, 10),
                    "witness_hand": witness}
    return {"k": None, "status": "proven_unreachable_in_route_db"}


def waiting_mc(conds, deck_counts, opening=5, samples=2000, seed=7,
               H_values=(1, 2, 3, 5, 10), all_draws=True):
    """First-hit extra draws after opening; physical without-replacement MC."""
    t0 = time.perf_counter()
    deck_counts = _sdict(deck_counts)
    physical = []
    for card, cnt in sorted(deck_counts.items()):
        physical.extend([card] * int(cnt))
    n = len(physical)
    rng = random.Random(seed)
    Hmax = max(H_values) if not all_draws else max(max(H_values), n - opening)
    first = [0] * (Hmax + 1)
    never = 0
    for _ in range(int(samples)):
        perm = physical[:]
        rng.shuffle(perm)
        hand = Counter(perm[:opening])
        hit = None
        for k in range(0, Hmax + 1):
            if any_feasible(conds, hand, deck_counts):
                hit = k
                break
            if k < Hmax:
                hand[perm[opening + k]] += 1
        if hit is None:
            never += 1
        else:
            first[hit] += 1
    dist = {str(k): first[k] / samples for k in range(Hmax + 1)
            if first[k] or k <= opening}
    out = []
    for H in H_values:
        gt = sum(first[k] for k in range(H + 1, Hmax + 1)) + never
        r_h = sum(k * first[k] for k in range(0, min(H, Hmax) + 1))
        r_h += H * sum(first[k] for k in range(H + 1, Hmax + 1)) + H * never
        n_le = sum(first[:min(H, Hmax) + 1])
        out.append({"H": H, "R_H": round(r_h / samples, 8),
                    "P_T_le_H": round(n_le / samples, 8),
                    "P_T_le_H_wilson_ci": common.wilson_ci(n_le, samples),
                    "P_T_gt_H": round(gt / samples, 8)})
    return {"samples": int(samples), "seed": int(seed), "opening": opening,
            "Hmax": Hmax, "first_hit_extra_draws": dist,
            "never_within_all_draws": round(never / samples, 8),
            "P_T_infinity_wilson_ci": common.wilson_ci(never, samples),
            "H_sensitivity": out,
            "elapsed_sec": round(time.perf_counter() - t0, 4)}


def static_possible(conds, deck_counts):
    """Whether some full-deck hand can satisfy a route condition."""
    deck_counts = _sdict(deck_counts)
    full = dict(deck_counts)
    for c in conds:
        if cond_feasible(c, full, deck_counts):
            return True
    return False

