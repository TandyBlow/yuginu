"""Overall status and final result builder for R23 roles."""
from .roles_helpers import _ROLE_ORDER


def overall_status(roles, trunc_any, sem, static):
    statuses = {r["status"] for r in roles.values()}
    if "confirmed" in statuses:
        return "confirmed"
    if "conditionally_valid" in statuses:
        return "conditionally_valid"
    if trunc_any[0]:
        return "budget_exhausted"
    if sem == "unindexed":
        return "semantic_unsupported"
    if sem == "partial":
        return "insufficient_info"
    if not static["has_any_effect_data"] and static["n_effects"] > 0:
        return "insufficient_info"
    return "no_evidence"


def finalize_result(cid, deck_name, ident, cs, roles, contexts, counter,
                    static, semantic_status, overall, trunc_any):
    ordered = {k: roles[k] for k in _ROLE_ORDER if k in roles}
    for k in roles:
        if k not in ordered:
            ordered[k] = roles[k]
    return {
        "card": cid, "name": ident.get("name"), "deck": deck_name,
        "identity": {k: ident.get(k) for k in
                     ("level", "rank", "link", "race", "attr", "atk", "def",
                      "archetypes", "flags", "setcode")},
        "roles": ordered,
        "role_names": list(ordered.keys()),
        "starter": any(k.startswith("starter") for k in ordered),
        "extender": any(k.startswith("extender") for k in ordered),
        "starter_extender": any(k.startswith("starter") for k in ordered)
        and any(k.startswith("extender") for k in ordered),
        "contexts": contexts,
        "counterexamples": counter,
        "overall_status": overall,
        "semantic_status": semantic_status,
        "indexed": cs.get("indexed"),
        "v2_present": cs.get("v2_present"),
        "unmodeled": static["unmodeled"],
        "unknown_triggers": static["unknown_triggers"],
        "unknown_note": ("未观测到路径不等同于无价值；"
                         "引擎仅对已建模语义与已探索上下文给出判断。"),
    }
