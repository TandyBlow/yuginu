"""Section 4: strategy comparison, budget curves, route transfer/caching."""
from ..r4.config import SearchConfig
from ..r4.coverage import summarize_terminals
from ..r4.reuse import OpeningCache
from ..r4.search import run_search
from .criteria import classify_search, criteria_of
from .hybrid import hybrid_search, migrate_template


def _first_time(terms, crit):
    times = [t.get("_global_time", t.get("time_sec")) for t in terms
             if criteria_of(t.get("features")).get(crit) and
             t.get("_global_time", t.get("time_sec")) is not None]
    return min(times) if times else None


def row_from_raw(raw, algorithm):
    stats = raw.get("stats", {})
    terms = raw.get("terminals", ())
    cov = summarize_terminals(terms, stats)
    status = classify_search(stats, terms)
    hashes = {t.get("state_hash") for t in terms if t.get("state_hash")}
    routes = {t.get("prefix_sha256") for t in terms if t.get("prefix_sha256")}
    return {
        "algorithm": algorithm,
        "nodes": stats.get("nodes_explored"),
        "decisions": stats.get("decisions"),
        "elapsed_sec": stats.get("elapsed_sec"),
        "status": status,
        "budget": sorted(stats.get("budget", ())),
        "terminals": len(terms),
        "distinct_route_prefixes": len(routes),
        "distinct_terminal_states": len(hashes),
        "distinct_visible_boards": cov.get("distinct_visible_boards"),
        "distinct_effect_sets": cov.get("distinct_effect_sets"),
        "distinct_continuation_sets": cov.get("distinct_continuation_sets"),
        "distinct_summon_results": cov.get("distinct_summon_results"),
        "distinct_card_combinations": cov.get("distinct_card_combinations"),
        "first_extension_sec": _first_time(terms, "extension"),
        "first_resource_extension_sec": _first_time(terms, "resource_extension"),
        "first_board_sec": _first_time(terms, "board"),
        "first_terminal_sec": _first_time(terms, "touch"),
        "criteria_counts": {
            k: sum(1 for t in terms if criteria_of(t.get("features")).get(k))
            for k in ("touch", "extension", "resource_extension", "board")},
    }


def bench_algorithms(spec, root, corpus, cfg, algorithms=("dfs", "bfs", "fair",
                                                          "novelty", "hybrid"),
                     node_budget=120, time_budget=8.0):
    out = {}
    for alg in algorithms:
        if alg == "hybrid":
            res = hybrid_search(
                spec, cfg.with_overrides(node_budget=node_budget,
                                         time_budget=time_budget),
                root=root, corpus=corpus)
            raw = {"stats": {**res["stats"],
                             "nodes_explored": res["stats"].get("nodes_explored")},
                   "terminals": res.get("terminals", ())}
            row = row_from_raw(raw, alg)
            row["components"] = res.get("components")
        else:
            sub = cfg.with_overrides(search_algorithm=alg,
                                     node_budget=node_budget,
                                     time_budget=time_budget)
            res = run_search(spec, sub, root=root, corpus=corpus)
            row = row_from_raw(res["result"], alg)
        out[alg] = row
    return out


def budget_curve(spec, root, corpus, cfg, budgets=(25, 50, 100),
                 algorithms=("dfs", "hybrid"), time_budget=30.0):
    rows = []
    for b in budgets:
        res = bench_algorithms(spec, root, corpus, cfg,
                               algorithms=algorithms, node_budget=b,
                               time_budget=time_budget)
        for alg, row in res.items():
            rows.append({"node_budget": b, **row})
    return rows


def transfer_study(source_prefixes, target_specs, cfg, root, corpus,
                   replan_nodes=6, time_budget=6.0):
    rows = []
    for si, prefix in enumerate(source_prefixes):
        res = migrate_template(prefix, target_specs, cfg, root=root,
                               corpus=corpus, replan_nodes=replan_nodes,
                               time_budget=time_budget)
        rows.append({"source_index": si, "template": res["template"],
                     "targets": res["targets"]})
    total = sum(len(r["targets"]) for r in rows)
    ok = sum(1 for r in rows for t in r["targets"] if t["ok"])
    new_ext = sum(1 for r in rows for t in r["targets"]
                  if t["ok"] and t.get("incremental", {}).get(
                      "extension_terminals", 0) > 0)
    return {"rows": rows, "attempts": total, "replay_ok": ok,
            "replay_rate": ok / total if total else None,
            "incremental_extension_targets": new_ext}


def cache_check(spec_a, spec_b, cfg):
    cache = OpeningCache()
    ka = OpeningCache.key(spec_a, cfg)
    kb = OpeningCache.key(spec_b, cfg)
    cache.put(ka, {"ok": True})
    hit = cache.get(ka) is not None
    miss = cache.get(kb) is None
    return {"same_spec_key_equal": ka == ka, "different_hand_key_differs":
            ka != kb, "hit_after_put": hit, "miss_other": miss,
            "hits": cache.hits, "misses": cache.misses}
