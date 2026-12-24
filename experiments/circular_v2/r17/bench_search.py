"""Search-level benchmarks and R16 integration matrix."""
import time

from script_model.engine.corpus import Corpus
from ..r16.lethal import search_spec
from .bench_util import ms, summary


def search_once(corpus, sc, name, budget=200, backend="arena", algo="opt",
                opponent_mode="policy", interference_budget=None,
                time_limit=None, information_mode="perfect_info"):
    entry = sc[name]
    return search_spec(
        entry["spec"], prefix=entry["prefix"], player=1,
        search_budget=budget, backend=backend, algo=algo, corpus=corpus,
        information_mode=information_mode, max_prompts=300,
        opponent_mode=opponent_mode, interference_budget=interference_budget,
        time_limit=time_limit)


def _route_labels(r):
    route = r.get("route") or []
    return [e.get("label") for e in route]


def search_matrix(corpus, sc, name, budget, reps, opponent_mode="policy",
                  interference_budget=None):
    configs = {"A_replay_baseline": ("replay", "baseline"),
               "B_arena_baseline": ("arena", "baseline"),
               "C_replay_opt": ("replay", "opt"),
               "D_arena_opt": ("arena", "opt")}
    out = {"scenario": name, "budget": budget, "reps": reps,
           "opponent_mode": opponent_mode,
           "interference_budget": interference_budget, "configs": {}}
    routes = {}
    for label, (backend, algo) in configs.items():
        times, rows = [], []
        for _ in range(reps):
            t = time.perf_counter()
            r = search_once(corpus, sc, name, budget, backend, algo,
                            opponent_mode=opponent_mode,
                            interference_budget=interference_budget)
            dt = time.perf_counter() - t
            times.append(dt)
            rows.append({
                "status": r["status"],
                "expansions": r["search"]["decision_expansions"],
                "steps": r["search"]["engine_steps"],
                "route_len": len(r.get("route") or []),
                "route_labels": _route_labels(r),
                "error": (r.get("conditions") or {}).get("error"),
                "report_elapsed_sec": r["search"]["elapsed_sec"]})
        last = rows[-1]
        best = min(times)
        row = {
            "backend": backend, "algo": algo,
            "elapsed_sec": {k: (round(v, 5) if isinstance(v, float) else v)
                            for k, v in summary(times).items()},
            "median_sec": round(statistics_median(times), 5),
            "status": last["status"],
            "expansions": last["expansions"],
            "steps": last["steps"],
            "route_len": last["route_len"],
            "error": last["error"],
            "nodes_per_s": round(last["expansions"] / best, 2) if best else None,
            "prompts_per_s": round(last["steps"] / best, 2) if best else None,
            "first_victory_sec": (round(best, 5)
                                  if last["status"] == "RAW_FOUND" else None),
        }
        out["configs"][label] = row
        routes[label] = last["route_labels"]
    base = routes.get("A_replay_baseline")
    out["route_consistent"] = all(v == base for v in routes.values())
    out["route_diff"] = {k: v for k, v in routes.items() if v != base}
    return out


def statistics_median(vals):
    import statistics
    return statistics.median(vals)


def fresh_reference(sc):
    out = {}
    for name, budget in (("three_be", 200), ("two_be", 60)):
        c = Corpus()
        try:
            t = time.perf_counter()
            r = search_once(c, sc, name, budget, "replay", "baseline")
            out[name + "_one_shared_corpus"] = {
                "status": r["status"],
                "expansions": r["search"]["decision_expansions"],
                "steps": r["search"]["engine_steps"],
                "elapsed_sec": round(time.perf_counter() - t, 5)}
        finally:
            c.close()
        t = time.perf_counter()
        r = search_once(None, sc, name, budget, "replay", "baseline")
        out[name + "_no_shared_corpus"] = {
            "status": r["status"],
            "expansions": r["search"]["decision_expansions"],
            "steps": r["search"]["engine_steps"],
            "elapsed_sec": round(time.perf_counter() - t, 5)}
    out["r16_report_reference_sec"] = {
        "three_be": 0.2908, "two_be": 4.7061}
    return out


def real40_search(corpus, sc, reps=3):
    out = {}
    for name in ("real_40_zhanji", "real_40_yaosheng"):
        out[name] = {"prefix_status": sc[name].get("adv_status"),
                     "prefix_len": len(sc[name]["prefix"]),
                     "runs": {}}
        for label, backend, algo in (
            ("arena_baseline", "arena", "baseline"),
            ("arena_opt", "arena", "opt"),
            ("replay_baseline", "replay", "baseline"),
            ("replay_opt", "replay", "opt"),
        ):
            n = reps if backend == "arena" else 1
            times = []
            last = None
            for _ in range(n):
                t = time.perf_counter()
                last = search_once(corpus, sc, name, 60, backend, algo)
                times.append(time.perf_counter() - t)
            out[name]["runs"][label] = {
                "status": last["status"],
                "expansions": last["search"]["decision_expansions"],
                "steps": last["search"]["engine_steps"],
                "elapsed_sec": {k: (round(v, 5) if isinstance(v, float) else v)
                                for k, v in summary(times).items()},
                "error": (last.get("conditions") or {}).get("error")}
    return out


def interference_search(corpus, sc, reps=2):
    out = {}
    for label, backend, algo in (
        ("A_replay_baseline", "replay", "baseline"),
        ("B_arena_baseline", "arena", "baseline"),
        ("C_replay_opt", "replay", "opt"),
        ("D_arena_opt", "arena", "opt"),
    ):
        times = []
        last = None
        for _ in range(reps):
            t = time.perf_counter()
            last = search_once(corpus, sc, "three_be_negate", 60, backend, algo,
                               opponent_mode="universal", interference_budget=1)
            times.append(time.perf_counter() - t)
        out[label] = {"status": last["status"],
                      "expansions": last["search"]["decision_expansions"],
                      "steps": last["search"]["engine_steps"],
                      "elapsed_sec": {k: (round(v, 5) if isinstance(v, float) else v)
                                      for k, v in summary(times).items()},
                      "error": (last.get("conditions") or {}).get("error")}
    return out


def time_budget_runs(corpus, sc):
    out = {}
    for budget in (1, 5, 10, 30, 60, 300):
        r3 = search_once(corpus, sc, "three_be", 200, "arena", "opt",
                         time_limit=budget)
        row = {
            "three_be": {"status": r3["status"], "elapsed_sec": r3["search"]["elapsed_sec"],
                         "routes": 1 if r3["status"] == "RAW_FOUND" else 0}}
        if budget in (1, 5, 10):
            r40 = search_once(corpus, sc, "real_40_zhanji", 10000000,
                              "arena", "opt", time_limit=budget)
            row["real_40_zhanji"] = {
                "status": r40["status"], "elapsed_sec": r40["search"]["elapsed_sec"],
                "expansions": r40["search"]["decision_expansions"],
                "time_exhausted": (r40.get("conditions") or {}).get("time_exhausted"),
                "routes": 1 if r40["status"] == "RAW_FOUND" else 0}
        else:
            r40 = search_once(corpus, sc, "real_40_zhanji", 500,
                              "arena", "opt", time_limit=budget)
            row["real_40_zhanji"] = {
                "status": r40["status"], "elapsed_sec": r40["search"]["elapsed_sec"],
                "expansions": r40["search"]["decision_expansions"],
                "time_exhausted": (r40.get("conditions") or {}).get("time_exhausted"),
                "node_cap": 500, "routes": 1 if r40["status"] == "RAW_FOUND" else 0}
        out[str(budget)] = row
    return out
