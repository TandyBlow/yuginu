"""N/M/H: fair search benchmark, Lua V2 ablations, beam widths, info fairness."""
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from . import paths
from .search_runner import run_search

ABLATION_CASES = [
    "D1_A_zhanji_vs_yaosheng_seed7",
    "D2_B_yaosheng_vs_zhanji_seed7",
    "D3_C_r10_vs_zhanji_seed7",
    "D4_C_r10_vs_zhanji_seed30",
    "D5_D_r11_vs_yaosheng_seed14",
    "D6_D_r11_vs_yaosheng_seed51",
]
BENCH_CASES = ["D1_A_zhanji_vs_yaosheng_seed7",
               "D2_B_yaosheng_vs_zhanji_seed7"]
ABLATIONS = {
    "A_baseline_no_v2": {"algo": "H1", "use_v2": False, "ordering": "r16"},
    "B_v2_ordering_only": {"algo": "H1", "use_v2": False, "ordering": "v2"},
    "C_v2_heuristic_only": {"algo": "H1", "use_v2": True, "ordering": "r16"},
    "D_v2_heuristic_ordering": {"algo": "H1", "use_v2": True, "ordering": "v2"},
    "E_v2_plus_reverse_plan": {"algo": "H5", "use_v2": True, "ordering": "v2"},
    "F_full_v2_plan_macro": {"algo": "H6", "use_v2": True, "ordering": "v2",
                             "macro_level": "plan_guided"},
}
BEAM_WIDTHS = (4, 8, 16, 32, 64)
ALGOS = ("H0", "H1", "H2", "H3", "H4", "H5", "H6")


def _load_cases():
    q = paths.read_json(paths.OUT / "testset_queries.json")["cases"]
    return {c["case_id"]: c for c in q}


def _prepare(case, corpus):
    spec, meta = decks.build_initial_state(
        paths.GROUPS[case["group"]][0], paths.GROUPS[case["group"]][1],
        seed=case["seed"], self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    return spec, adv["prefix"]


def _run(case, cfg, budget, time_limit, corpus):
    spec, prefix = _prepare(case, corpus)
    t0 = time.perf_counter()
    rec = run_search(spec, prefix=prefix, player=1, budget=budget,
                     information_mode=cfg.get("information_mode",
                                              "public_info"),
                     use_v2=cfg.get("use_v2", True),
                     ordering=cfg.get("ordering", "v2"),
                     algo=cfg.get("algo", "H1"),
                     beam_width=cfg.get("beam_width", 8),
                     macro_level=cfg.get("macro_level", "prompt_level"),
                     dedup=cfg.get("dedup", True), por=cfg.get("por", True),
                     time_limit=time_limit, verify=cfg.get("verify", True),
                     corpus=corpus, lookahead_steps=cfg.get("lookahead_steps", 0))
    st = rec.get("stats") or {}
    return {"case_id": case["case_id"], "status": rec.get("status"),
            "found": bool(rec.get("found")),
            "verified": bool((rec.get("independent_replay") or {}).get("ok"))
            if rec.get("found") else False,
            "route_len": len(rec.get("route") or []),
            "expansions": st.get("decision_expansions"),
            "engine_steps": st.get("engine_steps"),
            "elapsed_sec": round(time.perf_counter() - t0, 3),
            "budget_exhausted": (rec.get("conditions") or {}).get(
                "budget_exhausted"),
            "width_pruned": st.get("width_pruned"),
            "dedup_pruned": st.get("dedup_pruned"),
            "por_pruned": st.get("por_pruned")}


def _summarize(rows):
    n = len(rows)
    return {"cases": n, "solved": sum(1 for r in rows if r["found"]),
            "verified": sum(1 for r in rows if r["verified"]),
            "elapsed_total": round(sum(r["elapsed_sec"] for r in rows), 2),
            "mean_expansions": round(
                sum(r["expansions"] or 0 for r in rows) / n, 1) if n else 0}


def run_ablations(case_ids=None, budget=80, time_limit=5.0):
    corpus = shared_corpus_instance()
    cmap = _load_cases()
    ids = case_ids or ABLATION_CASES
    results, rows = {}, []
    for name, cfg in ABLATIONS.items():
        rs = [_run(cmap[cid], cfg, budget, time_limit, corpus)
              for cid in ids if cid in cmap]
        results[name] = {"config": cfg, "summary": _summarize(rs),
                         "rows": rs}
        for r in rs:
            rows.append({"ablation": name, **r})
    out = {"budget": budget, "time_limit": time_limit,
           "results": results}
    paths.write_json(paths.OUT / "ablations.json", out)
    paths.write_csv(paths.OUT / "ablations.csv", rows)
    return out


def run_beam_widths(case_ids=None, budget=80, time_limit=5.0):
    corpus = shared_corpus_instance()
    cmap = _load_cases()
    ids = case_ids or BENCH_CASES
    results, rows = {}, []
    for w in BEAM_WIDTHS:
        cfg = {"algo": "H2", "beam_width": w}
        rs = [_run(cmap[cid], cfg, budget, time_limit, corpus)
              for cid in ids if cid in cmap]
        results[f"beam_{w}"] = {"config": cfg, "summary": _summarize(rs),
                                "rows": rs}
        rows += [{"beam_width": w, **r} for r in rs]
    out = {"budget": budget, "time_limit": time_limit, "results": results}
    paths.write_json(paths.OUT / "beam_widths.json", out)
    paths.write_csv(paths.OUT / "beam_widths.csv", rows)
    return out


def run_algorithm_benchmark(case_ids=None, budget=80, time_limit=5.0):
    corpus = shared_corpus_instance()
    cmap = _load_cases()
    ids = case_ids or BENCH_CASES
    results, rows = {}, []
    for algo in ALGOS:
        cfg = {"algo": algo}
        rs = [_run(cmap[cid], cfg, budget, time_limit, corpus)
              for cid in ids if cid in cmap]
        results[algo] = {"config": cfg, "summary": _summarize(rs),
                         "rows": rs}
        rows += [{"algo": algo, **r} for r in rs]
    out = {"budget": budget, "time_limit": time_limit,
           "admissible_note": "H3/H5 use non-admissible heuristic; no value "
                              "pruning; budget/width limits leave proof open",
           "results": results}
    paths.write_json(paths.OUT / "algorithm_benchmark.json", out)
    paths.write_csv(paths.OUT / "algorithm_benchmark.csv", rows)
    return out


def run_info_fairness(case_ids=None, budget=80, time_limit=5.0):
    corpus = shared_corpus_instance()
    cmap = _load_cases()
    ids = case_ids or ABLATION_CASES
    modes = {
        "A_fixed_order_existence": "full",
        "B_public_info_strategy": "public_info",
    }
    results, rows = {}, []
    for name, mode in modes.items():
        cfg = {"algo": "H1", "information_mode": mode}
        rs = [_run(cmap[cid], cfg, budget, time_limit, corpus)
              for cid in ids if cid in cmap]
        results[name] = {"info_mode": mode, "summary": _summarize(rs),
                         "rows": rs}
        rows += [{"mode": name, "info_mode": mode, **r} for r in rs]
    out = {"budget": budget, "time_limit": time_limit,
           "note": "A uses full engine state incl. fixed deck order; B hides "
                   "opponent hand/extra and own deck order",
           "results": results}
    paths.write_json(paths.OUT / "info_fairness.json", out)
    paths.write_csv(paths.OUT / "info_fairness.csv", rows)
    return out


if __name__ == "__main__":
    print(run_algorithm_benchmark())
