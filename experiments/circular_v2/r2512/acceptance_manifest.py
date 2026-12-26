"""P11 freeze manifest builders (split module)."""
import os

from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P

SEED = 20261227
N_PAIRS = 300
P0_CACHE = P.OUT / "cache" / "p0" / "strict"


def _hash_doc():
    files = [
        "experiments/circular_v2/r2512/p0_solve.py",
        "experiments/circular_v2/r2512/p0_verify.py",
        "experiments/circular_v2/r2512/p0_aggregate.py",
        "experiments/circular_v2/r2510/forward_extra.py",
        "experiments/circular_v2/r2510/extra.py",
        "experiments/circular_v2/r2510/extra_fusion.py",
        "experiments/circular_v2/r2510/semantics.py",
        "experiments/circular_v2/r2510/forward_move_special.py",
        "experiments/circular_v2/r2510/forward_costs.py",
        "experiments/circular_v2/r251/procedures.py",
        "experiments/circular_v2/r25112/templates.py",
        "experiments/circular_v2/r25112/engine_probe_lib.py",
        "experiments/circular_v2/r259/engine_choose.py",
    ]
    out = {}
    for f in files:
        p = P.V2.parent.parent / f
        if not p.exists():
            # paths: experiments/... relative to repo root (worktree)
            p = P.V2.parent.parent / f
        out[f] = P.sha_file(p) if p.exists() else "MISSING"
    return out


def freeze_manifest():
    db = P.V2.parents[1] / "cards.cdb"
    # locate from r2510 paths
    try:
        from experiments.circular_v2.r2510 import paths as P10
        dbp = P10.CARD_DB
    except Exception:
        dbp = db
    dbp = str(dbp)
    try:
        st = __import__("os").stat(dbp)
        dbmeta = {"path": dbp, "size": st.st_size, "mtime": st.st_mtime}
    except Exception:
        dbmeta = {"path": dbp, "size": None, "mtime": None}
    return {
        "round": "R25.12", "rule_version": "r2512-v1",
        "source_hashes": _hash_doc(),
        "db_version": dbmeta,
        "candidate_pool": {
            "fiendsmith_components": list(K.COMPONENTS),
            "musket_monsters": list(K.MUSKET_MONSTERS),
            "musket_links": list(K.MUSKET_LINKS),
            "musket_spelltraps": list(K.MUSKET_SPELLTRAPS),
            "host_core": "r2512_results/musket_host_data.json"},
        "vectors": {"p0": list(K.P0_VECTORS),
                    "all_256": ["%d%d%d%d" % (a, b, c, d)
                                for a in range(4) for b in range(4)
                                for c in range(4) for d in range(4)]},
        "extra_deck": {"fiendsmith_nec": list(K.EXTRA_FS_NEC),
                       "musket": [71791814, 71791814, 3287359, 3287359]},
        "evaluation_rules": "P0 exact per-vector hand enumeration + "
                            "ocgcore route replay; weight-free terminal sets; "
                            "unverified != failed",
        "search_budget": {"max_depth": 16, "max_expansions": 4500,
                          "time_limit": 45, "max_states": 12000,
                          "workers": 8, "rng_seed": SEED},
        "cost_probe": {"p0_hands": 137, "p0_seconds": 211.2,
                       "wall_seconds_per_hand": round(211.2 / 137, 3),
                       "verify_routes": 1794},
        "formal_acceptance": {"n_pairs_per_scheme": N_PAIRS,
                              "schemes": ["1111_vs_1112",
                                          "3110_vs_3311"]},
    }



# ensure acceptance run sees constants
