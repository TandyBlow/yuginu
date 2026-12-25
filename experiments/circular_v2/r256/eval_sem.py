"""Semantic flags cache and exact analytic opening-hand statistics."""
from collections import Counter
from math import comb

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import semantics as SM

from . import paths as P


def card_sem(cid):
    cid = int(cid)
    flags = PR.profile(cid).get("flags") or {}
    try:
        acts = SM.card_actions(cid)
    except Exception:
        acts = []
    ops = sorted({m.get("op") for a in acts for m in a.get("moves") or ()
                  if m.get("op")})
    prof = PR.profile(cid)
    evs = sorted({str(e) for eff in (prof.get("effects") or ())
                  for e in (eff.get("trigger_events") or ())})
    return {
        "trigger_events": evs,
        "hand_trap": bool(flags.get("hand_trap")),
        "normal_summonable": bool(flags.get("normal_summonable")),
        "is_extra": bool(flags.get("is_extra")),
        "self_special": bool(flags.get("self_special")),
        "searcher": bool(flags.get("searcher")),
        "deck_summoner": bool(flags.get("deck_summoner")),
        "negate": bool(flags.get("negate")),
        "removal": bool(flags.get("removal")),
        "hand_rip": bool(flags.get("hand_rip")),
        "has_actions": bool(ops),
        "move_ops": ops,
        "n_actions": len(acts),
        "brick": (not flags.get("hand_trap")) and (not ops) and
                 (not flags.get("normal_summonable")) and
                 (not flags.get("self_special")),
        "unidentified": (not flags.get("hand_trap")) and (not ops),
        "compromise": bool(flags.get("normal_summonable") or
                           flags.get("self_special") or
                           flags.get("searcher") or
                           flags.get("deck_summoner") or
                           flags.get("removal") or flags.get("negate")),
    }


def build_sem(cids, cache_name=None):
    cids = [int(c) for c in cids]
    cache = None
    if cache_name:
        cp = P.OUT / "cache" / ("sem_%s.json" % cache_name)
        if cp.exists():
            cache = P.read_json(cp)
    out = {}
    changed = False
    for c in cids:
        k = str(c)
        if cache and k in cache:
            out[c] = cache[k]
        else:
            out[c] = card_sem(c)
            changed = True
    if cache_name and changed:
        cp = P.OUT / "cache" / ("sem_%s.json" % cache_name)
        P.ensure(cp.parent)
        P.write_json(cp, {str(k): v for k, v in out.items()})
    return out


def _p(no, denom):
    return no / denom if denom else 0.0


def _at_least_one(n, total, k, denom):
    if total - n < k:
        return 1.0, denom - (comb(total - n, k) if total - n >= 0 else 0)
    return 1.0 - comb(total - n, k) / denom, denom - comb(total - n, k)


def analytic(main_c, extra_c, sem, tactics, hand_size=5):
    total = sum(main_c.values())
    denom = comb(total, hand_size)
    def has(cid, flag):
        return bool((sem.get(int(cid)) or {}).get(flag))
    ht_names = {c: n for c, n in main_c.items() if has(c, "hand_trap") and n}
    Htot = sum(ht_names.values())
    ht0 = comb(total - Htot, hand_size) if total - Htot >= hand_size else 0
    ht1 = Htot * comb(total - Htot, hand_size - 1) if \
        total - Htot >= hand_size - 1 else 0
    p_ht1 = 1.0 - ht0 / denom
    p_ht2 = 1.0 - (ht0 + ht1) / denom
    one_name = 0
    for c, n in ht_names.items():
        for j in range(1, min(n, hand_size) + 1):
            rest = hand_size - j
            if total - Htot >= rest:
                one_name += comb(n, j) * comb(total - Htot, rest)
    p_ht2_names = 1.0 - (ht0 + one_name) / denom
    base = Counter()
    for c, n in main_c.items():
        base[P.base_cid(int(c))] += int(n)
    dp = [1] + [0] * hand_size
    for n in base.values():
        for x in range(hand_size, 0, -1):
            dp[x] += dp[x - 1] * n
    p_dup = 1.0 - dp[hand_size] / denom
    exp_pairs = 0.0
    for c, n in base.items():
        if n >= 2 and total >= 2:
            exp_pairs += comb(n, 2) * comb(total - 2, hand_size - 2) / denom
    def p_set(flag):
        n = sum(v for c, v in main_c.items() if has(c, flag))
        no = comb(total - n, hand_size) if total - n >= hand_size else 0
        return 1.0 - no / denom
    ns_cids = set()
    named_d = set()
    for t in tactics:
        for c in t.get("normal_summon_cids") or ():
            if int(c) in main_c:
                ns_cids.add(int(c))
        for s in t.get("D") or ():
            if s.get("k") == "named" and s.get("cid") is not None:
                named_d.add(int(s["cid"]))
    N_ns = sum(main_c.get(c, 0) for c in ns_cids)
    ns0 = comb(total - N_ns, hand_size) if total - N_ns >= hand_size else 0
    ns_exact1 = 0
    for c in ns_cids:
        n = main_c.get(c, 0)
        for j in range(1, min(n, hand_size) + 1):
            rest = hand_size - j
            if total - N_ns >= rest:
                ns_exact1 += comb(n, j) * comb(total - N_ns, rest)
    p_ns_multi = 1.0 - (ns0 + ns_exact1) / denom
    N_dt = sum(main_c.get(c, 0) for c in named_d)
    p_dt = 1.0 - (comb(total - N_dt, hand_size) /
                  denom if total - N_dt >= hand_size else 0)
    bricks = sum(v for c, v in main_c.items() if has(c, "brick"))
    unid = sum(v for c, v in main_c.items() if has(c, "unidentified"))
    p_brick = 1.0 - (comb(total - bricks, hand_size) / denom
                     if total - bricks >= hand_size else 0)
    p_unid = 1.0 - (comb(total - unid, hand_size) / denom
                    if total - unid >= hand_size else 0)
    used_in_tactic = set()
    for t in tactics:
        for z in ("H", "D", "E"):
            for s in t.get(z) or ():
                if s.get("source_cid") is not None:
                    used_in_tactic.add(int(s["source_cid"]))
                if s.get("cid") is not None:
                    used_in_tactic.add(int(s["cid"]))
    unexplained = []
    for c, n in sorted(main_c.items()):
        if c in used_in_tactic or has(c, "hand_trap"):
            continue
        unexplained.append({"cid": c, "count": n, "name": C.name(c),
                            "move_ops": sem.get(c, {}).get("move_ops") or [],
                            "brick": has(c, "brick")})
    return {
        "total_main": total, "hand_size": hand_size,
        "denominator": denom,
        "handtraps": {
            "total_copies": Htot, "distinct_names": len(ht_names),
            "cards": [{"cid": c, "name": C.name(c), "count": n}
                      for c, n in sorted(ht_names.items())],
            "prob_at_least_one": p_ht1, "prob_at_least_two": p_ht2,
            "prob_two_distinct_names": p_ht2_names,
            "expected_copies": hand_size * Htot / total if total else 0.0,
            "at_least_one_num": denom - ht0,
            "two_distinct_num": denom - ht0 - one_name,
        },
        "duplicates": {
            "prob_any_duplicate_name": p_dup,
            "distinct_name_hands": dp[hand_size],
            "expected_duplicate_pairs": exp_pairs,
        },
        "bricks": {
            "brick_copies": bricks, "prob_any_brick": p_brick,
            "expected_bricks": hand_size * bricks / total if total else 0.0,
            "unidentified_copies": unid,
            "prob_any_unidentified": p_unid,
        },
        "normal_summon": {
            "ns_starter_cids": sorted(ns_cids),
            "ns_starter_copies": N_ns,
            "prob_multiple_distinct_ns_starters": p_ns_multi,
            "ns_multi_num": denom - ns0 - ns_exact1,
        },
        "deck_target_in_hand": {
            "named_deck_cids": sorted(named_d), "copies": N_dt,
            "prob": p_dt,
        },
        "compromise": {
            "prob_has_usable_card": p_set("compromise"),
            "prob_has_any_action": p_set("has_actions"),
        },
        "unexplained_cards": unexplained,
    }
