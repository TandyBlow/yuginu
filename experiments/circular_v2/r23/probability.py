"""Exact opening-hand probabilities (DP) with role occupancy and compat."""
from collections import defaultdict
from itertools import combinations
import math
import random

from . import identity as ID

CATS = ("starter_any", "starter_direct", "starter_pseudo", "starter_indirect",
        "starter_conditional", "extender_any", "extender_pre", "extender_post",
        "plus_earner", "interaction", "revive_utility", "engine_piece",
        "brick_in_hand")
_BIT = {c: i for i, c in enumerate(CATS)}


def _cats_for(roles):
    out = set()
    for k, v in (roles or {}).items():
        st = v.get("status") if isinstance(v, dict) else v
        if st in ("no_evidence", "semantic_unsupported"):
            continue
        if k.startswith("starter"):
            out.add("starter_any")
        if k in _BIT:
            out.add(k)
        if k.startswith("extender"):
            out.add("extender_any")
    return out


def card_role_table(deck, roles_map):
    main = list(deck.get("main") or [])
    counts = defaultdict(int)
    for c in main:
        counts[int(c)] += 1
    table = {}
    for c in sorted(counts):
        r = None
        if roles_map:
            r = roles_map.get(str(c)) or roles_map.get(c)
        roles = (r or {}).get("roles") if isinstance(r, dict) and "roles" in r \
            else (r or {})
        cs = sorted(_cats_for(roles))
        mask = 0
        for k in cs:
            mask |= 1 << _BIT[k]
        table[c] = {"count": counts[c], "roles": cs, "mask": mask,
                    "name": r.get("name") if isinstance(r, dict) else ID.name(c)}
    return table


def _dp(items, hand_size):
    """Exact count of hands by (size, role mask)."""
    dp = {(0, 0): 1}
    for c, info in items:
        cnt = info["count"]
        mask = info["mask"]
        nxt = {}
        for (sz, m), ways in dp.items():
            max_k = min(cnt, hand_size - sz)
            for k in range(max_k + 1):
                key = (sz + k, m | (mask if k else 0))
                nxt[key] = nxt.get(key, 0) + ways * math.comb(cnt, k)
        dp = nxt
    return dp


def _mask_prob(dp, hand_size, pred):
    total = sum(w for (sz, m), w in dp.items() if sz == hand_size and pred(m))
    allw = sum(w for (sz, m), w in dp.items() if sz == hand_size)
    return total / allw if allw else 0.0


def exact_opening(deck, roles_map, hand_size=5):
    table = card_role_table(deck, roles_map)
    total_cards = sum(v["count"] for v in table.values())
    h = min(hand_size, total_cards)
    items = sorted(table.items())
    dp = _dp(items, h)
    total = sum(w for (sz, m), w in dp.items() if sz == h)
    present = {}
    for cat in CATS:
        bit = 1 << _BIT[cat]
        present[cat] = _mask_prob(dp, h, lambda m, bit=bit: bool(m & bit))
    starter = 1 << _BIT["starter_any"]
    ext_any = 1 << _BIT["extender_any"]
    pairs = {
        "starter_and_extender": _mask_prob(
            dp, h, lambda m: (m & starter) and (m & ext_any)),
        "starter_with_extender_cond": _ratio(
            _mask_prob(dp, h, lambda m: (m & starter) and (m & ext_any)),
            _mask_prob(dp, h, lambda m: bool(m & starter))),
        "starter_direct_and_plus": _mask_prob(
            dp, h, lambda m: (m & (1 << _BIT["starter_direct"])) and
            (m & (1 << _BIT["plus_earner"]))),
    }
    # number of hands containing at least k cards with any non-brick role
    useful_cids = [c for c, v in table.items()
                   if any(x for x in v["roles"] if x != "brick_in_hand")]
    useful_count = sum(table[c]["count"] for c in useful_cids)
    occ = {}
    for k in range(0, h + 1):
        ways = 0
        for j in range(max(0, k), min(useful_count, h) + 1):
            if k != j and k != 0:
                continue
            if k == 0:
                ways = math.comb(total_cards - useful_count, h)
            else:
                ways = math.comb(useful_count, k) * math.comb(
                    total_cards - useful_count, h - k)
            break
        occ[str(k)] = ways / total if total else 0.0
    # distribution of count of "primary role" cards (starter/extender/plus)
    primary_cids = [c for c, v in table.items()
                    if any(x in v["roles"] for x in
                           ("starter_any", "extender_any", "plus_earner"))]
    primary_n = sum(table[c]["count"] for c in primary_cids)
    primary_dist = {
        str(k): (math.comb(primary_n, k) * math.comb(total_cards - primary_n,
                                                      h - k) / total)
        for k in range(0, min(h, primary_n) + 1)} if total else {}
    multi_cids = [c for c, v in table.items() if len(v["roles"]) > 1]
    multi_n = sum(table[c]["count"] for c in multi_cids)
    multinomial = {
        str(k): (math.comb(multi_n, k) * math.comb(total_cards - multi_n,
                                                     h - k) / total)
        for k in range(0, min(h, multi_n) + 1)} if total else {}
    return {
        "hand_size": h, "total_cards": total_cards,
        "role_categories": list(CATS),
        "present_prob": present,
        "joint": pairs,
        "any_useful_prob": 1.0 - (math.comb(total_cards - useful_count, h) /
                                  total if total else 0.0),
        "primary_role_card_distribution": primary_dist,
        "multi_role_card_distribution": multinomial,
        "useful_cards": useful_count, "primary_role_cards": primary_n,
        "multi_role_cards": multi_n,
        "same_card_groups": {str(c): v["count"] for c, v in table.items()
                             if v["count"] > 1},
    }


def _ratio(a, b):
    return a / b if b else 0.0


def sample_opening(deck, roles_map, hand_size=5, samples=2000, seed=23):
    rng = random.Random(int(seed))
    main = [int(c) for c in (deck.get("main") or [])]
    table = card_role_table(deck, roles_map)
    hits = {cat: 0 for cat in CATS}
    joint = 0
    for _ in range(samples):
        hand = rng.sample(main, min(hand_size, len(main)))
        cats = set()
        for c in hand:
            cats.update(table.get(c, {}).get("roles") or ())
        for cat in CATS:
            if cat in cats:
                hits[cat] += 1
        if "starter_any" in cats and "extender_any" in cats:
            joint += 1
    return {"samples": samples, "seed": seed,
            "present_prob": {cat: hits[cat] / samples for cat in CATS},
            "starter_and_extender": joint / samples}


def compare_exact_sample(exact, sample):
    diffs = {}
    for k, p in exact["present_prob"].items():
        q = sample["present_prob"].get(k, 0)
        diffs[k] = {"exact": p, "sample": q, "abs_diff": abs(p - q)}
    return {"max_abs_diff": max(v["abs_diff"] for v in diffs.values()),
            "diffs": diffs}
