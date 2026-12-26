"""Exact hand-space and hypergeometric helpers for four components."""
import math
from functools import lru_cache

from experiments.circular_v2.r25112 import constants as K

C40_5 = math.comb(K.DECK_SIZE, K.HAND_SIZE)
HANDS = K.all_hand_multisets()
HAND_FILL = [K.HAND_SIZE - sum(h) for h in HANDS]
VECTORS = K.all_vectors()
N_HANDS = len(HANDS)
N_X = len(VECTORS)


@lru_cache(maxsize=None)
def weight(x, h):
    hf = K.HAND_SIZE - sum(h)
    avail_fill = K.DECK_SIZE - sum(x)
    if avail_fill < hf:
        return 0
    w = math.comb(avail_fill, hf)
    for xi, hi in zip(x, h):
        if hi > xi:
            return 0
        w *= math.comb(xi, hi)
    return w


def prob(x, h):
    return weight(x, h) / C40_5


def sum_weights(x):
    return sum(weight(x, h) for h in HANDS)


def hand_type_counts():
    by_s = {s: sum(1 for h in HANDS if sum(h) == s) for s in range(6)}
    return {"by_total": by_s, "total": N_HANDS}


def verify_hand_space():
    """Brute force vs generating-function coefficient check."""
    brute = sum(1 for h in __import__("itertools").product(range(4), repeat=4)
                if sum(h) <= K.HAND_SIZE)
    poly = [1]
    for _ in range(K.N):
        nxt = [0] * (len(poly) + K.MAX_COPIES)
        for i, a in enumerate(poly):
            for k in range(K.MAX_COPIES + 1):
                if i + k < len(nxt):
                    nxt[i + k] += a
        poly = nxt
    gf = sum(poly[:K.HAND_SIZE + 1])
    all_w_ok = all(sum_weights(x) == C40_5 for x in VECTORS)
    return {"brute": brute, "generating_function": gf,
            "by_total": hand_type_counts()["by_total"],
            "n_vectors": N_X, "weight_sum_ok": bool(all_w_ok),
            "c40_5": C40_5, "total_weight_min": min(sum_weights(x)
                                                     for x in VECTORS),
            "total_weight_max": max(sum_weights(x) for x in VECTORS)}
