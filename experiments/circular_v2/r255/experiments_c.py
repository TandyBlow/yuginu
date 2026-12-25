"""Experiment C: corrected frozen-pool discovery, modes and provenance."""
import time

from .experiments_c_parts import (OUT, P, _rss_kb, cache_stats,
                                  classify_tactics, cover_pool,
                                  mode_a_replay, provenance, run_pools)
from experiments.circular_v2.r255 import freeze as FZ, negative_controls as NC


def _plans_key(c):
    p = c["plan"]
    return (c["pool"], tuple(sorted(c["cards"])),
            tuple((s.get("op"), s.get("card"), s.get("effect"),
                   tuple(s.get("search") or ()),
                   tuple(s.get("targets") or ())) for s in p.get("steps") or ()),
            tuple(c.get("payoffs") or ()))


def _summary(classes, prov, neg, mode_a, perf, pools):
    comp = [c for c in classes if c["complete_tactic"]]
    uniq_map = {}
    for c in classes:
        uniq_map.setdefault(_plans_key(c), c)
    uniq = list(uniq_map.values())
    comp_u = [c for c in uniq if c["complete_tactic"]]

    def counts(rows):
        return {
            "C1_2card": len([c for c in rows if c["n_cards"] == 2]),
            "C2_3card_chain": len([c for c in rows if c["n_cards"] == 3]),
            "C3_4plus_multi_resource": len([c for c in rows if c["n_cards"] >= 4]),
            "C4_cross_series": len([c for c in rows if c["cross_series"]]),
            "C5_resource_cross_use": len([c for c in rows if c["resource_cross_use"]]),
            "C6_not_in_r254_verified": len(rows),
            "complete_tactics": len(rows),
            "multi_step_plans": len([c for c in rows if c.get("multi_step")]),
            "family": dict(__import__("collections").Counter(
                c.get("family") for c in rows)),
        }
    return {
        "schema": "r255_exp_c_v1",
        "provenance": prov, "mode_a": mode_a, "negative_controls": neg,
        "pools": {str(k): {kk: v.get(kk) for kk in (
            "pool_size", "candidate_total", "raw_candidate_total",
            "raw_builder_counts", "total", "by_source", "legacy_r254",
            "attempted_candidates", "engine_budget", "counterfactual_budget",
            "timing_sec", "sampling", "regenerated")}
            for k, v in pools.items()},
        "verified_tactics": classes,
        "classification": dict(
            counts(comp),
            by_pool={str(k): len([c for c in comp if c["pool"] == k])
                     for k in (50, 100, 200)},
            independent_or_incomplete=len(classes) - len(comp),
            unique_verification_events=len(uniq),
            duplicate_events=len(classes) - len(uniq),
            unique=counts(comp_u),
            unique_by_pool={str(k): len([c for c in comp_u if c["pool"] == k])
                            for k in (50, 100, 200)}),
        "mode_c_search_payoff": [
            {"pool": c["pool"], "cards": c["cards"], "names": c["names"],
             "steps": OUT.plan_lines(c["plan"]), "payoffs": c["payoffs"]}
            for c in comp_u if "search" in (c["payoffs"] or ())],
        "mode_d_unguided_verified": [c["cards"] for c in comp_u],
        "performance": perf,
    }


def run_c(opts=None):
    t0 = time.time()
    prov = provenance()
    P.write_json(P.OUT / "pool_provenance.json", prov)
    neg = NC.run_all_negatives()
    P.write_json(P.OUT / "negative_controls.json", neg)
    mode_a = mode_a_replay()
    P.write_json(P.OUT / "mode_a_known_replay.json", mode_a)
    pools = run_pools((opts or {}).get("pools"))
    classes = []
    for k in ("50", "100", "200"):
        classes.extend(classify_tactics(pools[k]))
    perf = {"total_sec": round(time.time() - t0, 2), "rss_kb": _rss_kb(),
            "cache_stats": cache_stats()}
    summary = _summary(classes, prov, neg, mode_a, perf, pools)
    P.write_json(P.OUT / "experiment_c.json", summary)
    return summary


def reclassify_existing():
    old = P.read_json(P.OUT / "experiment_c.json")
    pools = {k: P.read_json(P.OUT / ("pool_validation_%s.json" % k))
             for k in ("50", "100", "200")}
    classes = []
    for k in ("50", "100", "200"):
        classes.extend(classify_tactics(pools[k]))
    summary = _summary(classes, old.get("provenance"),
                       old.get("negative_controls"), old.get("mode_a"),
                       old.get("performance"), pools)
    P.write_json(P.OUT / "experiment_c.json", summary)
    return summary
