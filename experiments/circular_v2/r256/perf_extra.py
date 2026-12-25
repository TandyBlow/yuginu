"""Extra timing measurements: pool build, cold semantics and run summaries."""
import time

from . import deckspace as DS, eval_sem as ES, freeze as FR, paths as P
from . import pools as PO


def run(prefix="exp"):
    t0 = time.time()
    built = PO.build_pool("small", seed=256)
    t_pool_build = round(time.time() - t0, 3)
    p = PO.load_pool("small")
    cids = DS.main_cids(p) + DS.extra_cids(p)
    t1 = time.time()
    sem_cold = ES.build_sem(cids, cache_name=None)
    t_sem_cold = round(time.time() - t1, 3)
    t2 = time.time()
    sem_cache = ES.build_sem(cids, cache_name="small")
    t_sem_cache = round(time.time() - t2, 3)
    builds = {}
    names = ("%s_A_target_laplace" % prefix,
             "%s_B_theme_mathmech" % prefix,
             "%s_C_free" % prefix,
             "%s_D_cap3" % prefix, "%s_D_cap2" % prefix,
             "%s_D_cap1" % prefix, "%s_D_banlist2026_1" % prefix,
             "%s_E_control_equation" % prefix,
             "%s_A_target_laplace_medium" % prefix,
             "%s_C_free_medium" % prefix,
             "%s_A_target_laplace_independent" % prefix,
             "%s_C_free_independent" % prefix)
    for nm in names:
        rp = P.OUT / "runs" / ("%s.json" % nm)
        if not rp.exists():
            continue
        rr = P.read_json(rp)
        builds[nm] = {
            "mode": (rr.get("args") or {}).get("mode"),
            "elapsed_s": rr.get("elapsed_s"),
            "n_evaluated": rr.get("n_evaluated"),
            "n_lookups": rr.get("n_lookups"),
            "cache_hit_rate": rr.get("cache_hit_rate"),
            "tactics_available": rr.get("tactics_available"),
            "unexplained_main": len(rr.get("unexplained_main_cids") or []),
            "unexplained_extra": len(rr.get("unexplained_extra_cids") or []),
        }
    out = {
        "schema": "r256_perf_extra_v1",
        "small_pool_build_s": t_pool_build,
        "small_pool_main": len(built["main_cids"]),
        "small_pool_extra": len(built["extra_cids"]),
        "sem_cold_build_s": t_sem_cold,
        "sem_cache_load_s": t_sem_cache,
        "n_sem_cards": len(sem_cold),
        "peak_memory_mb": FR.peak_memory_mb(),
        "builds": builds,
    }
    P.write_json(P.OUT / "performance_extra.json", out)
    return out


if __name__ == "__main__":
    print(run())
