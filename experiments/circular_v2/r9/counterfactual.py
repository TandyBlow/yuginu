"""Counterfactual component study over exact opening-hand states."""
import copy
import math
from collections import Counter

from . import probability

INERT = 999999999
DENOM = math.comb(40, 5)


def _counts(deck_counts):
    return Counter({int(k): int(v) for k, v in dict(deck_counts).items()
                    if int(v) > 0})


def _shift(deck, code, new_count):
    d = Counter(deck)
    old = int(d.get(code, 0))
    d[code] = int(new_count)
    if new_count == 0:
        d.pop(code, None)
    d[INERT] += old - int(new_count)
    if d[INERT] <= 0:
        d.pop(INERT, None)
    return d


def _feasible_masks(deck, routes, codes):
    states = list(probability.enumerate_hand_states(deck, codes))
    masks = []
    total = 0
    for hand, w in states:
        bits = 0
        for i, r in enumerate(routes):
            if probability.route_feasible(r, hand, deck):
                bits |= 1 << i
        if bits:
            total += w
        masks.append((hand, w, bits))
    return states, masks, total


def _route_meta(routes, card):
    hand_idx, deck_idx, gen_idx = [], [], []
    independent, supplement = [], []
    for i, r in enumerate(routes):
        hmin = probability.route_hand_min(r)
        dmin = probability.route_deck_min(r)
        if card in hmin:
            hand_idx.append(i)
            if set(hmin) == {card}:
                independent.append(r.get("route_id"))
            else:
                supplement.append(r.get("route_id"))
        if card in dmin:
            deck_idx.append(i)
        for g in probability.route_generic(r):
            if int(card) in set(int(x) for x in g.get("eligible", ())):
                gen_idx.append(i)
                break
    return {"hand_routes": [routes[i].get("route_id") for i in hand_idx],
            "deck_routes": [routes[i].get("route_id") for i in deck_idx],
            "generic_routes": [routes[i].get("route_id") for i in gen_idx],
            "hand_indices": hand_idx, "deck_indices": deck_idx,
            "generic_indices": gen_idx, "independent_start_routes": independent,
            "supplement_routes": supplement}


def _generic_without(routes, card):
    out = []
    for r in routes:
        nr = copy.deepcopy(r)
        for g in nr.get("generic") or ():
            g["eligible"] = [int(x) for x in g.get("eligible", ())
                             if int(x) != int(card)]
        out.append(nr)
    return out


def _card_study(deck, routes, card, base_masks, all_masks, all_total):
    meta = _route_meta(routes, card)
    dc = deck.get(card, 0)
    draw = sum(w for h, w, _ in base_masks if h.get(card, 0) >= 1)
    dup = sum(w for h, w, _ in base_masks if h.get(card, 0) >= 2)
    multi = sum(w for h, w, _ in base_masks if h.get(card, 0) >= 3)
    hand_idx = set(meta["hand_indices"])
    no_specific = 0
    alt_recovery = 0
    dead_with_card = 0
    for h, w, bits in base_masks:
        if h.get(card, 0) <= 0:
            continue
        specific = any((bits >> i) & 1 for i in hand_idx)
        others = any((bits >> i) & 1 and i not in hand_idx
                     for i in range(len(routes)))
        if not specific and others:
            alt_recovery += w
        if not bits:
            dead_with_card += w
    # Route failure due to deck copy shortage (search target exhausted in hand).
    shortage = 0
    for r in routes:
        dmin = probability.route_deck_min(r)
        need = int(dmin.get(card, 0))
        if need <= 0:
            continue
        limit = dc - need
        shortage += sum(w for h, w, bits in base_masks
                        if h.get(card, 0) > limit and
                        (bits >> routes.index(r)) & 1)
    # Cost-specific necessity: route feasible before removing card from generic.
    no_cost_routes = _generic_without(routes, card)
    cost_need = 0
    for hand, w, bits in base_masks:
        if hand.get(card, 0) <= 0:
            continue
        before = bits
        after = 0
        for i, r in enumerate(no_cost_routes):
            if (bits >> i) & 1 and probability.route_feasible(r, hand, deck):
                after |= 1 << i
        if before & ~after:
            cost_need += w
    sweep = {}
    for k in range(0, min(3, dc) + 1):
        d = _shift(deck, card, k)
        cov = probability.coverage(routes, d)
        sweep[str(k)] = {"coverage_percent": cov["percent"],
                         "numerator": cov["numerator"]}
    base_cov = round(100.0 * all_total / DENOM, 6)
    marginal = {}
    for k in range(1, min(3, dc) + 1):
        marginal[f"{k-1}->{k}"] = round(
            sweep[str(k)]["coverage_percent"] -
            sweep[str(k - 1)]["coverage_percent"], 6)
    return {
        "card": int(card), "copies": int(dc),
        "natural_draw_prob": round(draw / DENOM, 8),
        "duplicate_draw_prob": round(dup / DENOM, 8),
        "triple_draw_prob": round(multi / DENOM, 8),
        "coverage_with_card_in_hand": round(
            sum(w for h, w, b in base_masks if h.get(card, 0) > 0 and b)
            / max(1, draw), 8),
        "hand_route_count": len(meta["hand_routes"]),
        "deck_route_count": len(meta["deck_routes"]),
        "generic_route_count": len(meta["generic_routes"]),
        "independent_start": meta["independent_start_routes"],
        "supplement": meta["supplement_routes"],
        "invalidate_on_zero_routes": meta["hand_routes"] + meta["deck_routes"],
        "unlock_routes": meta["hand_routes"] + meta["deck_routes"],
        "hand_route_ids": meta["hand_routes"],
        "deck_route_ids": meta["deck_routes"],
        "generic_route_ids": meta["generic_routes"],
        "fixed_route_failure_but_alternative_prob": round(
            alt_recovery / DENOM, 8),
        "replan_recovery_prob": round(alt_recovery / DENOM, 8),
        "consumed_as_cost_prob": round(cost_need / DENOM, 8),
        "search_target_shortage_prob": round(shortage / DENOM, 8),
        "dead_with_card_prob": round(dead_with_card / DENOM, 8),
        "unreachable_interval": [round(dead_with_card / DENOM, 8),
                                 round((draw - sum(
                                     w for h, w, b in base_masks
                                     if h.get(card, 0) > 0 and b)) / DENOM,
                                     8)],
        "copy_sweep": sweep, "marginal_coverage": marginal,
        "base_coverage_percent": base_cov,
    }


def study(deck_counts, routes, cards=None):
    deck = _counts(deck_counts)
    codes = sorted(deck)
    states, masks, total = _feasible_masks(deck, routes, codes)
    cards = cards if cards is not None else sorted(int(k) for k in deck if k != INERT)
    out = {str(int(c)): _card_study(deck, routes, int(c), masks, masks, total)
           for c in cards}
    return {"goal_routes": len(routes), "base_coverage_percent":
            round(100.0 * total / DENOM, 6), "cards": out}
