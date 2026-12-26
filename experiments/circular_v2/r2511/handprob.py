"""Exact multivariate hypergeometric probabilities over component hands.

A deck is x = (x_0..x_6) component copies plus 40-sum(x) inert filler cards.
A hand is h = (h_0..h_6) component copies plus 5-sum(h) filler cards.
"""
import math
from functools import lru_cache

from experiments.circular_v2.r2511 import constants as K

C40_5 = math.comb(K.DECK_SIZE, K.HAND_SIZE)
HANDS = K.all_hand_multisets()
HAND_FILL = [K.HAND_SIZE - sum(h) for h in HANDS]
N_HANDS = len(HANDS)


def weight(x, h):
    """Number of 5-card deals with component multiset h from deck x."""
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


def hand_distribution(x):
    return {h: weight(x, h) for h in HANDS if weight(x, h) > 0}


def check_norm(x):
    return sum(weight(x, h) for h in HANDS) == C40_5


def marginal_two_copies(x, i):
    """P(hand has >= k copies of component i) for k=1..3 (exact)."""
    out = {}
    for k in range(1, 4):
        s = 0
        for h in HANDS:
            if h[i] >= k:
                s += weight(x, h)
        out[k] = s / C40_5
    return out


def prob_event(x, pred):
    """Exact probability of a hand-level event pred(h) -> bool."""
    return sum(weight(x, h) for h in HANDS if pred(h)) / C40_5


@lru_cache(maxsize=None)
def all_weights_flat(x):
    return tuple(weight(x, h) for h in HANDS)
