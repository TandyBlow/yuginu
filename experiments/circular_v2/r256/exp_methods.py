"""Methods comparison, tactic-discovery iteration, controls and audit runs."""
import time
from collections import Counter

from . import audit as AU, baseline as BL, beam as BM, constraints as K
from . import degrade as DG, deckspace as DS, eval_sem as ES, iterate as IT
from . import paths as P, pipeline as PL, pools as PO, search as SR
from . import tactics_db as TDB
from .exp_common import _save


def run_methods(pool_ref="small", name_prefix="exp", prefix=None):
    name_prefix = prefix or name_prefix
    p = PO.load_pool(pool_ref)
    db = TDB.ensure(p, target=88021907, granted=17946349)
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p),
                       cache_name=p.get("name"))
    tactics = PL._filter_pool_tactics(p, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    out = {}
    t0 = time.time()
    beams = BM.beam_build(p, tactics, sem, rules, beam_width=4, branch=12,
                          priority_ids=groups["target"])
    s = SR.Search(p, tactics, sem, rules, groups=groups, deep=True,
                  max_evals=len(beams) + 5)
    br = []
    for b in beams:
        rec = s.evaluate(Counter(b["main"]), Counter(b["extra"]))
        if rec is not None:
            br.append({"main": rec["main"], "extra": rec["extra"],
                       "vec": rec["vec"], "proxy_key": b["proxy_key"]})
    out["beam"] = {"decks": br, "elapsed_s": round(time.time() - t0, 2),
                   "best": max(br, key=lambda x: (x["vec"]["target"],
                                                  x["vec"]["startup"]))
                   if br else None}
    t1 = time.time()
    rand = BL.random_baseline(p, tactics, sem, rules, n=20, seed=256,
                              groups=groups)
    out["random"] = {
        "n": rand["n"], "seeds": rand["seeds"],
        "elapsed_s": round(time.time() - t1, 2),
        "metrics": [{"main": r["main"], "extra": r["extra"],
                     "vec": r["vec"]} for r in rand["decks"]],
        "best_target": max((r["vec"]["target"] for r in rand["decks"]),
                           default=0),
        "mean_target": (sum(r["vec"]["target"] for r in rand["decks"]) /
                        len(rand["decks"]) if rand["decks"] else 0),
        "mean_startup": (sum(r["vec"]["startup"] for r in rand["decks"]) /
                         len(rand["decks"]) if rand["decks"] else 0),
    }
    t2 = time.time()
    ttac = [t for t in tactics if t["id"] in groups["target"]]
    ex = BL.exact_core_enum(p, ttac, sem, rules, k=4,
                            groups={"target": groups["target"]},
                            max_results=8)
    out["exact_enum"] = {
        "ok": ex.get("ok"), "core_cids": ex.get("core_cids"),
        "space_size": ex.get("space_size"),
        "n_evaluated": ex.get("n_evaluated"),
        "keys": ex.get("keys"), "n_pareto": ex.get("n_pareto"),
        "best": ex.get("best"), "top": ex.get("top", [])[:3],
        "elapsed_s": round(time.time() - t2, 2),
        "note": ex.get("note"),
    }
    _save("%s_methods" % name_prefix, out)
    return out


def run_iteration(pool_ref="small", prev_run=None, name_prefix="exp"):
    p = PO.load_pool(pool_ref)
    db = TDB.ensure(p, target=88021907, granted=17946349)
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p),
                       cache_name=p.get("name"))
    tactics = PL._filter_pool_tactics(p, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    start_deck = None
    if prev_run:
        rp = P.OUT / "runs" / ("%s.json" % prev_run)
        if rp.exists():
            rr = P.read_json(rp)
            start_deck = {"main": rr.get("main_counts"),
                          "extra": rr.get("extra_counts")}
    goal = {"target": 88021907, "goal_level": "G3",
            "granted_by": 17946349, "material_card": 17946349}
    res = IT.iterate(p, tactics, sem, rules, groups, axis="target",
                     rounds=3, seed=256, max_evals=70, n_hands=60,
                     max_hands=6, start_deck=start_deck, goal=goal)
    _save("%s_iteration" % name_prefix, res)
    return res


def run_degrade(pool_ref="small", name_prefix="exp", prefix=None):
    name_prefix = prefix or name_prefix
    p = PO.load_pool(pool_ref)
    db = TDB.ensure(p, target=88021907, granted=17946349)
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p),
                       cache_name=p.get("name"))
    tactics = PL._filter_pool_tactics(p, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    res = {"schema": "r256_degrade_v1",
           "controls": DG.build_controls(p, tactics, sem, rules,
                                         groups=groups)}
    _save("%s_degrade" % name_prefix, res)
    return res


def run_audit(pool_ref="small", run_name="exp_A_target_laplace",
              name_prefix="exp", prefix=None):
    name_prefix = prefix or name_prefix
    p = PO.load_pool(pool_ref)
    db = TDB.ensure(p, target=88021907, granted=17946349)
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p),
                       cache_name=p.get("name"))
    tactics = PL._filter_pool_tactics(p, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=3)
    rr = P.read_json(P.OUT / "runs" / ("%s.json" % run_name))
    main_arr = [int(c) for c, n in sorted(rr["main_counts"].items())
                for _ in range(int(n))]
    extra_arr = [int(c) for c, n in sorted(rr["extra_counts"].items())
                 for _ in range(int(n))]
    res = AU.run_audit(p, tactics, sem, rules, groups=None,
                       deck_main=main_arr, deck_extra=extra_arr)
    _save("%s_audit" % name_prefix, res)
    return res
