"""Orchestrate R25.8 probes, builds, evaluations, analyses and acceptance."""
import argparse
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from experiments.circular_v2.r258 import acceptance as AC
from experiments.circular_v2.r258 import acceptance_hands as AH
from experiments.circular_v2.r258 import build as BD, deck_eval as DE
from experiments.circular_v2.r258 import env_probe as EP, env_probe_recompute as ER
from experiments.circular_v2.r258 import env_table as ET, mechanism_study as MS
from experiments.circular_v2.r258 import frozen as FZ
from experiments.circular_v2.r258 import mechanism_targeted as MT
from experiments.circular_v2.r258 import omniscient_gap as OG
from experiments.circular_v2.r258 import paths as P, perf_probe as PF
from experiments.circular_v2.r258 import replays as RP, response_matrix as RM
from experiments.circular_v2.r258 import scenario_b as SB, synergy as SY


def probe_envs(envs=("yaosheng", "zhanji")):
    out = {}
    for env in envs:
        out[env] = EP.probe_env(env, n_natural=100)
    ER.recompute_all(envs)
    table = ET.build_table(envs)
    P.write_json(P.OUT / "env_table.json", table)
    return table


def _build_worker(kw):
    return BD.build(**kw)


def build_all(max_evals=110, seed=258, samples=100):
    jobs = [
        {"pool_ref": "r258_pool", "mode": "A", "opponent": "none",
         "max_evals": max_evals, "seed": seed, "samples": samples},
        {"pool_ref": "r258_pool", "mode": "B", "opponent": "none",
         "max_evals": max_evals, "seed": seed, "samples": samples},
        {"pool_ref": "r258_pool", "mode": "C", "opponent": "yaosheng",
         "max_evals": max_evals, "seed": seed, "samples": samples},
        {"pool_ref": "r258_pool", "mode": "D", "opponent": "zhanji",
         "max_evals": max_evals, "seed": seed, "samples": samples},
        {"pool_ref": "r258_pool", "mode": "E", "opponent": "both",
         "max_evals": max_evals, "seed": seed, "samples": samples},
    ]
    with ProcessPoolExecutor(max_workers=min(5, len(jobs))) as ex:
        results = list(ex.map(_build_worker, jobs))
    out = {}
    for r in results:
        if r.get("ok"):
            out[r["mode"]] = r
    P.write_json(P.OUT / "builds" / "summary.json", {
        "schema": "r258_build_summary_v1",
        "modes": {m: {"name": r["name"], "main_counts": r["main_counts"],
                      "extra_counts": r["extra_counts"], "vec": r["vec"],
                      "n_evaluated": r["n_evaluated"],
                      "n_capped": r["n_capped"],
                      "elapsed_s": r["elapsed_s"],
                      "legal": r["legal"]["ok"]}
                  for m, r in out.items()}})
    return out


def eval_builds(builds, envs=("yaosheng", "zhanji")):
    table = ET.build_table(envs)
    out = {}
    for mode, doc in builds.items():
        mc = Counter({int(k): int(v) for k, v in doc["main_counts"].items()})
        ec = Counter({int(k): int(v) for k, v in doc["extra_counts"].items()})
        res = DE.eval_deck(mc, ec, envs=envs, table=table,
                           include_r256=False)
        res["build_name"] = doc["name"]
        res["mode"] = mode
        P.write_json(P.OUT / "evals" / ("%s_eval.json" % doc["name"]), res)
        out[mode] = res
    baseline = P.read_ydk(P.R256_OUT / "decks" / "exp_A_target_laplace.ydk")
    bres = DE.eval_deck(Counter(baseline["main"]), Counter(baseline["extra"]),
                        envs=envs, table=table, include_r256=False)
    bres["build_name"] = "r256_baseline_exp_A_target_laplace"
    P.write_json(P.OUT / "evals" / "r256_baseline_eval.json", bres)
    out["baseline"] = bres
    return out


def analysis(envs=("yaosheng", "zhanji"), acceptance_n=12, full_windows=2):
    mech = MS.summarize_all(envs)
    P.write_json(P.OUT / "mechanism.json", mech)
    syn = SY.run_all(envs)
    for env in envs:
        syn[env]["holdout"] = SY.run_synergy(env, seeds_per_pair=2,
                                             seed0=95000)
    P.write_json(P.OUT / "synergy.json", syn)
    perf = PF.run_perf()
    P.write_json(P.OUT / "perf.json", perf)
    mt = {}
    for env in envs:
        mt[env] = {"nibiru": MT.nibiru_case(env),
                   "lock": MT.lock_case(env),
                   "maxx": MT.maxx_case(env)}
    mt["maxx_multi_summon"] = MT.maxx_multi_summon_case()
    P.write_json(P.OUT / "mechanism_targeted.json", mt)
    FZ.write_frozen()
    RM.build_matrix(envs)
    RP.run_all(envs)
    gap = OG.run_all(envs)
    P.write_json(P.OUT / "omniscient_gap.json", gap)
    return {"mechanism": mech, "synergy": syn, "perf": perf, "targeted": mt,
            "gap": gap}


def acceptance(builds, envs=("yaosheng", "zhanji"), n_hands=200,
               replan_n=12, full_windows=2):
    out = {"schema": "r258_acceptance_v1", "hands": {}, "replan": {},
           "public": {}, "scenario_b": {}}
    table = ET.build_table(envs)
    for mode, doc in builds.items():
        main_arr = [int(c) for c, n in sorted(
            ((int(k), int(v)) for k, v in doc["main_counts"].items()))
            for _ in range(n)]
        extra_arr = [int(c) for c, n in sorted(
            ((int(k), int(v)) for k, v in doc["extra_counts"].items()))
            for _ in range(n)]
        out["hands"][mode] = AH.deck_hands_report(
            main_arr, extra_arr, n_hands=n_hands, seed=91000)
        mc = Counter(main_arr)
        ev = DE.eval_deck(mc, Counter(extra_arr), envs=envs, table=table,
                          include_r256=False)
        for env in envs:
            rows = ev["envs"][env]["handtrap_cards"]
            cands = [r for r in rows.values()
                     if r.get("count", 0) > 0 and
                     (r.get("env_probe") or {}).get("impact_rate", 0) and
                     (r.get("env_probe") or {}).get("P_legal_route", 0)]
            def _pick_score(r):
                st = r.get("env_probe") or {}
                return (r.get("count", 0) * (st.get("impact_rate") or 0) *
                        (0.5 + (st.get("interrupt_rate") or 0)))
            cands.sort(key=lambda r: (-_pick_score(r),
                                      str(r.get("name") or r["cid"])))
            if not cands:
                continue
            cid = int(cands[0]["cid"])
            rep = AC.replan_batch(main_arr, extra_arr, env, cid,
                                  n_samples=replan_n, seed0=92000,
                                  full_windows=full_windows)
            out["replan"]["%s_%s_%d" % (mode, env, cid)] = rep
            pub = AC.public_control_batch(env, cid, n_samples=5,
                                          seed0=92000)
            out["public"]["%s_%s_%d" % (mode, env, cid)] = pub
            out["scenario_b"]["%s_%s" % (mode, env)] = SB.run_scenario_b(
                env, main_arr, extra_arr, n=3, seed0=93000)
    P.write_json(P.OUT / "acceptance" / "acceptance.json", out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.8 full experiment runner")
    ap.add_argument("--steps", default="probe,build,eval,analysis,acceptance")
    ap.add_argument("--max-evals", type=int, default=110)
    ap.add_argument("--seed", type=int, default=258)
    ap.add_argument("--replan-n", type=int, default=12)
    ap.add_argument("--n-hands", type=int, default=200)
    args = ap.parse_args(argv)
    steps = set(s.strip() for s in args.steps.split(",") if s.strip())
    t0 = time.perf_counter()
    if "probe" in steps:
        table = probe_envs()
        print("probe done", {k: v.get("elapsed_s") for k, v in table["envs"].items()},
              flush=True)
    builds = {}
    summary_path = P.OUT / "builds" / "summary.json"
    if "build" in steps:
        builds = build_all(max_evals=args.max_evals, seed=args.seed)
        print("builds done", {k: v.get("elapsed_s") for k, v in builds.items()},
              flush=True)
    elif summary_path.exists():
        summary = P.read_json(summary_path)
        for mode, s in (summary.get("modes") or {}).items():
            p = P.OUT / "builds" / (s["name"] + ".json")
            if p.exists():
                builds[mode] = P.read_json(p)
    if "eval" in steps and builds:
        evals = eval_builds(builds)
        print("eval done", list(evals), flush=True)
    if "analysis" in steps:
        analysis()
        print("analysis done", flush=True)
    if "acceptance" in steps and builds:
        acceptance(builds, replan_n=args.replan_n, n_hands=args.n_hands)
        print("acceptance done", flush=True)
    print("TOTAL", round(time.perf_counter() - t0, 2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
