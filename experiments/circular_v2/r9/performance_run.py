"""Performance, determinism, brute-force cross-check, and one update loop."""
import json
import math
import time
import tracemalloc
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from . import deck_config, library, optimizer, probability, specs

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "performance"


def _timeit(fn, n=1):
    t0 = time.perf_counter()
    out = None
    for _ in range(n):
        out = fn()
    return out, (time.perf_counter() - t0) / n


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = Path(__file__).resolve().parent.parent / "r9_results"
    opt = json.loads((base / "deck_optimization" / "optimization.json")
                     .read_text(encoding="utf-8"))
    val = json.loads((base / "validation" / "validation.json")
                     .read_text(encoding="utf-8"))
    cmp_ = json.loads((base / "comparison" / "comparison.json")
                      .read_text(encoding="utf-8"))
    matrix = json.loads((base / "r9_starters" / "matrix.json")
                        .read_text(encoding="utf-8"))
    rb, _, _ = library.routes_from_matrix()
    prog = {int(k): int(v) for k, v in opt["program_deck_counts"].items()}
    extra = [int(x) for x in opt["extra_deck"]]
    route_sets = {"full": rb["full"], "pair": rb["pair"]}

    # Semantic extraction timing/memory for the program deck scope.
    tracemalloc.start()
    t0 = time.perf_counter()
    src = SemanticSource("raw_lua_only")
    spec = specs.opening_from_counts(prog, extra, 2000)
    facts = src.load_all(core.semantic_scope(spec))
    extract_wall = time.perf_counter() - t0
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    src.close()
    single, single_t = _timeit(
        lambda: probability.coverage([rb["full"][0]], prog), n=200)
    union, union_t = _timeit(
        lambda: probability.coverage(rb["full"], prog), n=50)
    # Brute force cross-check: synthetic deck union + program single route GF.
    synth = {1: 3, 2: 2, 3: 35}
    sroutes = [
        {"hand_min": {1: 1}, "deck_min": {2: 1}, "generic": []},
        {"hand_min": {2: 1}, "deck_min": {}, "generic": []},
    ]
    synth_bf = probability.brute_force_coverage(sroutes, synth)
    synth_alg = probability.coverage(sroutes, synth)
    prog_bf = probability.brute_force_coverage([rb["full"][0]], prog)
    prog_gf = probability.coverage([rb["full"][0]], prog)
    # Determinism: repeated result identical.
    det = probability.coverage(rb["full"], prog) == union
    # Iteration: add replan-discovered dependency and re-run local search.
    dep_path = base / "validation" / "new_dependency.json"
    new_route = None
    if dep_path.exists():
        dep = json.loads(dep_path.read_text(encoding="utf-8"))
        new_route = dep["route"]
    aug_routes = list(rb["full"])
    if new_route is not None:
        aug_routes.append(new_route)
    aug_cov = probability.coverage(aug_routes, prog)
    part = deck_config.partition()
    t_hc0 = time.perf_counter()
    hc = optimizer.hill_climb(
        aug_routes, part, {int(k): int(v) for k, v in
                           opt["program_variable_counts"].items()},
        max_evals=300)
    hc_sec = time.perf_counter() - t_hc0
    perf = {
        "schema": "r9_performance_v1",
        "semantic_extract_wall_sec": round(extract_wall, 4),
        "semantic_extract_tracemalloc_peak_kb": round(peak / 1024.0, 1),
        "semantic_cards_extracted": len(facts),
        "single_tactic_probability_sec": round(single_t, 6),
        "whole_deck_probability_sec": round(union_t, 6),
        "single_tactic_result": single,
        "whole_deck_result": union,
        "deterministic_repeat_equal": det,
        "brute_force_crosscheck": {
            "synthetic_bf": synth_bf, "synthetic_alg": synth_alg,
            "synthetic_match": tuple(synth_bf) == (
                synth_alg["numerator"], synth_alg["denominator"]),
            "program_single_route_bf": prog_bf,
            "program_single_route_gf": (prog_gf["numerator"],
                                        prog_gf["denominator"]),
            "program_single_route_match": tuple(prog_bf) == (
                prog_gf["numerator"], prog_gf["denominator"]),
        },
        "optimizer": {
            "single_route_candidates": opt["experiment_a_single_tactic"]["candidate_count"],
            "single_route_sec": opt["experiment_a_single_tactic"]["elapsed_sec_total"],
            "single_route_cache": opt["experiment_a_single_tactic"]["cache"],
            "union_subset_candidates": opt["experiment_b_union_subset"]["candidate_count"],
            "union_subset_sec": opt["experiment_b_union_subset"]["elapsed_sec_total"],
            "union_subset_cache": opt["experiment_b_union_subset"]["cache"],
            "hill_climb_evals": [opt["experiment_c_hill_climb"]["from_subset"]["evals"],
                                 opt["experiment_c_hill_climb"]["from_original"]["evals"]],
            "hill_climb_sec": [opt["experiment_c_hill_climb"]["from_subset"]["elapsed_sec_total"],
                               opt["experiment_c_hill_climb"]["from_original"]["elapsed_sec_total"]],
        },
        "discovery": {
            "starter_matrix_rows": len(matrix["rows"]) + len(matrix["natural_rows"]),
            "starter_matrix_verified": sum(
                1 for r in matrix["rows"] + matrix["natural_rows"]
                if r.get("status") == "engine_verified"),
            "starter_matrix_elapsed_sec": matrix["elapsed_sec"],
        },
        "engine_verifications": {
            "validation_program": val["program"]["outcomes"],
            "validation_original": val["original"]["outcomes"],
            "comparison_program": cmp_["decks"]["program"]["engine"]["outcomes"],
            "comparison_original": cmp_["decks"]["original"]["engine"]["outcomes"],
        },
        "iteration_update": {
            "new_route": new_route is not None,
            "coverage_before_percent": union["percent"],
            "coverage_after_percent": aug_cov["percent"],
            "hill_climb_evals": hc["evals"],
            "hill_climb_sec": round(hc_sec, 4),
            "hill_climb_best_percent": hc["coverage"]["percent"],
            "converged_same_deck": hc["variable_counts"] == {
                int(k): int(v) for k, v in
                opt["program_variable_counts"].items()},
        },
        "total_recorded_sec": {
            "starter_matrix": matrix["elapsed_sec"],
            "optimization": opt["elapsed_sec"],
            "validation": val["elapsed_sec"],
            "comparison": cmp_["elapsed_sec"],
        },
        "sampling_design": {
            "validation_seeds": val["seeds"],
            "comparison_seeds": cmp_["seeds"],
            "program_engine_rate": val["program"]["engine_verified_rate"],
            "program_engine_ci95": val["program"]["engine_verified_ci95"],
            "original_engine_rate": val["original"]["engine_verified_rate"],
            "original_engine_ci95": val["original"]["engine_verified_ci95"],
        },
    }
    path = out_dir / "performance.json"
    path.write_text(json.dumps(perf, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return perf, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p), "union_ms": round(
        res["whole_deck_probability_sec"] * 1000, 2),
        "bf_match": res["brute_force_crosscheck"]["program_single_route_match"],
        "iteration": res["iteration_update"]}))
