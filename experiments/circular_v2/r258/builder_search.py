"""Deterministic full-pool local search over R25.6 tactics/semantics."""
from collections import Counter

from experiments.circular_v2.r256 import constraints as K, deckspace as DS
from experiments.circular_v2.r256 import evaluate as REV

from experiments.circular_v2.r258 import builder_metrics as BM
from experiments.circular_v2.r258.builder_neighbors import make_neighbors
from experiments.circular_v2.r258.builder_seed import _h

KEYS = {
    "A": ["startup", "routes", "handtrap", "robust", "caps", "extra_used"],
    "B": ["success_generic", "usable_any2", "usable_any_distinct",
          "negate", "destroy", "banish", "gy_disruption", "lock",
          "self_special", "draw", "startup", "routes", "caps", "extra_used"],
    "C": ["yaosheng_success", "yaosheng_impact", "yaosheng_legal",
          "startup", "routes", "caps", "extra_used"],
    "D": ["zhanji_success", "zhanji_impact", "zhanji_legal",
          "startup", "routes", "caps", "extra_used"],
    "E": ["min_success", "min_impact", "min_legal", "startup", "routes",
          "caps", "extra_used"],
}


class BuildSearch:
    def __init__(self, pool, tactics, sem, rules, mode="A", table=None,
                 envs=(), max_evals=120, deep=True, seed=258,
                 max_iters=4):
        self.pool, self.tactics, self.sem = pool, tactics, sem
        self.rules, self.mode = rules, mode
        self.table, self.envs = table, list(envs)
        self.max_evals, self.deep, self.seed = int(max_evals), deep, int(seed)
        self.max_iters = int(max_iters)
        self.batch, self.donor_k = 20, 6
        self.mains = [int(c) for c in DS.main_cids(pool)]
        self.extras = [int(c) for c in DS.extra_cids(pool)]
        from experiments.circular_v2.r253 import tactic as T
        self.part = Counter()
        for t in tactics:
            for z in ("H", "D"):
                for s in t.get(z) or ():
                    for c in self.mains:
                        if T.slot_matches(s, c):
                            self.part[c] += 1
        self.cache, self.evaluated = {}, []
        self.n_evals = self.n_lookups = self.n_invalid = 0
        self.n_capped = 0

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
        res = REV.evaluate({"main": main_arr, "extra": extra_arr},
                           self.tactics, self.sem, deep=self.deep, groups={})
        vec = BM.r256_vec(res)
        rec = {"main": dict(main), "extra": dict(extra), "result": res,
               "vec": vec, "key": key}
        if self.mode != "A":
            g = BM.generic_metrics(main)
            for k in ("usable_ht", "usable_ht2", "usable_distinct",
                      "usable_any", "usable_any2", "usable_any_distinct",
                      "negate", "destroy", "banish", "gy_disruption", "lock",
                      "self_special", "draw", "traps_from_hand"):
                v = g.get(k)
                vec[k] = v.get("probability", 0.0) if isinstance(v, dict) \
                    else float(v or 0.0)
            rec["generic"] = g
        if self.envs:
            em = BM.env_metrics(main, self.table, self.envs)
            for env in self.envs:
                vec[env + "_impact"] = em[env + "_impact"]
                vec[env + "_legal"] = em[env + "_legal"]
                vec[env + "_have"] = em[env + "_have"]
                vec[env + "_unknown"] = em[env + "_unknown"]
            for k in ("min_impact", "min_legal", "min_have", "max_unknown"):
                if k in em:
                    vec[k] = em[k]
            rec["env_metrics"] = em
        if self.mode != "A":
            s0 = vec.get("startup", 0.0)
            vec["success_generic"] = 1.0 - (1.0 - s0) * (
                1.0 - vec.get("usable_any", 0.0))
            for env in self.envs:
                vec[env + "_success"] = 1.0 - (1.0 - s0) * (
                    1.0 - vec.get(env + "_impact", 0.0))
            if len(self.envs) >= 2:
                vec["min_success"] = min(
                    vec[e + "_success"] for e in self.envs)
        self.cache[key] = rec
        self.evaluated.append(rec)
        self.n_evals += 1
        return rec

    def score(self, rec):
        return tuple(float(rec["vec"].get(k, 0.0)) for k in KEYS[self.mode])

    def _neighbors(self, rec):
        return make_neighbors(self, rec)

    def climb(self, seed_deck):
        cur = self.evaluate(Counter(seed_deck["main"]),
                            Counter(seed_deck["extra"]))
        if cur is None:
            return None
        for _ in range(self.max_iters):
            if self.n_evals >= self.max_evals:
                break
            neigh = self._neighbors(cur)
            best, best_sc = None, self.score(cur)
            off = 0
            while off < len(neigh) and self.n_evals < self.max_evals:
                chunk = neigh[off:off + self.batch]
                off += len(chunk)
                for kind, m, e in chunk:
                    if self.n_evals >= self.max_evals:
                        break
                    rec = self.evaluate(m, e)
                    if rec is None:
                        continue
                    sc = self.score(rec)
                    take = sc > best_sc or (
                        sc == best_sc and best is None and
                        _h(self.seed, "tie", rec["key"]) <
                        _h(self.seed, "tie", cur["key"]))
                    if take:
                        best, best_sc = rec, sc
                if best is not None:
                    break
            if best is None:
                break
            cur = best
        return cur

    def pareto(self, keys):
        items = [{"vec": r["vec"]} for r in self.evaluated]
        idx = DS.pareto(items, keys)
        return [self.evaluated[i] for i in idx]
