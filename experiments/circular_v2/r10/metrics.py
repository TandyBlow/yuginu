"""Independent per-deck metrics V (no artificial combined weights)."""
import math
from collections import Counter

from ..r9 import probability
from . import discard
from . import routes as routes_lib


def _counts(deck_counts):
    return Counter({int(k): int(v) for k, v in dict(deck_counts).items()
                    if int(v) > 0})


def _route_total(r):
    return sum(int(v) for v in (r.get("hand_min") or {}).values())


def _no_generic(r):
    return not (r.get("generic") or ())


def direct_starter_codes(routes):
    codes = set()
    for r in routes:
        codes |= set(int(k) for k, v in (r.get("hand_min") or {}).items()
                     if int(v) > 0)
    return sorted(codes)


def subset_routes(routes):
    single = [r for r in routes if _route_total(r) == 1 and _no_generic(r)]
    two = [r for r in routes if _route_total(r) == 2 and _no_generic(r)]
    return {"single": single, "two": two}


def duplicate_draw_probability(deck_counts):
    d = _counts(deck_counts)
    total = math.comb(sum(d.values()), 5)
    dp = [0] * 6
    dp[0] = 1
    for c in sorted(d):
        n = d[c]
        for k in range(5, 0, -1):
            dp[k] += dp[k - 1] * n
    distinct = dp[5]
    dup = total - distinct
    return {"numerator": dup, "denominator": total,
            "probability": dup / total if total else 0.0,
            "percent": round(100.0 * dup / total, 6) if total else 0.0}


def direct_starter_probability(deck_counts, starter_codes):
    d = _counts(deck_counts)
    total = math.comb(sum(d.values()), 5)
    non = sum(v for c, v in d.items() if c not in set(starter_codes))
    miss = math.comb(non, 5) if non >= 5 else 0
    hit = total - miss
    return {"numerator": hit, "denominator": total,
            "probability": hit / total if total else 0.0,
            "percent": round(100.0 * hit / total, 6) if total else 0.0}


def _cov(routes, deck, cache_key, caches):
    deck = _counts(deck)
    key = tuple(sorted(deck.items()))
    caches.setdefault(cache_key, {})
    if key in caches[cache_key]:
        return caches[cache_key][key]
    val = probability.coverage(routes, deck)
    caches[cache_key][key] = val
    return val


class MetricEvaluator:
    """Compute the independent metric set for decks under one extra-deck."""

    def __init__(self, world, extra_codes=None):
        self.world = world
        self.extra_codes = list(extra_codes if extra_codes is not None
                                else world["extra"])
        self.goals = world["goals"]
        self.routes_all = routes_lib.filter_routes_for_extra(
            world["routes"], self.extra_codes)
        self.by_goal = {
            "full": routes_lib.routes_for_goal(
                world["routes"], self.goals["full"],
                extra_codes=self.extra_codes),
            "pair": routes_lib.routes_for_goal(
                world["routes"], self.goals["pair"],
                extra_codes=self.extra_codes),
            "full_normal": routes_lib.routes_for_goal(
                world["routes"], self.goals["full_normal"],
                extra_codes=self.extra_codes),
        }
        self.sub = subset_routes(self.routes_all)
        self.starter_codes = direct_starter_codes(self.routes_all)
        self.full_starter_codes = direct_starter_codes(self.by_goal["full"])
        self._caches = {}

    def compute(self, deck_counts, include_hand_loss=True, ks=(1,)):
        deck = _counts(deck_counts)
        out = {}
        for name, rs in self.by_goal.items():
            out[f"{name}_cov"] = _cov(rs, deck, name, self._caches)
        out["tactic_union_cov"] = _cov(
            self.routes_all, deck, "union", self._caches)
        out["strict_single_starter_prob"] = _cov(
            self.sub["single"], deck, "single", self._caches)
        out["two_card_synergy_prob"] = _cov(
            self.sub["two"], deck, "two", self._caches)
        out["direct_starter_prob"] = direct_starter_probability(
            deck, self.starter_codes)
        out["duplicate_draw_prob"] = duplicate_draw_probability(deck)
        union_p = out["tactic_union_cov"]["probability"]
        out["uncovered_opening_ratio"] = {
            "probability": round(1.0 - union_p, 8),
            "percent": round(100.0 * (1.0 - union_p), 6),
            "note": "not covered by current verified tactic DB; not proven unreachable"}
        if include_hand_loss:
            starters = [c for c in self.full_starter_codes
                        if deck.get(c, 0) > 0]
            hl = discard.evaluate(deck, self.by_goal["full"],
                                  starters=starters, ks=ks)
            for k in ks:
                block = hl["by_k"][f"k{k}"]
                for mode in discard.MODES:
                    out[f"hand_loss_k{k}_{mode}"] = block[mode]
            by_card = hl["s3_named_starter_stripped"]["by_card"]
            conds = [v["conditional_coverage_after_strip"]
                     for v in by_card.values()]
            out["starter_strip_recovery"] = {
                "min_conditional": min(conds) if conds else None,
                "by_card": by_card,
                "note": "conditional coverage after removing one copy of "
                        "named direct starter from hand (card to grave)"}
            out["hand_loss_detail"] = hl
        return out

    def compact(self, deck_counts, include_hand_loss=False, ks=(1,)):
        m = self.compute(deck_counts, include_hand_loss=include_hand_loss,
                         ks=ks)
        out = {}
        for k, v in m.items():
            if isinstance(v, dict) and "percent" in v:
                out[k] = v["percent"]
            elif k == "starter_strip_recovery":
                out[k] = v["min_conditional"]
            elif k == "hand_loss_detail":
                continue
            else:
                out[k] = v
        out["full_cov_prob"] = m["full_cov"]["probability"]
        out["pair_cov_prob"] = m["pair_cov"]["probability"]
        out["union_cov_prob"] = m["tactic_union_cov"]["probability"]
        if include_hand_loss:
            for k in ks:
                for mode in discard.MODES:
                    out[f"hand_loss_k{k}_{mode}_prob"] = \
                        m[f"hand_loss_k{k}_{mode}"]["probability"]
        return out
