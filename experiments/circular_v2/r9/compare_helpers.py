"""Comparison deck construction and engine sampling helpers."""
import math
import random
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from . import deck_config, probability, specs, validation
from .validation_run import wilson

INERT = 999999999


def _deck_cov(rb, dc):
    return {n: probability.coverage(rb[n], dc) for n in ("full", "pair")}


def _minus(dc, c):
    d = Counter(dc)
    if d.get(c, 0) <= 0:
        return None
    d[c] -= 1
    if d[c] == 0:
        del d[c]
    d[INERT] += 1
    return d


def _plus(dc, c):
    d = Counter(dc)
    d[c] += 1
    return d


def _per_card(rb, cards, original, program, cf):
    routes = rb["full"]
    out = []
    for c in sorted(set(int(x) for x in original) | set(int(x) for x in program)):
        meta = cards.get(c, {})
        prog_n = int(program.get(c, 0))
        minus = _minus(program, c)
        plus = _plus(program, c)
        cm = (probability.coverage(routes, minus)["percent"]
              if minus is not None else None)
        cp = probability.coverage(routes, plus)["percent"]
        hand_ids, deck_ids, gen_ids, subs = [], [], [], set()
        for r in routes:
            hmin = probability.route_hand_min(r)
            dmin = probability.route_deck_min(r)
            rid = r.get("route_id")
            if c in hmin:
                hand_ids.append(rid)
            if c in dmin:
                deck_ids.append(rid)
            for g in probability.route_generic(r):
                elig = set(int(x) for x in g.get("eligible", ()))
                if c in elig:
                    gen_ids.append(rid)
                    subs |= (elig - {c})
        rec = cf.get(str(c), {}) if cf else {}
        roles = []
        if hand_ids:
            roles.append("starter/supplement")
        if deck_ids:
            roles.append("search_target")
        if gen_ids:
            roles.append("generic_cost/substitute")
        if not roles:
            roles.append("no_direct_route_use")
        out.append({
            "code": c, "name": meta.get("name", str(c)),
            "original_count": int(original.get(c, 0)),
            "program_count": prog_n,
            "coverage_if_minus_1": (round(cm, 6) if cm is not None else None),
            "coverage_if_plus_1": round(cp, 6),
            "plus_1_over_max3": bool(prog_n >= 3),
            "hand_draw_prob": round(
                1 - math.comb(40 - min(prog_n, 40), 5) /
                math.comb(40, 5), 8),
            "coverage_with_card_in_hand":
                rec.get("coverage_with_card_in_hand"),
            "generic_route_count": len(gen_ids), "hand_route_count": len(hand_ids),
            "deck_route_count": len(deck_ids),
            "tactics_participated": sorted(set(hand_ids + deck_ids + gen_ids)),
            "substitute_codes": sorted(subs), "roles": roles,
            "reason": "; ".join(roles) + f"; routes hand={len(hand_ids)} "
                      f"deck={len(deck_ids)} generic={len(gen_ids)}",
        })
    return out


def _engine_sample(name, counts, extra, rb, tactics, src,
                   seeds=range(2000, 2016)):
    rows = []
    for seed in seeds:
        sp = specs.opening_from_counts(counts, extra, seed)
        facts = src.load_all(core.semantic_scope(sp))
        rec = validation.evaluate_opening(
            sp, validation.FULL_GOAL, rb, tactics, src, facts,
            max_routes=10, max_expansions=1200, time_limit=6.0)
        rec["deck"] = name
        rows.append(rec)
    s = validation.summarize(rows)
    n = len(rows)
    k = sum(1 for r in rows if r["fixed_verified"] or r["replan_verified"])
    s["engine_verified_rate"] = round(k / n, 6) if n else 0
    s["engine_verified_ci95"] = wilson(k, n)
    return s


def _random_legal(part, seed=2026):
    codes = part["variable_codes"]
    target = deck_config.variable_target_sum(part)
    rng = random.Random(seed)
    vc = {c: 0 for c in codes}
    left = target
    order = list(codes)
    rng.shuffle(order)
    for i, c in enumerate(order):
        rem = len(order) - 1 - i
        lo = max(0, left - 3 * rem)
        hi = min(3, left)
        n = rng.randint(lo, hi) if rem else left
        vc[c] = n
        left -= n
    return deck_config.deck_counts(part, vc)


