"""Equal-budget E0-E7 exploration comparison on discovery seeds."""
import json
import time

from . import coldstart as CS
from . import decks_map as DM
from . import discover as DC
from . import paths

MODES = ("E0", "E1", "E2", "E3", "E4", "E5", "E6", "E7")


def _bank_size(bank):
    if not bank:
        return {}
    out = {}
    for k, v in bank.items():
        try:
            out[k] = len(v)
        except Exception:
            out[k] = None
    return out


def run_one(tag, mode, seeds, budget=100, time_limit=1.2, branch=4,
            workers=3):
    deck, opp = DM.deck_paths(tag)
    t0 = time.perf_counter()
    db = DC.discover_seeds(
        deck, opp, seeds, mode=mode, node_budget=budget,
        time_limit=time_limit, branch=branch, workers=workers,
        cfg_extra={"max_keep": 2})
    st = db["stats"]
    seeds_ok = db.get("seeds") or []
    bank = _bank_size(db.get("bank") or {})
    tactics = db.get("tactics") or []
    out = {
        "deck": tag, "mode": mode, "seeds": seeds,
        "config": {"node_budget": budget, "time_limit": time_limit,
                   "branch": branch, "workers": workers},
        "wins": sum(1 for s in seeds_ok if s.get("win")),
        "n_seeds": len(seeds_ok),
        "n_trajectories": st.get("n_trajectories"),
        "n_win_trajectories": st.get("n_win_source_trajectories"),
        "n_fail_trajectories": st.get("n_fail_source_trajectories"),
        "n_effects": st.get("n_effects") or bank.get("effects"),
        "n_local_tactics": st.get("n_tactics"),
        "n_raw_tactics": st.get("n_raw_tactics_collected"),
        "denominator_raw": st.get("n_raw_tactics_collected"),
        "dedup_ratio": st.get("dedup_ratio"),
        "n_multi_source": st.get("n_multi_source"),
        "reusable_ratio_multi_source": round(
            (st.get("n_multi_source") or 0) /
            max(1, st.get("n_tactics") or 0), 4),
        "win_supported_tactics": sum(
            1 for t in tactics if (t.get("n_win_sources") or 0) > 0),
        "fail_only_tactics": sum(
            1 for t in tactics if (t.get("n_win_sources") or 0) == 0),
        "n_transitions_bank": bank.get("transitions"),
        "n_states_bank": bank.get("states"),
        "n_targets_bank": bank.get("targets"),
        "engine_nodes": st.get("engine_nodes"),
        "engine_steps": st.get("engine_steps"),
        "nodes_per_sec": round((st.get("engine_nodes") or 0) /
                               max(0.001, st.get("wall_elapsed") or 0.001),
                               3),
        "tactics_per_sec": st.get("tactics_per_sec"),
        "wall_elapsed": st.get("wall_elapsed"),
        "isolation_violations": len((db.get("isolation") or {})
                                    .get("violations") or []),
        "call_wall": round(time.perf_counter() - t0, 3),
    }
    return out


def run(tag="zhanji", seeds=None, budget=100, time_limit=1.2, branch=4,
        workers=3, modes=MODES):
    seeds = seeds or list(range(15001, 15011))
    res = {"deck": tag, "seeds": seeds, "modes": {}}
    for m in modes:
        r = run_one(tag, m, seeds, budget, time_limit, branch, workers)
        res["modes"][m] = r
        paths.write_json(paths.OUT / f"explore_compare_{tag}.json", res)
        print(tag, m, "wins", r["wins"], "tactics", r["n_local_tactics"],
              "multi", r["reusable_ratio_multi_source"],
              "trans", r["n_transitions_bank"], "nodes/s",
              r["nodes_per_sec"], flush=True)
    return res


if __name__ == "__main__":
    import sys
    tag = sys.argv[1] if len(sys.argv) > 1 else "zhanji"
    run(tag)
