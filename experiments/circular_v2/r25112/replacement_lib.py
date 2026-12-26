"""Exact conditional-probability helpers for paired replacement analysis."""
import json
import math
from itertools import product

import numpy as np

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import library as LB
from experiments.circular_v2.r25112 import paths as P


C = math.comb
METRICS = ("effective_terminal_any", "expand", "two_terminal_types",
           "effective_terminal_normal_preserved")
DEN_IN = C(39, 4)
DEN_OUT = C(39, 5)
HAND4 = [tuple(h) for h in product(range(5), repeat=K.N) if sum(h) <= 4]
H4_INDEX = {h: i for i, h in enumerate(HS.HANDS)}


def _arr(mode, variant):
    d = json.loads((P.CACHE / ("count_arrays_%s_%s.json" %
                               (mode, variant))).read_text(encoding="utf-8"))
    return (d["caps"], {c: i for i, c in enumerate(d["caps"])},
            np.array(d["P_model"]))


def _prep(mode, variant):
    hands = LB.load_hands(mode, "main", "A")
    gm = LB.global_groups(hands)
    all_caps = set(LB.DERIVED_CAPS)
    for cs in gm.values():
        all_caps.update(cs)
    names, cap_idx = LB._bit_index(all_caps)
    hidx = LB.build_hand_index(gm, variant, cap_idx)
    return names, cap_idx, hidx


def _bits(hidx, hi, x, h, cap_idx):
    rem = [x[k] - h[k] for k in range(K.N)]
    bits = 0
    for dv, b in hidx[hi]:
        if all(dv[k] <= rem[k] for k in range(K.N)):
            bits |= b
    return LB._derive(bits, cap_idx)


def _branch(O, deck, forced, hidx, cap_idx, metric_bits):
    O_fill = 40 - sum(deck)
    n = len(metric_bits)
    out = np.zeros(n, dtype=np.float64)
    if forced is None:
        den = DEN_OUT
        for hi, h in enumerate(HS.HANDS):
            if any(h[k] > O[k] for k in range(K.N)):
                continue
            f = 5 - sum(h)
            if f < 0 or f > O_fill:
                continue
            w = 1
            for k in range(K.N):
                w *= C(O[k], h[k])
            w *= C(O_fill, f)
            if w == 0:
                continue
            bits = _bits(hidx, hi, deck, h, cap_idx)
            for j, bit in enumerate(metric_bits):
                if (bits >> bit) & 1:
                    out[j] += w
        return out / den
    den = DEN_IN
    for h4 in HAND4:
        if any(h4[k] > O[k] for k in range(K.N)):
            continue
        f4 = 4 - sum(h4)
        if f4 < 0 or f4 > O_fill:
            continue
        w = 1
        for k in range(K.N):
            w *= C(O[k], h4[k])
        w *= C(O_fill, f4)
        if w == 0:
            continue
        h = list(h4)
        h[forced] += 1
        h = tuple(h)
        hi = H4_INDEX[h]
        bits = _bits(hidx, hi, deck, h, cap_idx)
        for j, bit in enumerate(metric_bits):
            if (bits >> bit) & 1:
                out[j] += w
    return out / den


