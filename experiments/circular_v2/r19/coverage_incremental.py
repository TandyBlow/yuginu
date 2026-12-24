"""Exact incremental single-card replacement for opening-hand coverage."""
import math
import time
from collections import Counter

from .coverage import COMB, CoverageEngine
from .coverage_match import _match_items


class StaleCacheError(RuntimeError):
    pass


def _deck_key(deck):
    return tuple(sorted((int(k), int(v)) for k, v in deck.items() if v > 0))


def _prep_key(tactics):
    return tuple(t.get("tactic_id") for t in tactics)


def profile_ok(prep, alloc):
    """Evaluate compiled DNF clauses for one hand allocation."""
    items = prep["items"]
    hcounts = [0] * len(items)
    hbycode = {}
    for i, h in alloc.items():
        if h:
            hcounts[i] = h
            if items[i][0] == "i":
                hbycode[items[i][1]] = h
    deck = prep["deck"]
    for comps in prep["comp"]:
        for cl in comps:
            if cl["static_false"]:
                continue
            ok = True
            for idx, n in cl["hmin_idx"].items():
                if hcounts[idx] < n:
                    ok = False
                    break
            if not ok:
                continue
            for c, n in cl["dmin"]:
                if deck.get(c, 0) - hbycode.get(c, 0) < n:
                    ok = False
                    break
            if not ok:
                continue
            needs = cl["needs"]
            if needs:
                avail = {}
                for i, cnt in enumerate(hcounts):
                    if cnt > 0:
                        left = cnt - cl["hmin_idx"].get(i, 0)
                        if left > 0:
                            avail[i] = left
                if not _match_items(needs, avail):
                    continue
            return True
    return False


def _affected_numerator(prep, hand_size, a, b):
    """Numerator contribution of hands containing a or b under prep."""
    items = prep["items"]
    idx_a = next((i for i, it in enumerate(items)
                  if it[0] == "i" and it[1] == a), None)
    idx_b = next((i for i, it in enumerate(items)
                  if it[0] == "i" and it[1] == b), None)
    focus = [i for i in (idx_a, idx_b) if i is not None]
    if not focus:
        return 0
    focus_set = set(focus)
    last_focus = max(focus)
    alloc = {}
    total = 0

    def rec(i, left, weight, hit):
        nonlocal total
        if not hit and i > last_focus:
            return
        if i == len(items):
            if left == 0 and hit and profile_ok(prep, alloc):
                total += weight
            return
        kind, key, x = items[i]
        maxh = min(x, left)
        for h in range(maxh + 1):
            if h:
                alloc[i] = h
            rec(i + 1, left - h, weight * COMB[x][h],
                hit or (i in focus_set and h > 0))
            if h:
                del alloc[i]

    rec(0, hand_size, 1, False)
    return int(total)


class IncrementalCoverage:
    """Caches exact coverage and updates it for D -> D - {a} + {b}."""

    def __init__(self, tactics, deck_counts, extra_counts=None, hand_size=6,
                 include_random=False):
        self.tactics = list(tactics)
        self.include_random = bool(include_random)
        self.hand_size = int(hand_size)
        self.extra_counts = {int(k): int(v)
                             for k, v in (extra_counts or {}).items()}
        self.deck = {int(k): int(v) for k, v in dict(deck_counts).items()
                     if int(v) > 0}
        self.tactics_sig = _prep_key(self.tactics)
        self.result = None
        self.full_updates = 0
        self.inc_updates = 0
        self.cache_hits = 0
        self._compute_full()

    @property
    def key(self):
        return (_deck_key(self.deck),
                tuple(sorted(self.extra_counts.items())),
                self.hand_size, self.include_random, self.tactics_sig)

    def _compute_full(self):
        t0 = time.perf_counter()
        eng = CoverageEngine(self.tactics, hand_size=self.hand_size,
                             include_random=self.include_random)
        out = eng.evaluate(self.deck, extra_counts=self.extra_counts)
        out["fallback"] = "full"
        out["elapsed_sec"] = round(time.perf_counter() - t0, 5)
        self.result = out
        self.full_updates += 1
        self._cached_key = self.key
        return out

    def _active_deck_min_codes(self):
        codes = set()
        eng = CoverageEngine(self.tactics, hand_size=self.hand_size,
                             include_random=self.include_random)
        for t in eng.active_tactics(self.extra_counts):
            for cl in (t.get("clauses") or [t]):
                codes |= {int(c) for c in (cl.get("deck_min") or {})}
        return codes

    def replace(self, remove_code, add_code=None, check_key=True):
        """Return new result for D - {remove_code} + {add_code}."""
        a, b = int(remove_code), int(add_code)
        if check_key and self.key != self._cached_key:
            raise StaleCacheError("incremental cache belongs to another deck")
        new_deck = dict(self.deck)
        if new_deck.get(a, 0) <= 0:
            raise ValueError(f"card {a} not in deck")
        new_deck[a] -= 1
        if new_deck[a] == 0:
            del new_deck[a]
        if b != a:
            new_deck[b] = new_deck.get(b, 0) + 1
        if b == a or b in self._active_deck_min_codes() or \
                a in self._active_deck_min_codes():
            old_deck, old_result = dict(self.deck), self.result
            self.deck = new_deck
            out = self._compute_full()
            out["old_deck"] = old_deck
            out["old_numerator"] = old_result["numerator"]
            return out
        t0 = time.perf_counter()
        old_prep = CoverageEngine(self.tactics, hand_size=self.hand_size,
                                  include_random=self.include_random,
                                  extra_codes=[a, b]).prepare(
            self.deck, extra_counts=self.extra_counts)
        new_prep = CoverageEngine(self.tactics, hand_size=self.hand_size,
                                  include_random=self.include_random,
                                  extra_codes=[a, b]).prepare(
            new_deck, extra_counts=self.extra_counts)
        old_aff = _affected_numerator(old_prep, self.hand_size, a, b)
        new_aff = _affected_numerator(new_prep, self.hand_size, a, b)
        new_num = self.result["numerator"] - old_aff + new_aff
        denom = self.result["denominator"]
        out = {"numerator": int(new_num), "denominator": int(denom),
               "probability": new_num / denom if denom else 0.0,
               "percent": round(100.0 * new_num / denom, 6) if denom else 0.0,
               "old_numerator": self.result["numerator"],
               "old_affected": int(old_aff),
               "new_affected": int(new_aff),
               "fallback": "incremental",
               "elapsed_sec": round(time.perf_counter() - t0, 5)}
        self.deck = new_deck
        self.result = out
        self.inc_updates += 1
        self._cached_key = self.key
        return out


def exact_recompute(tactics, deck_counts, extra_counts=None, hand_size=6,
                    include_random=False):
    return CoverageEngine(tactics, hand_size=hand_size,
                          include_random=include_random).evaluate(
        deck_counts, extra_counts=extra_counts)
