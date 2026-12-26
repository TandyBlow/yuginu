"""Capability/env finite-target metrics for the R25.8 builder."""
from collections import Counter

from experiments.circular_v2.r258 import cardinfo as CI, env_table as ET
from experiments.circular_v2.r258 import handtrap as HT, prob as PR

CATEGORY_KEYS = {
    "negate": ("negate_activation", "negate_effect",
               "hand_activation_effect_negate"),
    "destroy": ("destroy",),
    "banish": ("banish",),
    "gy_disruption": ("gy_disruption",),
    "lock": ("continuous_lock",),
    "self_special": ("self_special_or_indirect",),
    "draw": ("draw",),
    "traps_from_hand": ("traps_from_hand",),
}


def _p1(counts, cids):
    return PR.p_at_least(counts, cids, 1)


def generic_metrics(counts):
    counts = Counter({int(k): int(v) for k, v in counts.items()
                      if int(v) > 0})
    usable, any_usable, rows = [], [], {}
    for cid, n in sorted(counts.items()):
        cap = HT.capability(cid)
        if not cap.get("handtrap_like"):
            continue
        supported = ET.card_support(cid, counts, cap)
        row = {"cid": cid, "supported": supported,
               "interference": bool(cap.get("interference_effect")),
               "indirect": bool(cap.get("indirect_interference")),
               "categories": list(cap.get("categories") or ()),
               "count": n}
        rows[str(cid)] = row
        if supported and row["interference"]:
            usable.append(cid)
        if supported and (row["interference"] or row["indirect"]):
            any_usable.append(cid)
    out = {
        "usable_ht": _p1(counts, usable),
        "usable_ht2": PR.p_at_least(counts, usable, 2),
        "usable_distinct": PR.p_two_distinct_names(counts, usable),
        "usable_any": _p1(counts, any_usable),
        "usable_any2": PR.p_at_least(counts, any_usable, 2),
        "usable_any_distinct": PR.p_two_distinct_names(counts, any_usable),
        "n_usable_copies": sum(counts[c] for c in usable),
        "n_usable_any_copies": sum(counts[c] for c in any_usable),
        "n_handtrap_copies": sum(counts[c] for c in
                                 [int(r["cid"]) for r in rows.values()]),
        "rows": rows,
    }
    for key, prefixes in CATEGORY_KEYS.items():
        cids = [int(r["cid"]) for r in rows.values()
                if r["supported"] and any(
                    any(pref in cat for pref in prefixes)
                    for cat in r["categories"])]
        out[key] = _p1(counts, cids)
        out[key + "_cids"] = sorted(cids)
    return out


def env_metrics(counts, table, envs):
    counts = Counter({int(k): int(v) for k, v in counts.items()
                      if int(v) > 0})
    out = {"per_env": {}}
    for env in envs:
        dm = ET.deck_metrics(counts, table, env)
        unknown_copies = dm.get("unknown_handtrap_copies", 0)
        ht_copies = dm.get("handtrap_copies", 0)
        p_imp = dm["P_impact_any_measured"]["probability"]
        p_leg = dm["P_legal_any_measured"]["probability"]
        p_have = dm["P_have_any_handtrap"]["probability"]
        out["per_env"][env] = {
            "impact": p_imp, "legal": p_leg, "have": p_have,
            "impact_num": dm["P_impact_any_measured"]["numerator_float"],
            "legal_num": dm["P_legal_any_measured"]["numerator_float"],
            "have_num": dm["P_have_any_handtrap"]["numerator"],
            "denominator": dm["P_have_any_handtrap"]["denominator"],
            "legal_cards": dm["legal_cards"],
            "impact_cards": dm["impact_cards"],
            "unknown_handtrap_fraction": dm.get(
                "unknown_handtrap_fraction", 0.0),
            "unknown_handtrap_copies": dm.get("unknown_handtrap_copies",
                                              unknown_copies),
            "raw": dm,
        }
        out[env + "_impact"] = p_imp
        out[env + "_legal"] = p_leg
        out[env + "_have"] = p_have
        out[env + "_unknown"] = out["per_env"][env][
            "unknown_handtrap_fraction"]
    if len(envs) >= 2:
        out["min_impact"] = min(out[e + "_impact"] for e in envs)
        out["min_legal"] = min(out[e + "_legal"] for e in envs)
        out["min_have"] = min(out[e + "_have"] for e in envs)
        out["max_unknown"] = max(out[e + "_unknown"] for e in envs)
    return out


def r256_vec(res):
    A, B, C, D, E, F = (res.get(k) or {} for k in "ABCDEF")
    return {
        "startup": (A.get("prob_any_startup") or 0.0),
        "any": (A.get("prob_any_tactic") or 0.0),
        "routes": (B.get("expected_routes") or 0.0),
        "handtrap": (D.get("prob_at_least_one") or 0.0),
        "handtrap2": (D.get("prob_at_least_two") or 0.0),
        "robust": (E.get("prob_robust_single_loss") or 0.0),
        "caps": (B.get("expected_distinct_capabilities") or 0.0),
        "extra_used": (F.get("expected_distinct_extra_used") or 0.0),
        "dup": ((C.get("duplicates") or {}).get(
            "prob_any_duplicate_name") or 0.0),
        "no_tactic": (A.get("prob_no_tactic") or 0.0),
    }
