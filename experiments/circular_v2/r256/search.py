"""Local-search / multi-objective deck construction from empty seeds."""
import random
import time
from collections import Counter

from . import constraints as K, deckspace as DS, evaluate as EV
from . import eval_slots as ES


def metric_vec(r, groups=None):
    A, B, C, D, E, F = (r["A"], r["B"], r["C"], r["D"], r["E"], r["F"])
    gp = r.get("groups") or {}
    return {
        "target": gp.get("target", 0.0),
        "theme": gp.get("theme", 0.0),
        "card": gp.get("card", 0.0),
        "startup": A["prob_any_startup"],
        "any": A["prob_any_tactic"],
        "one_card": A["prob_one_card"],
        "pseudo_one": A["prob_pseudo_one"],
        "two_card": A["prob_two_card"],
        "joint": A["prob_joint_no_single"],
        "handtrap": D["prob_at_least_one"],
        "handtrap2": D["prob_at_least_two"],
        "robust": E.get("prob_robust_single_loss") or 0.0,
        "routes": B["expected_routes"],
        "multi_route": B["prob_multi_route"],
        "caps": B["expected_distinct_capabilities"],
        "extra_used": F["expected_distinct_extra_used"],
        "dup": C["duplicates"]["prob_any_duplicate_name"],
        "no_tactic": A["prob_no_tactic"],
        "bricks": C["bricks"]["prob_any_brick"],
    }


AXES = {
    "target": ["target", "startup", "handtrap", "robust", "routes",
               "caps", "extra_used"],
    "theme": ["theme", "startup", "handtrap", "robust", "routes", "caps"],
    "card": ["card", "startup", "handtrap", "robust", "routes", "caps"],
    "startup": ["startup", "routes", "handtrap", "robust", "caps"],
    "handtrap": ["handtrap", "target", "startup", "robust", "routes",
                 "caps"],
    "robust": ["robust", "target", "startup", "handtrap", "routes",
               "caps"],
    "free": ["startup", "routes", "handtrap", "robust", "caps",
             "extra_used"],
}


class Search:
    def __init__(self, pool, tactics, sem, rules, groups=None, deep=True,
                 max_evals=60):
        self.pool, self.tactics, self.sem = pool, tactics, sem
        self.rules, self.groups, self.deep = rules, groups or {}, deep
        self.cache = {}
        self.evaluated = []
        self.max_evals = int(max_evals)
        self.n_evals = 0
        self.n_lookups = 0
        self.n_invalid = 0
        self.n_capped = 0
        self.ranking, self.part = DS.priority_pool(tactics, pool, sem)

    def evaluate(self, main_c, extra_c):
        self.n_lookups += 1
        main, extra, ok = DS.normalize(main_c, extra_c, self.rules, self.pool)
        if not ok["ok"]:
            self.n_invalid += 1
            return None
        key = K.canonical_key(main, extra)
        if key in self.cache:
            return self.cache[key]
        if self.n_evals >= self.max_evals:
            self.n_capped += 1
            return None
        main_arr, extra_arr = DS.to_arrays(main, extra)
        r = EV.evaluate({"main": main_arr, "extra": extra_arr},
                        self.tactics, self.sem, deep=self.deep,
                        groups=self.groups)
        vec = metric_vec(r, self.groups)
        rec = {"main": dict(main), "extra": dict(extra), "result": r,
               "vec": vec, "key": key}
        self.cache[key] = rec
        self.evaluated.append(rec)
        self.n_evals += 1
        return rec

    def _keys(self, axis):
        return AXES.get(axis) or AXES["target"]

    def _score(self, rec, axis):
        return tuple(rec["vec"].get(k, 0.0) for k in self._keys(axis))

    def _neighbors(self, rec, rng, n_try=6, top_k=10):
        main = Counter(rec["main"])
        extra = Counter(rec["extra"])
        donors = sorted(main, key=lambda c: (self.part.get(c, 0),
                                             rng.random()))
        recipients = [c for c in self.ranking
                      if main.get(c, 0) < DS.cap_for(self.rules, c)]
        cand = []
        for d in donors[:4]:
            for b in recipients[:top_k]:
                if b == d:
                    continue
                m = Counter(main)
                m[d] -= 1
                if m[d] <= 0:
                    del m[d]
                m[b] += 1
                cand.append(("main", m, Counter(extra)))
        e_targets = sorted({int(s.get("cid") if s.get("k") == "named"
                                  else s.get("source_cid"))
                            for t in self.tactics for s in t.get("E") or ()
                            if (s.get("cid") if s.get("k") == "named"
                                else s.get("source_cid")) is not None})
        e_targets = [c for c in e_targets if extra.get(c, 0) == 0 and
                     DS.cap_for(self.rules, c) > 0]
        for b in e_targets[:4]:
            e = Counter(extra)
            e[b] = 1
            if sum(e.values()) <= int(self.rules.get("extra_max", 15)):
                cand.append(("extra_add", Counter(main), e))
        for d in list(extra):
            e = Counter(extra)
            e[d] -= 1
            if e[d] <= 0:
                del e[d]
            cand.append(("extra_del", Counter(main), e))
        rng.shuffle(cand)
        return cand[:n_try]

    def climb(self, seed_deck, axis, rng, max_iters=10, n_try=6):
        cur = self.evaluate(Counter(seed_deck["main"]),
                            Counter(seed_deck["extra"]))
        if cur is None:
            return None
        for _ in range(max_iters):
            best, best_sc = None, self._score(cur, axis)
            for kind, m, e in self._neighbors(cur, rng, n_try=n_try):
                rec = self.evaluate(m, e)
                if rec is None:
                    continue
                sc = self._score(rec, axis)
                if sc > best_sc:
                    best, best_sc = rec, sc
            if best is None:
                break
            cur = best
        return cur

    def run_axes(self, axes, seed_modes=("tactic", "handtrap"),
                 seed_tactics=None, seed=256, max_iters=10):
        rng = random.Random(int(seed))
        best = {}
        for axis in axes:
            for mode in seed_modes:
                sd = DS.make_seed(self.pool, self.tactics, self.sem,
                                  self.rules, seed_tactics=seed_tactics,
                                  mode=mode, rng=rng)
                rec = self.climb(sd, axis, rng, max_iters=max_iters)
                if rec is not None and (axis not in best or
                                        self._score(rec, axis) >
                                        self._score(best[axis], axis)):
                    best[axis] = rec
        return best

    def pareto(self, axis_or_keys=None):
        if isinstance(axis_or_keys, str):
            keys = self._keys(axis_or_keys)
        else:
            keys = list(axis_or_keys or AXES["target"])
        items = [{"vec": {
            "target": r["vec"]["target"], "theme": r["vec"]["theme"],
            "card": r["vec"].get("card", 0.0),
            "startup": r["vec"]["startup"], "routes": r["vec"]["routes"],
            "handtrap": r["vec"]["handtrap"], "robust": r["vec"]["robust"],
            "caps": r["vec"]["caps"], "extra_used": r["vec"]["extra_used"],
        }} for r in self.evaluated]
        idx = DS.pareto(items, keys)
        return [self.evaluated[i] for i in idx]
