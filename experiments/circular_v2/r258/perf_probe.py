"""Performance measurements for R25.8 engine/window/cache/build paths."""
import json
import time
import tracemalloc
from collections import Counter

from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import builder_metrics as BM, cache as CA
from experiments.circular_v2.r258 import deck_eval as DE, env_probe as EP
from experiments.circular_v2.r258 import env_probe_util as U, env_table as ET
from experiments.circular_v2.r258 import opp_samples as OS, paths as P, routes as RT


def _t(fn):
    t0 = time.perf_counter()
    out = fn()
    return round(time.perf_counter() - t0, 4), out


def run_perf(env="yaosheng", seed0=77700):
    samples = OS.natural_samples(env, n=3, seed0=seed0)
    s = samples[0]
    hand = [14558127, 23434538, U.NORMAL_FILLER, U.NORMAL_FILLER,
            U.NORMAL_FILLER]
    spec = OS.spec_for(s, hand, U.our_deck(), U.our_extra(env))
    t_exp, route_quiet = _t(lambda: RT.drive_route(
        spec, watch_cids=(), record_all_windows=False, collect_actions=True))
    t_win, route = _t(lambda: RT.drive_route(
        spec, watch_cids=[14558127, 23434538], record_all_windows=True,
        collect_actions=True))
    hits = [w for w in route["windows"] if w.get("watch_hit_labels")]
    ash_hits = [w for w in hits if any(
        "c14558127" in str(lab)
        for lab in (w.get("watch_hit_labels") or ()))]
    branch_elapsed = branch_ok = None
    joint_elapsed = joint_ok = None
    peak_branch = None
    if ash_hits:
        w = ash_hits[0]
        tracemalloc.start()
        tb, b = _t(lambda: BR.execute_branch(
            spec, route["actions"], w["prefix_len"], card_cid=14558127))
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        branch_elapsed, branch_ok = tb, b.get("ok")
        peak_branch = peak
        tj, b2 = _t(lambda: BR.execute_branch(
            spec, route["actions"], w["prefix_len"], card_cid=14558127,
            second_cid=23434538))
        joint_elapsed, joint_ok = tj, b2.get("ok")
    t_cache1, _ = _t(lambda: CA.versions())
    t_cache2, _ = _t(lambda: EP.probe_env(env, n_natural=100))
    table = ET.build_table(("yaosheng", "zhanji"))
    deck = P.read_ydk(P.R256_OUT / "decks" / "exp_A_target_laplace.ydk")
    mc = Counter(deck["main"])
    ec = Counter(deck["extra"])
    t_envm, _ = _t(lambda: BM.env_metrics(mc, table, ("yaosheng", "zhanji")))
    t_eval, _ = _t(lambda: DE.eval_deck(mc, ec, table=table,
                                        envs=("yaosheng", "zhanji"),
                                        include_r256=False))
    # public state dedup along route windows
    sigs = []
    for w in route["windows"]:
        sigs.append(json.dumps(w.get("public") or {}, sort_keys=True))
    # search budget/truncation sensitivity over 2 samples
    steps = []
    for sm in samples[:2]:
        sp = OS.spec_for(sm, hand, U.our_deck(), U.our_extra(env))
        for ms in (150, 350):
            t0 = time.perf_counter()
            r = RT.drive_route(sp, watch_cids=[14558127],
                               record_all_windows=False,
                               collect_actions=True, max_steps=ms)
            steps.append({"seed": sm["seed"], "max_steps": ms,
                          "truncated": r["truncated"],
                          "steps": r["steps"],
                          "final_field": r["final_public"]["opp_mzone"],
                          "elapsed_s": round(time.perf_counter() - t0, 4)})
    builds = {}
    for f in sorted((P.OUT / "builds").glob("*.json")) if (P.OUT / "builds").exists() else []:
        try:
            doc = P.read_json(f)
            if doc.get("schema") == "r258_build_v1":
                builds[doc.get("name")] = {
                    "elapsed_s": doc.get("elapsed_s"),
                    "n_evaluated": doc.get("n_evaluated"),
                    "n_lookups": doc.get("n_lookups"),
                    "n_capped": doc.get("n_capped")}
        except Exception:
            pass
    return {
        "schema": "r258_perf_v1", "env": env,
        "expansion_quiet_s": t_exp,
        "expansion_quiet_steps": route_quiet["steps"],
        "window_enumeration_s": t_win,
        "window_enumeration_windows": route["window_count"],
        "windows_per_expansion": (route["window_count"] /
                                  max(1, route_quiet["steps"])),
        "one_branch_s": branch_elapsed, "one_branch_ok": branch_ok,
        "joint_branch_s": joint_elapsed, "joint_branch_ok": joint_ok,
        "branch_peak_bytes": peak_branch,
        "versions_cache_s": t_cache1,
        "env_probe_cache_hit_s": t_cache2,
        "env_metrics_two_env_s": t_envm,
        "deck_eval_two_env_s": t_eval,
        "state_dedup": {
            "window_public_states": len(sigs),
            "unique_public_states": len(set(sigs)),
            "duplicate_ratio": (1 - len(set(sigs)) / len(sigs)) if sigs else 0.0,
            "note": "public route-window states, not solver search nodes"},
        "search_budget_sensitivity": steps,
        "builds": builds,
    }
