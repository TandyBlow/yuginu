"""Helper objectives and starts for R10 re-optimization."""
import hashlib
from collections import Counter

from ..r9 import deck_config
from . import discard


def deck_hash(deck):
    s = "".join(f"{int(c)}:{int(n)}\n" for c, n in sorted(deck.items()))
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def hand_loss_fn(routes, mode, k=1):
    compiled = discard.compile_routes(routes)
    codes = sorted(discard._relevant_codes(routes))
    cache = {}

    def fn(deck_counts):
        key = tuple(sorted((int(c), int(v)) for c, v in
                           dict(deck_counts).items() if int(v) > 0))
        if key in cache:
            return cache[key]
        d = Counter(dict(key))
        codes_d = [c for c in codes if d.get(c, 0) > 0]
        res = discard.evaluate_hands(d, compiled, codes_d, ks=(k,),
                                     starters=())
        val = res["by_k"][f"k{k}"][mode]
        score = {"numerator": val["numerator"],
                 "denominator": val["denominator"],
                 "percent": val["percent"]}
        cache[key] = score
        return score
    return fn, cache


def starts(part, decks):
    orig = dict(part["original_variable_counts"])
    prog = dict(decks["program_variable"])
    zero = {c: 0 for c in part["variable_codes"]}
    left = deck_config.variable_target_sum(part)
    for c in sorted(zero):
        take = min(3, left)
        zero[c] = take
        left -= take
        if left <= 0:
            break
    return [("original", orig), ("r9_program", prog), ("greedy_seed", zero)]
