"""P12 performance and engineering measurements."""
import os
import time
from collections import Counter

from . import build_core as BC, deck_verify as DV, handeval as HE
from . import mixed_pools as MP, paths as P, poolindex as PI, semcache as SC
from . import tactic_discover as TD, universe as UN
from experiments.circular_v2.r256 import planner_fix as PL


def _pool_file_bytes(name):
    p = P.CACHE / ("sem_%s.json" % name)
    return p.stat().st_size if p.exists() else 0


def run_all(seed=259, pool="mixed_100"):
    t0 = time.perf_counter()
    P.ensure(P.PERF)
    out = {"pool_index": {}, "discovery": {}, "depth": {}, "budget": {},
           "order": {}, "determinism": {}, "deck": {}, "multiprocess": {}}
    # index load time + cache disk/memory-ish sizes
    for name in ("mixed_50", "mixed_100", "mixed_200", "mixed_500",
                 "mixed_1000"):
        t = time.perf_counter()
        d = MP.load_pool(name)
        idx = PI.PoolIndex(name, d["main_cids"], d["extra_cids"])
        out["pool_index"][name] = {
            "load_s": round(time.perf_counter() - t, 2),
            "n_cards": len(idx.cids),
            "sem_cache_bytes": _pool_file_bytes(name)}
    for row in (P.read_json(P.OUT / "experiments" / "exp_b_mixed.json")
                .get("rows") or []):
        st = row.get("discovery") or {}
        disc = st.get("discover") or {}
        el = disc.get("elapsed_s") or row.get("elapsed_s") or 1
        out["discovery"][row["pool"]] = {
            "elapsed_s": row.get("elapsed_s"),
            "n_verified": row.get("n_tactics"),
            "n_tried": disc.get("n_tried"),
            "n_failed": row.get("n_failed"),
            "plans_checked": disc.get("plans_checked"),
            "engine_verifications_per_s": round(
                (disc.get("n_tried") or 0) / max(0.01, float(el)), 2),
            "first_verified_proxy_s": round(
                float(el) / max(1, row.get("n_tactics") or 1), 2)}
    idx = BC.load_index(pool)
    # depth growth on first starter
    starts = UN.starter_candidates(idx, limit=4)
    st = starts[0][0] if starts else idx.main[0]
    uni, uinfo = UN.build_universe(idx, st, max_size=48)
    from . import poolpatch as PP
    PP.patch_support(idx)
    PP.patch_planner_limits(target_cap=24)
    for depth in (1, 2, 3, 4):
        t = time.perf_counter()
        r = PL.plan_from_start([int(st)], uni, {
            "max_depth": depth, "max_states": 160, "max_plans": 10,
            "target_cap": 24, "allow_normal": True, "cost_cap": 3})
        out["depth"][str(depth)] = {
            "starter": int(st), "plans": len(r.get("plans") or []),
            "expanded": r.get("expanded"), "s": round(time.perf_counter() - t, 2),
            "result_keys": sorted(k for k in r if k != "plans")}
    # budget sensitivity
    for mv in (4, 12, 24):
        t = time.perf_counter()
        r = TD.discover(idx, max_starts=16, max_plans=6, max_verify=mv,
                        time_limit=60, seed=seed)
        out["budget"][str(mv)] = {
            "n_verified": len(r["verified"]),
            "n_failed": len(r["failed"]),
            "n_candidates": r["stats"].get("n_candidates"),
            "s": round(time.perf_counter() - t, 2)}
    # order sensitivity
    base = TD.discover(idx, max_starts=16, max_plans=6, max_verify=12,
                       time_limit=60, seed=seed)
    all_starts = [x[0] for x in UN.starter_candidates(idx, limit=16)]
    rev = TD.discover(idx, starts=list(reversed(all_starts)),
                      max_starts=16, max_plans=6, max_verify=12,
                      time_limit=60, seed=seed)
    ids_a = {t["id"] for t in base["verified"]}
    ids_b = {t["id"] for t in rev["verified"]}
    out["order"] = {"n_base": len(ids_a), "n_reversed": len(ids_b),
                    "overlap": len(ids_a & ids_b),
                    "jaccard": round(len(ids_a & ids_b) / max(1, len(ids_a |
                                                                    ids_b)), 3)}
    # determinism: repeat
    rep = TD.discover(idx, max_starts=16, max_plans=6, max_verify=12,
                      time_limit=60, seed=seed)
    out["determinism"] = {
        "same_ids": sorted(t["id"] for t in base["verified"]) ==
        sorted(t["id"] for t in rep["verified"]),
        "reversed_same": bool(ids_a) and ids_a == ids_b}
    # deck build time + natural hand acceptance time
    t = time.perf_counter()
    rec = BC.build_deck(idx, base["verified"], "perf_deck", variant="primary",
                        seed=seed, verify_lines=False, n_hands=200,
                        write=False)
    out["deck"]["build_no_verify_s"] = round(time.perf_counter() - t, 2)
    if rec.get("ok"):
        t = time.perf_counter()
        HE.exact_metrics(Counter({int(k): int(v) for k, v in
                                  rec["main_counts"].items()}),
                         Counter({int(k): int(v) for k, v in
                                  rec["extra_counts"].items()}),
                         base["verified"], index=idx)
        out["deck"]["exact_metrics_s"] = round(time.perf_counter() - t, 3)
        t = time.perf_counter()
        DV.classify_hands(rec["deck"]["main"], base["verified"], index=idx,
                          n_hands=200, seed=seed, verified_ids=(), failed_ids=())
        out["deck"]["natural_200_classify_s"] = round(
            time.perf_counter() - t, 3)
    # multiprocess speedup on semantic extraction subset
    allpool = BC.load_index("all")
    sample = allpool.main[:120]
    t = time.perf_counter()
    SC.ensure("_perf_serial", sample, force=True, workers=1)
    s1 = time.perf_counter() - t
    t = time.perf_counter()
    SC.ensure("_perf_par", sample, force=True, workers=8)
    sp = time.perf_counter() - t
    out["multiprocess"] = {"n_cards": len(sample), "serial_s": round(s1, 2),
                           "parallel8_s": round(sp, 2),
                           "speedup": round(s1 / max(0.01, sp), 2),
                           "cpu_count": os.cpu_count()}
    out["elapsed_s"] = round(time.perf_counter() - t0, 2)
    P.write_json(P.PERF / "perf.json", out)
    print("PERF elapsed=%.1fs depth4=%s budget=%s order_jacc=%.2f mp=%.2fx" % (
        out["elapsed_s"], out["depth"].get("4", {}).get("plans"),
        {k: v["n_verified"] for k, v in out["budget"].items()},
        out["order"]["jaccard"], out["multiprocess"]["speedup"]), flush=True)
    return out
