"""Run P11 experiments A-J and collect structured results."""
from . import exp_combos as EC, exp_isolate as EI, exp_search_scan as ES
from . import interference as IF, target_semantics as TS

LIGHT_FIEND = {"race_groups": [{"names": ["RACE_FIEND"], "bits": 8}],
               "attr_groups": [{"names": ["ATTRIBUTE_LIGHT"], "bits": 16}]}


def run_experiments(pool, target, verified, all_routes=None, quick=False):
    sem = TS.build_target_semantics(pool, target)
    out = {"A_target_semantics": sem}
    out["B_search_scan"] = ES.run(pool, target, sem["legal_search_targets"])
    out["C_single_card"] = EC.single_card(pool, target)
    out["D_pseudo_one"] = EC.pseudo_one(pool, target, filter={})
    out["D_typed_variants"] = EC.typed_variants(
        pool, target, {"any": {}, "light_fiend": LIGHT_FIEND})
    seen_ids = {r["route_id"] for r in verified}
    ordered = list(verified) + [r for r in (all_routes or [])
                                if r["route_id"] not in seen_ids]
    out["E_pairs"] = EC.pair_analysis(pool, target, ordered)
    out["F_multi_card"] = EC.multi_card(pool, target,
                                        time_limit=12 if quick else 18)
    out["G_extra"] = EC.extra_compare(pool, target)
    out["H_isolation"] = EI.exp_H(pool, target)
    out["I_upstream"] = EI.exp_I(
        pool, target,
        scan_searchers=sem["full_pool_scan"]["searchers_of_target"])
    out["J_interference"] = IF.run(pool, verified, probe_top=1)
    return out
