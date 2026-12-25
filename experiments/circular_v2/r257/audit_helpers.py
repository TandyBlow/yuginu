"""Read-only bridge into frozen R25.6 data and evaluator (never mutates r256)."""
from collections import Counter

from experiments.circular_v2.r256 import constraints as K, deckspace as DS
from experiments.circular_v2.r256 import eval_sem as ES, evaluate as EV
from experiments.circular_v2.r256 import paths as P256, pipeline as PL
from experiments.circular_v2.r256 import pools as PO, search as SR
from experiments.circular_v2.r256 import tactics_db as TDB

R256 = P256.OUT


def load_small():
    pool = PO.load_pool("small")
    sem = ES.build_sem(DS.main_cids(pool) + DS.extra_cids(pool),
                       cache_name="small")
    tactics = PL._filter_pool_tactics(
        pool, TDB.ensure(pool, target=88021907, granted=17946349)["tactics"])
    rules = K.default_rules(copy_limit=3)
    return pool, sem, tactics, rules


def target_ids(tactics):
    return {t["id"] for t in tactics
            if (t.get("goal") or {}).get("target") == 88021907 and
            (t.get("goal") or {}).get("granted_by") == 17946349}


def arrs(counts):
    return [int(c) for c, n in sorted(
        ((int(k), int(v)) for k, v in counts.items())) for _ in range(n)]


def counts_from_run(name):
    rr = P256.read_json(R256 / "runs" / ("%s.json" % name))
    main = {int(k): int(v) for k, v in rr["main_counts"].items()}
    extra = {int(k): int(v) for k, v in rr["extra_counts"].items()}
    return rr, Counter(main), Counter(extra)


def eval_counts(main_c, extra_c, tactics, sem, groups):
    r = EV.evaluate({"main": arrs(main_c), "extra": arrs(extra_c)},
                    tactics, sem, deep=True, groups=groups)
    return r, SR.metric_vec(r, groups)


def vec_brief(v):
    keys = ("target", "startup", "handtrap", "robust", "routes", "caps",
            "extra_used", "dup", "bricks")
    return {k: round(float(v.get(k, 0.0)), 6) for k in keys}


def diff_keys(a, b, prefix=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            ka, kb = a.get(k), b.get(k)
            if isinstance(ka, dict) and isinstance(kb, dict):
                out.extend(diff_keys(ka, kb, prefix + "/" + str(k)))
            elif isinstance(ka, float) or isinstance(kb, float):
                if abs(float(ka or 0) - float(kb or 0)) > 1e-12:
                    out.append(prefix + "/" + str(k))
            elif ka != kb:
                out.append(prefix + "/" + str(k))
    return out


def priority_positions(tactics, pool, sem):
    ranking, part = DS.priority_pool(tactics, pool, sem)
    return ranking, part, {c: i for i, c in enumerate(ranking)}


def first_n_recipients(ranking, main_c, rules, n=10):
    return [c for c in ranking if main_c.get(c, 0) < DS.cap_for(rules, c)][:n]
