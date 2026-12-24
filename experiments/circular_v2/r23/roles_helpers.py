"""Shared role-order and evidence helpers for R23 roles."""
from . import identity as ID

_ROLE_ORDER = ("starter_direct", "starter_pseudo", "starter_indirect",
               "starter_conditional", "extender_pre", "extender_post",
               "plus_earner", "search_access", "revive_utility",
               "interaction", "utility", "material_for_extra",
               "normal_summon_body", "engine_piece", "brick_in_hand")


def _status(sem):
    return "confirmed" if sem == "ok" else "conditionally_valid"


def _add(roles, name, status, conditions=None, evidence=None,
         provenance=None):
    roles.setdefault(name, {"status": status, "conditions": [],
                            "evidence": [], "provenance": []})
    r = roles[name]
    for c in conditions or ():
        if c not in r["conditions"]:
            r["conditions"].append(c)
    for e in evidence or ():
        r["evidence"].append(e)
    for p in provenance or ():
        if p not in r["provenance"]:
            r["provenance"].append(p)


def _partner_candidates(cid, deck, hf, limit=2):
    out = []
    for c in sorted(set(deck.get("main") or [])):
        if c == cid:
            continue
        if ID.match_filter(ID.identity(c), hf or {}):
            out.append(c)
            if len(out) >= limit:
                break
    return out
