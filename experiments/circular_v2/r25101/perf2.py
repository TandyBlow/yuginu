"""P17: performance and correctness measurements for R25.10.1."""
import json
import time

from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r2510 import forward as FW
from experiments.circular_v2.r2510 import pool as PL
from experiments.circular_v2.r2510 import search as S


def _mem_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / (1 << 20), 1)
    except Exception:
        return None


def _load(name):
    p = P.OUT / name
    if not p.exists():
        p = P.R2510_OUT / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def run(pool=None):
    FP.patch_formal()
    pool = pool or PL.load_pool("all")
    t0 = time.time()
    fwpg = time.time()
    FW._proc_groups(pool)
    proc_groups_s = round(time.time() - fwpg, 3)
    opts = FP.formal_opts()
    t1 = time.time()
    st0 = FS.make_initial(98567237)
    moves = FM.expand_formal(st0, pool, opts)
    states = []
    for mv in moves:
        states.extend(FM.apply_move_formal(st0, pool, mv, opts))
    first_s = round(time.time() - t1, 3)
    t2 = time.time()
    for _ in range(200):
        FK.state_key(st0)
    key_ms = round((time.time() - t2) * 1000 / 200, 4)
    disc = _load("discover_98567237.json")
    r10_disc = None
    p = P.R2510_OUT / "discover_98567237.json"
    if p.exists():
        try:
            r10_disc = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            r10_disc = None
    opt = _load("optimize_r2510-2ff7ebb1cbe0.json")
    perf_r10 = _load("perf.json")
    rep = _load("reproduction.json")
    out = {
        "pool": {"main": len(pool.main), "extra": len(pool.extra),
                 "total": len(pool.cids), "proc_groups_seconds": proc_groups_s},
        "formal_first_layer": {
            "moves": len(moves), "states": len(states),
            "seconds": first_s,
            "states_per_second": round(len(states) / max(first_s, 1e-6), 1)},
        "state_key_ms": key_ms,
        "r2510_search": ({"expanded": r10_disc["stats"].get("expanded"),
                          "visited": r10_disc["stats"].get("visited"),
                          "seconds": r10_disc["stats"].get("seconds"),
                          "stop_reason": r10_disc["stats"].get("stop_reason"),
                          "n_routes": r10_disc.get("n_routes")}
                         if r10_disc else None),
        "formal_discover": ({"expanded": disc["stats"].get("expanded"),
                             "visited": disc["stats"].get("visited"),
                             "seconds": disc["stats"].get("seconds"),
                             "stop_reason": disc["stats"].get("stop_reason"),
                             "n_routes": disc.get("n_routes"),
                             "first_layer": len(disc.get("first_layer") or []),
                             "verified": len(disc.get("verified") or []),
                             "verification_failures": len(
                                 disc.get("verification_failures") or [])}
                            if disc else None),
        "route_optimizer": ({"candidates": opt.get("candidate_count"),
                             "route_successes": opt.get("n_route_successes"),
                             "verified": opt.get("n_verified"),
                             "seconds": opt.get("seconds")} if opt else None),
        "r2510_index": (perf_r10 or {}).get("index"),
        "memory_rss_mb": _mem_mb(),
        "pool_order_stability": {
            "enumerate_sorted": True,
            "note": "formal enumerate_targets sorts cid; no score/dedup "
                    "order"},
        "status_legend": list(FK.STATUSES),
        "reductions": {
            "artificial_scoring_removed": True,
            "caps_removed_in_formal": list(FP.FORMAL_CAPS.keys()),
            "discard_choices_uncapped_in_formal": True,
        },
        "seconds": round(time.time() - t0, 2),
    }
    return out


def main(argv=None):
    P.utf8_stdio()
    P.ensure()
    res = run()
    P.write_json("perf_r25101.json", res)
    print(json.dumps({k: res[k] for k in (
        "pool", "formal_first_layer", "formal_discover", "route_optimizer",
        "memory_rss_mb", "seconds")}, ensure_ascii=False, default=str)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
