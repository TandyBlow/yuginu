"""CLI: build a 40-card main deck under one R25.8 evaluation mode A-E."""
import argparse
import json
import time
from collections import Counter

from experiments.circular_v2.r256 import constraints as K
from experiments.circular_v2.r256 import eval_sem as ESEM
from experiments.circular_v2.r256 import pipeline as PIPE, tactics_db as TDB
from experiments.circular_v2.r256 import validate as VA

from experiments.circular_v2.r258 import build_report as BR
from experiments.circular_v2.r258 import builder_search as BS
from experiments.circular_v2.r258.builder_seed import make_seed
from experiments.circular_v2.r258 import deck_eval as DE, env_probe as EP
from experiments.circular_v2.r258 import env_table as ET, paths as P, pool as PL
from experiments.circular_v2.r258 import sem_cache as SC

MODE_ENV = {"A": [], "B": [], "C": ["yaosheng"], "D": ["zhanji"],
            "E": ["yaosheng", "zhanji"]}
OPP_MODE = {"none": "A", "yaosheng": "C", "zhanji": "D", "both": "E"}


def _load_pool(ref):
    if ref in (None, "r258_pool"):
        return PL.build_pool()
    if ref in ("small", "medium", "independent"):
        raw = P.read_json(P.R256_OUT / "pools" / ("%s.json" % ref))
        return raw
    return P.read_json(ref)


def build(pool_ref="r258_pool", mode=None, opponent=None, main_size=40,
          extra_limit=15, copy_limit=3, seed=258, max_evals=120,
          max_iters=6, verify=False, n_hands=20, name=None, samples=100):
    t0 = time.perf_counter()
    if mode is None:
        mode = OPP_MODE.get(opponent or "none", "A")
    envs = MODE_ENV[mode]
    pool = _load_pool(pool_ref)
    mains = [int(c) for c in pool["main_cids"]]
    extras = [int(c) for c in pool["extra_cids"]]
    sem = SC.build_sem(mains + extras)
    db = TDB.ensure(pool)
    tactics = PIPE._filter_pool_tactics(pool, db.get("tactics") or [])
    rules = K.default_rules(copy_limit=copy_limit, main_size=main_size,
                            extra_max=extra_limit)
    table = None
    if envs:
        for env in envs:
            EP.probe_env(env, n_natural=samples)
        table = ET.build_table(envs)
    sd = make_seed(pool, tactics, sem, rules, seed=seed)
    search = BS.BuildSearch(pool, tactics, sem, rules, mode=mode,
                            table=table, envs=envs, max_evals=max_evals,
                            deep=(mode == "A"), seed=seed,
                            max_iters=max_iters)
    best = search.climb(sd)
    if best is None:
        return {"ok": False, "error": "no_legal_deck", "mode": mode}
    main_c, extra_c = best["main"], best["extra"]
    main_arr = [c for c, n in sorted(main_c.items()) for _ in range(n)]
    extra_arr = [c for c, n in sorted(extra_c.items()) for _ in range(n)]
    legal = K.validate_deck(main_arr, extra_arr, rules)
    out_name = name or ("r258_%s_%s" % (mode, pool.get("name", "pool")))
    rec = dict(best)
    rec["_tactics"] = tactics
    report = BR.build_report(main_c, extra_c, rec, table, envs)
    rec.pop("_tactics", None)
    env_eval = DE.eval_deck(Counter(main_c), Counter(extra_c), envs=envs,
                            table=table, tactics=None,
                            include_r256=False) if envs else None
    ydk_path = P.OUT / "decks" / (out_name + ".ydk")
    P.write_ydk(ydk_path, main_arr, extra_arr)
    txt_path = P.OUT / "decks" / (out_name + ".txt")
    P.write_text(txt_path, report["decklist"])
    verification = {"legal": legal}
    if verify:
        try:
            verification["r256"] = VA.validate_deck(
                out_name, main_arr, extra_arr, tactics, sem, pool,
                groups={}, n_hands=n_hands, seed=seed + 9000,
                search_fallback=False)
        except Exception as exc:
            verification["r256_error"] = str(exc)
    main_json = dict(rec)
    main_json["main"] = {str(k): int(v) for k, v in sorted(main_c.items())}
    main_json["extra"] = {str(k): int(v) for k, v in sorted(extra_c.items())}
    main_json["key"] = None
    main_json["result_summary"] = {
        "A": (rec["result"].get("A") or {}),
        "B": {k: v for k, v in (rec["result"].get("B") or {}).items()
              if k != "top_capability_sets"},
        "D": rec["result"].get("D"),
    }
    main_json.pop("result", None)
    doc = {
        "schema": "r258_build_v1", "ok": True, "name": out_name,
        "mode": mode, "opponent": opponent, "envs": envs,
        "args": {"pool": pool_ref, "main_size": main_size,
                 "extra_limit": extra_limit, "copy_limit": copy_limit,
                 "seed": seed, "max_evals": max_evals,
                 "max_iters": max_iters, "samples": samples},
        "main_counts": {str(k): int(v) for k, v in sorted(main_c.items())},
        "extra_counts": {str(k): int(v) for k, v in sorted(extra_c.items())},
        "vec": rec["vec"],
        "best_eval": main_json,
        "env_eval": env_eval,
        "report": report,
        "legal": legal,
        "verification": verification,
        "n_evaluated": search.n_evals, "n_lookups": search.n_lookups,
        "n_invalid": search.n_invalid, "n_capped": search.n_capped,
        "pareto_E": [
            {"main": {str(k): v for k, v in r["main"].items()},
             "vec": {k: r["vec"].get(k) for k in
                     ("startup", "yaosheng_impact", "zhanji_impact",
                      "yaosheng_legal", "zhanji_legal")}}
            for r in search.pareto(["startup", "yaosheng_impact",
                                    "zhanji_impact"])
        ] if mode == "E" else None,
        "outputs": {"ydk": str(ydk_path), "txt": str(txt_path)},
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    P.write_json(P.OUT / "builds" / (out_name + ".json"), doc)
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.8 autonomous deck builder")
    ap.add_argument("--pool", default="r258_pool")
    ap.add_argument("--opponent", default=None,
                    choices=["none", "yaosheng", "zhanji", "both"])
    ap.add_argument("--mode", default=None, choices=["A", "B", "C", "D", "E"])
    ap.add_argument("--main-size", type=int, default=40)
    ap.add_argument("--extra-limit", type=int, default=15)
    ap.add_argument("--copy-limit", type=int, default=3)
    ap.add_argument("--seed", type=int, default=258)
    ap.add_argument("--max-evals", type=int, default=120)
    ap.add_argument("--max-iters", type=int, default=6)
    ap.add_argument("--samples", type=int, default=100)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--n-hands", type=int, default=20)
    ap.add_argument("--name", default=None)
    args = ap.parse_args(argv)
    rec = build(pool_ref=args.pool, mode=args.mode, opponent=args.opponent,
                main_size=args.main_size, extra_limit=args.extra_limit,
                copy_limit=args.copy_limit, seed=args.seed,
                max_evals=args.max_evals, max_iters=args.max_iters,
                verify=args.verify, n_hands=args.n_hands, name=args.name,
                samples=args.samples)
    if not rec.get("ok"):
        print(json.dumps(rec, ensure_ascii=False))
        return 1
    brief = {
        "ok": True, "name": rec["name"], "mode": rec["mode"],
        "main_counts": rec["main_counts"],
        "extra_counts": rec["extra_counts"],
        "vec": rec["vec"],
        "n_evaluated": rec["n_evaluated"],
        "legal_ok": rec["legal"]["ok"],
        "outputs": rec["outputs"],
        "elapsed_s": rec["elapsed_s"],
    }
    if rec.get("verification", {}).get("r256"):
        v = rec["verification"]["r256"].get("sampled") or {}
        brief["verify"] = {k: v.get(k) for k in
                           ("n_hands", "static_coverage_rate", "n_engine_ok",
                            "n_engine_fail", "n_uncovered")}
    print(json.dumps(brief, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
