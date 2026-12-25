"""Compressed-class evaluator and hill-climb optimizer for pools."""
from . import deck as D
from . import expand_index as EI
from . import sweep as SW


class Ev:
    def __init__(self, db, pool):
        self.db = db
        self.pool = [int(c) for c in pool]
        self.vars = self.pool + [D.EQUATION, D.MAGE]
        cids = sorted(set(self.vars) | {D.FILLER_PROXY})
        self.classes, self.cid_cls = EI.compress_classes(db, cids)
        self.reps = [cs[0] for cs in self.classes]
        self.sw = SW.Sweep(db["tactics"], self.reps,
                           extra_c={D.TARGET: 1})
        self.cache = {}

    def eval(self, cfg, B):
        used = sum(cfg)
        if used > B or used > 40:
            return None
        if any(v < 0 or v > 3 for v in cfg):
            return None
        if cfg in self.cache:
            return self.cache[cfg]
        counts = [0] * len(self.classes)
        for i, c in enumerate(self.vars):
            counts[self.cid_cls[c]] += cfg[i]
        counts[self.cid_cls[D.FILLER_PROXY]] += 40 - used
        r = self.sw.evaluate(counts)
        dm = r["failure_breakdown"].get("hand_satisfied_deck_missing", 0)
        out = {"num": r["numerator"], "p": r["probability"],
               "slots": used, "deck_missing": dm,
               "pattern_num": r["numerator"] + dm,
               "pattern_p": (r["numerator"] + dm) / r["denominator"],
               "n_active": r["n_active_tactics"],
               "overlap": r["overlap_weight"],
               "denominator": r["denominator"]}
        self.cache[cfg] = out
        return out


def _neighbors(cfg, B):
    L = len(cfg)
    used = sum(cfg)
    out = []
    cap = min(B, 40)
    for i in range(L):
        if cfg[i] < 3 and used + 1 <= cap:
            c = list(cfg)
            c[i] += 1
            out.append(tuple(c))
        if cfg[i] > 0:
            c = list(cfg)
            c[i] -= 1
            out.append(tuple(c))
    for i in range(L):
        if cfg[i] >= 3:
            continue
        for j in range(L):
            if i == j or cfg[j] <= 0:
                continue
            c = list(cfg)
            c[i] += 1
            c[j] -= 1
            out.append(tuple(c))
    return out


def climb(ev, B, starts, max_steps=30):
    seen = {}

    def get(c):
        if c not in seen:
            seen[c] = ev.eval(c, B)
        return seen[c]
    best_key, best_cfg, best_r = None, None, None
    for st in starts:
        cur = tuple(st)
        r = get(cur)
        if r is None:
            continue
        key = (r["num"], -r["slots"])
        for _ in range(max_steps):
            nb_best, nb_cfg, nb_r = None, None, None
            for nb in _neighbors(cur, B):
                rn = get(nb)
                if rn is None:
                    continue
                k = (rn["num"], -rn["slots"])
                if nb_best is None or k > nb_best:
                    nb_best, nb_cfg, nb_r = k, nb, rn
            if nb_best is not None and nb_best > key:
                cur, key, r = nb_cfg, nb_best, nb_r
            else:
                break
        if best_key is None or key > best_key:
            best_key, best_cfg, best_r = key, cur, r
    return best_cfg, best_r


def starts(ev, B, warm_cfgs=()):
    n = len(ev.vars)
    cap = min(B, 40)
    out = [tuple(0 for _ in range(n))]
    out.append(tuple(1 if cap >= n else 0 for _ in range(n)))
    greedy = [0] * n
    left = cap
    for i in range(n):
        take = min(3, left)
        greedy[i] = take
        left -= take
    out.append(tuple(greedy))
    for d in warm_cfgs:
        out.append(tuple(int(d.get(c, 0)) for c in ev.vars))
    return out
