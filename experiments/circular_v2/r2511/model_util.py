"""Numeric helpers for the exact count-vector model."""
from math import comb

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import handprob as HP

N_X = 4 ** K.N
POW4 = np.array([4 ** i for i in range(K.N)], dtype=np.int64)
C40_5 = HP.C40_5
C = np.zeros((41, 6), dtype=np.float64)
for _n in range(41):
    for _k in range(min(_n, 5) + 1):
        C[_n, _k] = comb(_n, _k)


def digits(code):
    return tuple((code // (4 ** i)) % 4 for i in range(K.N))


def code_of(vec):
    return int(np.array(vec, dtype=np.int64) @ POW4)


DIG = [digits(c) for c in range(N_X)]
X_MAT = np.array(DIG, dtype=np.int8)
X_SUM = X_MAT.sum(axis=1)


def _le(a, b):
    da, db = DIG[a], DIG[b]
    return all(da[i] <= db[i] for i in range(K.N))


def _add(lst, d):
    for e in lst:
        if _le(e, d):
            return lst
    return [e for e in lst if not _le(d, e)] + [d]


def _merge_pair(a, b):
    out = {}
    for g, (ar, ap) in a.items():
        out[g] = (list(ar), list(ap))
    for g, (br, bp) in b.items():
        cur = out.get(g)
        if cur is None:
            out[g] = (list(br), list(bp))
            continue
        r, p = cur
        for d in br:
            r = _add(r, d)
        for d in bp:
            p = _add(p, d)
        out[g] = (r, p)
    return out


def _bits(mask):
    g = 0
    while mask:
        if mask & 1:
            yield g, True
        mask >>= 1
        g += 1
