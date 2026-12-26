"""Hypergeometric opening coverage math for build plans."""
import math

from . import semantics as SM


def hypergeom_at_least(n_t, n_c, need_c=1, hand=5, deck=40, need_t=1):
    total = math.comb(deck, hand)
    if n_t <= 0:
        return 0.0
    if n_c <= 0:
        if need_c > 0:
            return 0.0
        return sum(math.comb(n_t, k) * math.comb(deck - n_t, hand - k)
                   for k in range(need_t, min(n_t, hand) + 1)) / total
    other = deck - n_t - n_c
    fav = 0
    for k in range(need_t, min(n_t, hand) + 1):
        for j in range(need_c, min(n_c, hand - k) + 1):
            o = hand - k - j
            if 0 <= o <= other:
                fav += math.comb(n_t, k) * math.comb(n_c, j) * \
                    math.comb(other, o)
    return fav / total


def route_opening_need(route):
    slots = route.get("opening_requirements") or []
    target_slots = [s for s in slots if s.get("card") == route["target"]]
    cats = [s for s in slots if s.get("card") is None]
    filt_slots = [s for s in cats if s.get("filter")]
    any_slots = [s for s in cats if not s.get("filter")]
    return {"target_slots": len(target_slots), "filter_slots": filt_slots,
            "any_slots": len(any_slots)}


def _matching_plan_cards(plan_main, flt):
    return sum(int(v) for k, v in plan_main.items()
               if not str(k).startswith("__") and SM.filter_match(int(k), flt))


def plan_coverage(plan_main, route, deck=40, hand=5):
    need = route_opening_need(route)
    n_t = plan_main.get(int(route["target"]), 0)
    if not need["filter_slots"]:
        if need["any_slots"] > 0:
            n_any = int(plan_main.get("__cat__", 0)) + _matching_plan_cards(
                plan_main, {}) - n_t
            return hypergeom_at_least(n_t, n_any, need_c=need["any_slots"],
                                      hand=hand, deck=deck)
        return hypergeom_at_least(n_t, 0, need_c=0, hand=hand, deck=deck)
    if len(need["filter_slots"]) == 1:
        r = need["filter_slots"][0]
        f = r.get("filter") or {}
        n_c = plan_main.get("__cat__" + str(f), 0) + _matching_plan_cards(
            plan_main, f)
        return hypergeom_at_least(n_t, n_c, need_c=1 + need["any_slots"],
                                  hand=hand, deck=deck)
    probs = []
    for r in need["filter_slots"]:
        f = r.get("filter") or {}
        n_c = plan_main.get("__cat__" + str(f), 0) + _matching_plan_cards(
            plan_main, f)
        probs.append(hypergeom_at_least(n_t, n_c, need_c=1, hand=hand,
                                        deck=deck))
    return max(probs) if probs else 0.0


def hypergeom_three(n_t, n_c, n_b, hand=5, deck=40):
    total = math.comb(deck, hand)
    fav = 0
    rest = deck - n_t - n_c - n_b
    for k in range(1, min(n_t, hand) + 1):
        for j in range(1, min(n_c, hand - k) + 1):
            for m in range(1, min(n_b, hand - k - j) + 1):
                o = hand - k - j - m
                if 0 <= o <= rest:
                    fav += math.comb(n_t, k) * math.comb(n_c, j) * \
                        math.comb(n_b, m) * math.comb(rest, o)
    return fav / total if total else 0.0
