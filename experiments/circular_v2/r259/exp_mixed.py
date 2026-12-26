"""Experiment B: target-free discovery on mixed pools 50/100/200/500/1000."""
import time
from collections import Counter

from . import build_core as BC, composition as CO, mixed_pools as MP, paths as P
from . import poolindex as PI


def _budget(size):
    if size <= 100:
        return {"max_starts": 12, "max_plans": 6, "max_verify": 12,
                "max_universe": 48, "time_limit": 75.0,
                "extra_max_verify": 4}
    if size <= 200:
        return {"max_starts": 24, "max_plans": 6, "max_verify": 28,
                "max_universe": 48, "time_limit": 150.0,
                "extra_max_verify": 5}
    return {"max_starts": 32, "max_plans": 6, "max_verify": 32,
            "max_universe": 48, "time_limit": 150.0,
            "extra_max_verify": 6}


def run_pool(name, seed=259, save_full=False):
    t0 = time.perf_counter()
    doc = MP.load_pool(name)
    t_idx = time.perf_counter()
    idx = PI.PoolIndex(name, doc["main_cids"], doc["extra_cids"])
    index_s = round(time.perf_counter() - t_idx, 2)
    bud = _budget(doc["size"])
    disc = BC.discover_pool(idx, target=None, seed=seed, **bud)
    tactics = disc["tactics"]
    t_comp = time.perf_counter()
    comp = CO.find_compositions(tactics, index=idx, max_pairs=300)
    comp_s = round(time.perf_counter() - t_comp, 2)
    kinds = Counter()
    fverts = Counter()
    for p in comp["pairs"]:
        for k in p["kinds"]:
            kinds[k] += 1
        fverts[(p.get("fset") or {}).get("verdict")] += 1
    starters = sorted({t.get("starter") for t in tactics})
    extra_t = [t for t in tactics if t.get("extra_target")]
    ext_dep = [t for t in tactics if (t.get("P") or {}).get("opponent_play_required")]
    out = {
        "pool": name, "size": doc["size"],
        "main": doc["main_count"], "extra": doc["extra_count"],
        "index_s": index_s,
        "budget": bud,
        "discovery": disc["stats"],
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "composition_s": comp_s,
        "n_tactics": len(tactics),
        "n_failed": len(disc["failed"]),
        "n_unique_starters": len(starters),
        "n_extra_deck_tactics": len(extra_t),
        "n_opponent_dependent": len(ext_dep),
        "engine_pass_rate": (len(tactics) / max(1, len(tactics) +
                                                len(disc["failed"]))),
        "relation_pair_counts": dict(kinds),
        "fset_verdict_counts": dict(fverts),
        "n_pairs_analyzed": comp["n_pairs"],
        "tactics": [{
            "id": t.get("id"), "evidence": t.get("evidence"),
            "starter": t.get("starter"),
            "starter_name": P.card_name(t.get("starter")) if t.get("starter") else None,
            "hand": (t.get("plan") or {}).get("hand_init"),
            "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                      for s in (t.get("plan") or {}).get("steps") or ()],
            "required_main": t.get("required_main"),
            "required_extra": t.get("required_extra"),
            "external": (t.get("plan") or {}).get("external") or [],
            "extra_target": t.get("extra_target"),
        } for t in tactics],
        "pairs_top": [{
            "a": p["a"], "b": p["b"], "kinds": p["kinds"],
            "fset_verdict": (p.get("fset") or {}).get("verdict"),
            "fset_new_payoff": (p.get("fset") or {}).get("best", {}).get(
                "new_payoff"),
        } for p in comp["pairs"][:20]],
    }
    if save_full:
        out["tactics_full"] = tactics
    return out, idx, tactics


def run_all(pools=("mixed_50", "mixed_100", "mixed_200", "mixed_500",
                   "mixed_1000"), seed=259):
    P.ensure(P.OUT / "experiments")
    path = P.OUT / "experiments" / "exp_b_mixed.json"
    rows = []
    for name in pools:
        r, _idx, _t = run_pool(name, seed=seed)
        rows.append(r)
        P.write_json(path, {"experiment": "B_mixed_pools", "seed": seed,
                            "rows": rows, "isolation": [
                                MP.isolation_check(n) for n in pools]})
        print("B %-11s size=%d tactics=%d fail=%d pass=%.2f starters=%d "
              "extra=%d opp=%d pairs=%d %.1fs" % (
                  name, r["size"], r["n_tactics"], r["n_failed"],
                  r["engine_pass_rate"], r["n_unique_starters"],
                  r["n_extra_deck_tactics"], r["n_opponent_dependent"],
                  r["n_pairs_analyzed"], r["elapsed_s"]), flush=True)
    return rows
