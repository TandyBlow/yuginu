"""Stage runner for R25.6 experiments, controls, audits and validation."""
import argparse
import time
from collections import Counter

from . import constraints as K, deckspace as DS, eval_sem as ES
from . import evaluate as EV, exp_runner as EX, freeze as FR, paths as P
from . import pipeline as PL, pools as PO, search as SR, tactics_db as TDB
from . import validation_run as VR

STAGES = ["A", "B", "C", "D", "E", "methods", "iteration", "degrade",
          "audit", "extra_pools", "validation", "perf"]


def _perf(prefix="exp"):
    t0 = time.time()
    p = PO.load_pool("small")
    t_pool = round(time.time() - t0, 4)
    t1 = time.time()
    sem = ES.build_sem(DS.main_cids(p) + DS.extra_cids(p), cache_name="small")
    t_sem = round(time.time() - t1, 4)
    db = TDB.ensure(p, target=88021907, granted=17946349)
    tactics = PL._filter_pool_tactics(p, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=3)
    groups = {"target": {t["id"] for t in tactics
                         if (t.get("goal") or {}).get("target") == 88021907}}
    rr = P.read_json(P.OUT / "runs" / ("%s_A_target_laplace.json" % prefix))
    main_arr = [int(c) for c, n in sorted(rr["main_counts"].items())
                for _ in range(int(n))]
    extra_arr = [int(c) for c, n in sorted(rr["extra_counts"].items())
                 for _ in range(int(n))]
    deck = {"main": main_arr, "extra": extra_arr}
    t2 = time.time()
    R = 5
    for _ in range(R):
        EV.evaluate(deck, tactics, sem, deep=True, groups=groups)
    t_eval = round((time.time() - t2) / R, 4)
    s = SR.Search(p, tactics, sem, rules, groups=groups, deep=True,
                  max_evals=60)
    t3 = time.time()
    sd = DS.make_seed(p, tactics, sem, rules, seed_tactics=None)
    s.evaluate(Counter(sd["main"]), Counter(sd["extra"]))
    t_build_one = round(time.time() - t3, 4)
    stats = {
        "pool_load_s": t_pool, "sem_cache_load_s": t_sem,
        "single_deck_eval_s": t_eval,
        "one_deck_search_eval_s": t_build_one,
        "peak_memory_mb": FR.peak_memory_mb(),
        "pool_candidates": p.get("main_count"),
        "extra_candidates": p.get("extra_count"),
        "tactics_available_small": len(tactics),
        "tactic_db_totals": {},
    }
    for nm in ("small", "medium", "independent"):
        fp = P.OUT / "tactics" / ("%s.json" % nm)
        if fp.exists():
            d = P.read_json(fp)
            stats["tactic_db_totals"][nm] = {
                "n_tactics": d.get("n_tactics", len(d.get("tactics") or [])),
                "n_verified": sum(1 for t in d.get("tactics") or []
                                  if t.get("engine_verified")),
                "elapsed_s": d.get("elapsed_s"),
                "target_solutions": ((d.get("target") or {})
                                     .get("n_solutions")),
                "target_verified": len(((d.get("target") or {})
                                        .get("verified") or [])),
                "generic_targets": len(((d.get("generic") or {})
                                        .get("targets") or [])),
                "generic_verified": len(((d.get("generic") or {})
                                         .get("verified") or [])),
                "main_verified": len(((d.get("main") or {})
                                      .get("verified") or [])),
            }
    P.write_json(P.OUT / "performance.json", stats)
    return stats


def _extra_pools(prefix="exp", max_evals=90):
    out = {}
    from . import discover_xyz as DX
    pm = PO.load_pool("medium")
    dbm = TDB.ensure(pm, target=88021907, granted=17946349)
    if not ((dbm.get("generic") or {}).get("verified")):
        gen = DX.discover_generic(pm, budget=6000, cap=2, max_verify=2,
                                  max_material_sets=220,
                                  per_target_time=30)
        dbm["generic"] = gen
        TDB._merge(dbm["tactics"], gen.get("verified") or [])
    mm = set(DS.main_cids(pm)) | set(DS.extra_cids(pm))
    mids = {t.get("id") for t in dbm["tactics"]}
    imported = []
    for src in ("small", "independent"):
        fp = P.OUT / "tactics" / ("%s.json" % src)
        if not fp.exists():
            continue
        sd = P.read_json(fp)
        for t in sd.get("tactics") or ():
            if not t.get("engine_verified") or t.get("id") in mids:
                continue
            req = {int(k) for k in (t.get("required_main") or {})}
            req |= {int(k) for k in (t.get("required_extra") or {})}
            if req <= mm:
                dbm["tactics"].append(t)
                mids.add(t.get("id"))
                imported.append({"id": t.get("id"), "from": src})
    dbm["imported_generic_tactics"] = imported
    dbm["n_tactics"] = len(dbm["tactics"])
    TDB.save_tactics(pm, dbm)
    for pool_name in ("medium", "independent"):
        for mode, kw in (("target", {"target": 88021907,
                                     "granted": 17946349,
                                     "name": "%s_A_target_laplace_%s"
                                     % (prefix, pool_name)}),
                         ("free", {"name": "%s_C_free_%s"
                                   % (prefix, pool_name)})):
            rec = PL.build(pool_name, mode=mode, seed=256,
                           max_evals=max_evals, counterfactual=False, **kw)
            out[pool_name + "_" + mode] = EX._brief(rec)
    P.write_json(P.OUT / "experiments" / ("%s_extra_pools.json" % prefix),
                 out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stages", default=",".join(STAGES))
    ap.add_argument("--prefix", default="exp")
    ap.add_argument("--n-hands", type=int, default=200)
    ap.add_argument("--max-evals", type=int, default=140)
    args = ap.parse_args(argv)
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    res = {}
    t0 = time.time()
    for st in stages:
        ts = time.time()
        if st in ("A", "B", "C"):
            if st == "A":
                rec = PL.build("small", mode="target", target=88021907,
                               granted=17946349, seed=256,
                               max_evals=args.max_evals,
                               name="%s_A_target_laplace" % args.prefix)
            elif st == "B":
                rec = PL.build("small", mode="theme", theme="mathmech",
                               seed=256, max_evals=args.max_evals,
                               name="%s_B_theme_mathmech" % args.prefix)
            else:
                rec = PL.build("small", mode="free", seed=256,
                               max_evals=args.max_evals,
                               name="%s_C_free" % args.prefix)
            res[st] = EX._brief(rec)
            oldp = P.OUT / "experiments" / ("%s_ABC.json" % args.prefix)
            cur = P.read_json(oldp) if oldp.exists() else {}
            cur[st] = res[st]
            P.write_json(oldp, cur)
        elif st == "D":
            res["D"] = EX.run_D(prefix=args.prefix)
        elif st == "E":
            res["E"] = EX.run_E(prefix=args.prefix)
        elif st == "methods":
            res["methods"] = EX.run_methods(prefix=args.prefix)
        elif st == "iteration":
            res["iteration"] = EX.run_iteration(
                prev_run="%s_A_target_laplace" % args.prefix,
                name_prefix=args.prefix)
        elif st == "degrade":
            res["degrade"] = EX.run_degrade(prefix=args.prefix)
        elif st == "audit":
            res["audit"] = EX.run_audit(
                run_name="%s_A_target_laplace" % args.prefix,
                name_prefix=args.prefix)
        elif st == "extra_pools":
            res["extra_pools"] = _extra_pools(prefix=args.prefix,
                                              max_evals=90)
        elif st == "validation":
            res["validation"] = VR.run_validation(
                n_hands=args.n_hands, prefix=args.prefix)
        elif st == "perf":
            res["perf"] = _perf(prefix=args.prefix)
        else:
            raise SystemExit("unknown stage: " + st)
        res.setdefault("timings", {})[st] = round(time.time() - ts, 2)
        print("stage", st, "done", res["timings"][st], "s", flush=True)
    res["total_s"] = round(time.time() - t0, 2)
    P.write_json(P.OUT / "last_run.json", res)
    P.write_json(P.OUT / "freeze.json", FR.manifest(
        {"stages": stages, "prefix": args.prefix,
         "n_hands": args.n_hands, "max_evals": args.max_evals}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
