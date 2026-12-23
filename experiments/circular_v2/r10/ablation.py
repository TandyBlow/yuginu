"""Tactic DB ablation: route variants, re-optimization, independent re-eval."""
import json
import multiprocessing as mp
import os
import random
import time
from pathlib import Path

from collections import Counter

from ..r9 import deck_config, library as r9_library
from . import deck_constraints, loader, metrics, optimizer_r10, routes as R

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "ablation"
YUSHEN = {97556336, 10266279, 70488851, 25661743}
STARTERS = [13597785, 59581480, 56651978, 64491754, 85976588,
            97556336, 25661743, 10266279, 70488851]
SEEDS = (101, 202)


def _key(r):
    return R.route_signature(r)


def route_class(r):
    req = set(int(k) for k in (r.get("hand_min") or {}))
    req |= set(int(k) for k in (r.get("deck_min") or {}))
    req |= set(int(k) for k in (r.get("extra_min") or {}))
    actual = {int(g.get("actual_code")) for g in (r.get("generic") or [])
              if g.get("actual_code")}
    return "yushen" if (req | actual) & YUSHEN else "yaosheng"


def _source_goals(r):
    return {s.get("goal_name") for s in r.get("sources", ())
            if s.get("goal_name")}


def _independent_delete(routes, frac, seed):
    n = int(len(routes) * frac)
    rng = random.Random(seed)
    drop = set(rng.sample(range(len(routes)), n))
    return [r for i, r in enumerate(routes) if i not in drop], n


def _trace_delete(routes, frac, seed):
    traces = []
    for r in routes:
        traces.extend(r.get("tactic_ids") or [r.get("tactic_id")])
    traces = sorted(set(traces))
    n = int(len(traces) * frac)
    rng = random.Random(seed)
    drop = set(rng.sample(traces, n))
    kept = [r for r in routes
            if not all(t in drop for t in
                       (r.get("tactic_ids") or [r.get("tactic_id")]))]
    return kept, n


def build_variants(wE):
    fullE = R.routes_for_goal(wE["routes"], wE["goals"]["full"],
                              extra_codes=wE["extra"])
    variants = {}
    rb, _spec, _facts = r9_library.routes_from_matrix()
    variants["A_r9_original"] = list(rb.get("full", ()))
    wB = loader.load_world(apply_semantics=True, include_r10=False)
    variants["B_corrected_probability"] = R.routes_for_goal(
        wB["routes"], wB["goals"]["full"], extra_codes=wB["extra"])
    variants["C_yaosheng_only"] = [r for r in fullE
                                   if route_class(r) == "yaosheng"]
    variants["D_yushen_involving"] = [r for r in fullE
                                      if route_class(r) == "yushen"]
    variants["E_all_discovered"] = fullE
    for frac in (0.1, 0.2, 0.5):
        label = int(round(frac * 100))
        for seed in SEEDS:
            kept, nd = _independent_delete(fullE, frac, seed)
            variants[f"F{label}_indep_s{seed}"] = kept
            kept_t, nt = _trace_delete(fullE, frac, seed)
            variants[f"T{label}_trace_s{seed}"] = kept_t
    for st in STARTERS:
        variants[f"I_delete_starter_{st}"] = [
            r for r in fullE
            if int(st) not in (r.get("hand_min") or {})]
    for g in ("full", "full_normal", "user_end", "hana"):
        variants[f"J_delete_goal_{g}"] = [
            r for r in fullE if g not in _source_goals(r)]
    return variants, fullE


def _deck_hash(deck):
    return "".join(f"{int(c)}:{int(v)};" for c, v in sorted(deck.items()))


def optimize_variant(routes, dc, orig_vc, max_evals=240, max_rounds=8):
    if not routes:
        return {"routes": 0, "no_routes": True, "deck_counts": None}
    fn = optimizer_r10.coverage_score_fn(routes)
    res = optimizer_r10.optimize_hill_climb(
        routes, dc, start_vc=orig_vc, score_fn=fn,
        max_evals=max_evals, max_rounds=max_rounds)
    res["routes"] = len(routes)
    res["mode"] = "hill_climb_from_original"
    return res


def _opt_task(args):
    name, routes, part, orig_vc, max_evals, max_rounds = args
    dc = deck_constraints.DeckConstraints.from_partition(part)
    return name, optimize_variant(routes, dc, orig_vc,
                                  max_evals=max_evals,
                                  max_rounds=max_rounds)


def run(out_dir=None, max_evals=240, max_rounds=8, processes=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    wE = loader.load_world(apply_semantics=True, include_r10=True)
    part = deck_config.partition()
    decks = loader.r9_decks()
    variants, fullE = build_variants(wE)
    ev_full = metrics.MetricEvaluator(wE, extra_codes=wE["extra"])
    ev_orig = metrics.MetricEvaluator(wE, extra_codes=wE["original_extra"])
    tasks = [(name, routes, part, part["original_variable_counts"],
              max_evals, max_rounds) for name, routes in variants.items()]
    procs = processes or min(8, os.cpu_count() or 4)
    task_t = time.perf_counter()
    with mp.get_context("spawn").Pool(procs) as pool:
        opt_results = dict(pool.map(_opt_task, tasks))
    opt_sec = round(time.perf_counter() - task_t, 3)
    results = {}
    for name, routes in variants.items():
        t1 = time.perf_counter()
        opt = opt_results[name]
        rec = {"routes": len(routes),
               "no_routes": opt.get("no_routes", False),
               "elapsed_sec": round(time.perf_counter() - t1, 3),
               "evals": opt.get("evals"), "rounds": len(opt.get("rounds", ())),
               "objective_percent": (opt.get("score") or {}).get("percent")}
        if opt.get("deck_counts"):
            deck = {int(k): int(v) for k, v in opt["deck_counts"].items()}
            m = ev_full.compact(deck, include_hand_loss=True, ks=(1,))
            rec["variable_counts"] = opt["variable_counts"]
            rec["deck_hash"] = _deck_hash(deck)
            rec["main_counts"] = {str(k): int(v) for k, v in sorted(deck.items())}
            rec["metrics"] = m
            rec["distance_to_r9"] = sum(abs(deck.get(c, 0) - decks[
                "program_r9"].get(c, 0)) for c in set(deck) | set(
                    decks["program_r9"])) / 2.0
            rec["distance_to_original"] = sum(abs(deck.get(c, 0) - decks[
                "original"].get(c, 0)) for c in set(deck) | set(
                    decks["original"])) / 2.0
            rec["copy_diff_vs_r9"] = {
                str(c): int(deck.get(c, 0) - decks["program_r9"].get(c, 0))
                for c in sorted(set(deck) | set(decks["program_r9"]))
                if deck.get(c, 0) != decks["program_r9"].get(c, 0)}
        results[name] = rec
    baseline = {
        "program_r9": {
            "metrics": ev_full.compact(decks["program_r9"],
                                       include_hand_loss=True, ks=(1,)),
            "deck_hash": _deck_hash(decks["program_r9"])},
        "original": {
            "metrics": ev_orig.compact(decks["original"],
                                       include_hand_loss=True, ks=(1,)),
            "deck_hash": _deck_hash(decks["original"])},
    }
    out = {"schema": "r10_ablation_v1",
           "full_routes_E": len(fullE),
           "seeds": list(SEEDS),
           "max_evals": max_evals, "max_rounds": max_rounds,
           "processes": procs, "opt_sec": opt_sec,
           "baseline": baseline, "variants": results,
           "elapsed_sec": round(time.perf_counter() - t0, 3)}
    path = out_dir / "ablation.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "elapsed": r["elapsed_sec"],
                      "variants": len(r["variants"])}))
