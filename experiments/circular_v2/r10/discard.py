"""Fast exact hand-loss evaluation over compiled routes."""
import math
from collections import Counter

from ..r9 import probability
from .discard_core import (MODES, any_ok, compile_routes, discard_outcomes,
                           hand_loss, _relevant_codes, route_feasible_state)

__all__ = ["MODES", "evaluate", "hand_loss", "route_feasible_state",
           "discard_outcomes", "evaluate_hands"]


def evaluate_hands(deck, compiled, codes, ks=(1,), starters=(),
                   collect_rows=False):
    denom = math.comb(sum(deck.values()), 5)
    deck_rel = {c: deck[c] for c in codes}
    states = list(probability.enumerate_hand_states(deck, codes))
    acc = {f"k{k}_{m}": 0 for k in ks for m in MODES}
    acc_d = {}
    for k in ks:
        for mode in MODES:
            acc_d[f"k{k}_{mode}"] = denom * (
                math.comb(5, k) if mode == "random" else 1)
    base = 0
    strip = {int(c): 0 for c in starters}
    strip_cov = {int(c): 0 for c in starters}
    rows = []
    for hand, weight in states:
        remaining = {c: deck_rel[c] - hand.get(c, 0)
                     for c in deck_rel if deck_rel[c] - hand.get(c, 0) > 0}
        base_ok = any_ok(compiled, hand, remaining)
        if base_ok:
            base += weight
        anon = 5 - sum(hand.values())
        for k in ks:
            if k == 0:
                flags = [(base_ok, 1)]
            elif k == 1:
                flags = []
                if anon > 0:
                    flags.append((base_ok, anon))
                for c, n in hand.items():
                    sub = dict(hand)
                    if n == 1:
                        del sub[c]
                    else:
                        sub[c] = n - 1
                    flags.append((any_ok(compiled, sub, remaining, {c: 1}),
                                  n))
            else:
                full = dict(hand)
                if anon > 0:
                    full[-1] = anon
                outcomes, _tw = discard_outcomes(full, k)
                flags = []
                for discarded, ways in outcomes:
                    sub = dict(full)
                    for c, n in discarded:
                        sub[c] -= n
                        if sub[c] == 0:
                            del sub[c]
                    flags.append((any_ok(compiled, sub, remaining,
                                         dict(discarded)), ways))
            for mode in MODES:
                if mode == "active":
                    num = 1 if any(ok for ok, _w in flags) else 0
                elif mode == "adversarial":
                    num = 1 if all(ok for ok, _w in flags) else 0
                else:
                    num = sum(w for ok, w in flags if ok)
                acc[f"k{k}_{mode}"] += weight * num
        for c in strip:
            if hand.get(c, 0) <= 0:
                continue
            sub = dict(hand)
            n = sub[c]
            if n == 1:
                del sub[c]
            else:
                sub[c] = n - 1
            strip[c] += weight
            if any_ok(compiled, sub, remaining, {c: 1}):
                strip_cov[c] += weight
        if collect_rows:
            rows.append({"hand": hand, "weight": int(weight)})
    out = {"denominator": denom, "hand_states": len(states),
           "s0_normal_opening": {
               "description": "5-card opening, no interruption",
               "numerator": int(base), "denominator": int(denom),
               "percent": round(100.0 * base / denom, 6)},
           "by_k": {},
           "s3_named_starter_stripped": {
               "description": "remove one copy of named card from hand; "
                              "card goes to grave",
               "by_card": {
                   str(c): {
                       "hands_containing_card_prob": round(strip[c] / denom, 8),
                       "covered_after_strip_prob":
                           round(strip_cov[c] / denom, 8),
                       "conditional_coverage_after_strip":
                           round(strip_cov[c] / max(1, strip[c]), 8),
                   } for c in sorted(strip)}}}
    for k in ks:
        block = {}
        for mode in MODES:
            num = acc[f"k{k}_{mode}"]
            den = acc_d[f"k{k}_{mode}"]
            block[mode] = {
                "numerator": int(num), "denominator": int(den),
                "probability": round(num / den, 8) if den else 0.0,
                "percent": round(100.0 * num / den, 6) if den else 0.0}
        out["by_k"][f"k{k}"] = block
    if collect_rows:
        out["hands"] = rows
    return out


def evaluate(deck_counts, routes, starters=(), ks=(1, 2),
             include_hand_states=False):
    deck = Counter({int(k): int(v) for k, v in dict(deck_counts).items()
                    if int(v) > 0})
    codes = sorted(_relevant_codes(routes, starters) & set(deck))
    compiled = compile_routes(routes)
    out = evaluate_hands(deck, compiled, codes, ks=ks, starters=starters,
                         collect_rows=include_hand_states)
    if include_hand_states:
        out["hand_state_rows"] = [
            {"hand": {str(k): int(v) for k, v in sorted(h.items())},
             "weight": w} for h, w in out.pop("hands")]
    return out
