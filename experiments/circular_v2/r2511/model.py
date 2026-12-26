"""Exact hand-multiset probability evaluator over compiled route templates."""
import itertools
from collections import defaultdict

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import handprob as HP
from experiments.circular_v2.r2511.model_util import (C, C40_5, DIG, N_X,
                                                      POW4, X_MAT, X_SUM,
                                                      _add, _bits, _le,
                                                      _merge_pair, code_of,
                                                      digits)

class CountModel:
    def __init__(self, pruned_doc, extra_cap=(1, 1, 1, 2),
                 extra_unique=(2463794, 49867899, 28143384, 46640168)):
        self.cond_keys = list(pruned_doc["meta"]["conditions"])
        self.G = len(self.cond_keys)
        self.extra_cap = tuple(extra_cap)
        self.extra_unique = tuple(extra_unique)
        self.hands = list(HP.HANDS)
        self.hand_index = {h: i for i, h in enumerate(self.hands)}
        self.groups = defaultdict(dict)
        used = 0
        for t in pruned_doc["templates"]:
            r = tuple(int(x) for x in t["r"])
            f = int(t["f"])
            d = tuple(int(x) for x in t["d"])
            e = tuple(int(x) for x in t["e"])
            if any(a > b for a, b in zip(e, self.extra_cap)):
                continue
            if any(a > 3 for a in d):
                continue
            if any(a + b > 3 for a, b in zip(r, d)):
                continue
            if sum(r) > 5 or f > 5 - sum(r):
                continue
            dc = code_of(d)
            grp = self.groups[(r, f)].get(dc)
            mr, mp = int(t["mr"]), int(t["mp"])
            if grp is None:
                self.groups[(r, f)][dc] = [mr, mp]
            else:
                grp[0] |= mr
                grp[1] |= mp
            used += 1
        self.n_templates_used = used
        self.by_r = defaultdict(list)
        for (r, f), dm in self.groups.items():
            self.by_r[r].append((f, dm))
        self.ge_cache = {}
        # numpy helpers
        self.weights = {}
        self.codes = {}
        self._prepare_weights()

    def ge_bits(self, dc):
        if dc not in self.ge_cache:
            dv = np.array(DIG[dc], dtype=np.int8)
            mask = np.all(X_MAT >= dv, axis=1)
            self.ge_cache[dc] = int.from_bytes(
                np.packbits(mask.astype(np.uint8),
                            bitorder="little").tobytes(), "little")
        return self.ge_cache[dc]

    def _prepare_weights(self):
        for h in self.hands:
            hf = 5 - sum(h)
            w = C[40 - X_SUM, hf].copy()
            for i in range(K.N):
                hi = int(h[i])
                if hi > 0:
                    w *= C[X_MAT[:, i], hi]
            valid = np.all(X_MAT >= np.array(h, dtype=np.int8), axis=1)
            codes = (X_MAT - np.array(h, dtype=np.int8)) @ POW4
            codes = np.where(valid, codes, 0)
            self.weights[h] = w / C40_5
            self.codes[h] = (codes, valid)

    def _layer(self, s, prev_layer):
        """Build states (h, f) for all hands h of sum s and f<=5-s."""
        layer = {}
        for h in self.hands:
            if sum(h) != s:
                continue
            for f in range(0, 6 - s):
                cur = {}
                if s > 0:
                    for i in range(K.N):
                        if h[i] == 0:
                            continue
                        p = list(h)
                        p[i] -= 1
                        p = tuple(p)
                        st = prev_layer.get((p, f))
                        if st:
                            cur = _merge_pair(cur, st)
                for (rf, dm) in self.by_r.get(h, ()):
                    if rf > f:
                        continue
                    for dc, masks in dm.items():
                        for g, bit in _bits(masks[0]):
                            gg = g
                            prev = cur.get(gg)
                            r_l = prev[0] if prev else []
                            p_l = prev[1] if prev else []
                            cur[gg] = (_add(r_l, dc), list(p_l))
                        for g, bit in _bits(masks[1]):
                            prev = cur.get(g)
                            r_l = prev[0] if prev else []
                            p_l = prev[1] if prev else []
                            cur[g] = (list(r_l), _add(p_l, dc))
                layer[(h, f)] = cur
        return layer

    def evaluate(self):
        P_U = np.zeros((N_X, self.G), dtype=np.float64)
        P_L = np.zeros((N_X, self.G), dtype=np.float64)
        prev_layer = {}
        for s in range(0, 6):
            layer = self._layer(s, prev_layer)
            for h in self.hands:
                if sum(h) != s:
                    continue
                f = 5 - s
                st = layer[(h, f)]
                if not st:
                    continue
                w = self.weights[h]
                codes, valid = self.codes[h]
                for g, (rl, pl) in st.items():
                    for lst, P in ((rl, P_U), (pl, P_L)):
                        R = 0
                        for dc in lst:
                            R |= self.ge_bits(dc)
                        if not R:
                            continue
                        arr = np.unpackbits(
                            np.frombuffer(R.to_bytes(N_X // 8, "little"),
                                          dtype=np.uint8),
                            bitorder="little").astype(bool)
                        vals = arr[codes] & valid
                        P[:, g] += w * vals
            prev_layer = layer
        return P_U, P_L

