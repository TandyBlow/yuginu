"""Frozen user acceptance cases and held-out cards; analyzer never reads them."""
from . import identity as ID
from . import roles as RL

# Expected families fixed before model comparison. Family names expand:
# starter -> any starter_*; extender -> any extender_*.
def _case(cid, deck, present=None, absent=None, note=""):
    return {"cid": int(cid), "deck": deck, "expected_present": present or [],
            "expected_absent": absent or [], "note": note}



from .acceptance_data import USER_CASES, HELDOUT_CASES
_FAMILIES = {
    "starter_any": lambda k: k.startswith("starter"),
    "starter_direct": lambda k: k == "starter_direct",
    "starter_pseudo": lambda k: k == "starter_pseudo",
    "starter_indirect": lambda k: k == "starter_indirect",
    "extender_any": lambda k: k.startswith("extender"),
    "extender_pre": lambda k: k == "extender_pre",
    "extender_post": lambda k: k == "extender_post",
}


def _expand(family):
    fn = _FAMILIES.get(family)
    return fn or (lambda k, f=family: k == f)


def _match_expected(role_names, expected):
    return any(_expand(f)(k) for k in role_names for f in expected)


def check_card(cid, deck, expected_present, expected_absent, note="",
               depth=4, budget=260, choice_cap=4, model_output=None):
    r = model_output or RL.analyze_card(cid, deck, depth=depth, budget=budget,
                                        choice_cap=choice_cap)
    names = set((r.get("roles") or {}).keys())
    missing = [f for f in expected_present if not _match_expected(names, [f])]
    unexpected = [f for f in expected_absent if _match_expected(names, [f])]
    return {
        "card": int(cid), "name": ID.name(cid), "deck": deck,
        "expected_present": expected_present,
        "expected_absent": expected_absent, "note": note,
        "predicted_roles": {k: v.get("status")
                            for k, v in (r.get("roles") or {}).items()},
        "overall_status": r.get("overall_status"),
        "semantic_status": r.get("semantic_status"),
        "matched": not missing and not unexpected,
        "missing_expected": missing,
        "unexpected_roles": unexpected,
        "contexts_effective": {k: v.get("effective")
                               for k, v in (r.get("contexts") or {}).items()},
    }


def run_acceptance(depth=5, budget=350, choice_cap=4, model_outputs=None):
    rows = []
    for case in USER_CASES:
        for c in case["cards"]:
            mo = (model_outputs or {}).get(str(c["cid"]))
            row = check_card(c["cid"], c["deck"], c["expected_present"],
                             c["expected_absent"], c["note"], depth=depth,
                             budget=budget, choice_cap=choice_cap,
                             model_output=mo)
            row["case"] = case["id"]
            row["label"] = case["label"]
            rows.append(row)
    return rows


def run_heldout(depth=4, budget=260, choice_cap=4, model_outputs=None):
    rows = []
    for c in HELDOUT_CASES:
        mo = (model_outputs or {}).get(str(c["cid"]))
        rows.append(check_card(c["cid"], c["deck"], c["expected_present"],
                               c["expected_absent"], c["note"], depth=depth,
                               budget=budget, choice_cap=choice_cap,
                               model_output=mo))
    return rows


def summary(rows):
    total = len(rows)
    ok = sum(1 for r in rows if r["matched"])
    misses = [r for r in rows if r["missing_expected"]]
    unexpected = [r for r in rows if r["unexpected_roles"]]
    return {"total": total, "matched": ok,
            "match_rate": ok / total if total else 0.0,
            "assertion_total": sum(len(r["expected_present"]) +
                                   len(r["expected_absent"]) for r in rows),
            "miss_rows": len(misses), "unexpected_rows": len(unexpected),
            "multi_role_cards": sum(
                1 for r in rows if len(r["predicted_roles"]) > 1),
            "partial_or_conditional": sum(
                1 for r in rows if r["semantic_status"] != "ok" or
                any(v != "confirmed" for v in r["predicted_roles"].values()))}
