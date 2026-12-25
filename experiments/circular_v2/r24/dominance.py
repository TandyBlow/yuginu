"""Conservative outcome dominance, partial order and Pareto frontier."""


def _superset(a, b):
    from collections import Counter
    ca, cb = Counter(a), Counter(b)
    return all(ca[k] >= v for k, v in cb.items())


def _consumed_le(a, b):
    keys = set(a) | set(b)
    return all(a.get(k, 0) <= b.get(k, 0) for k in keys)


def dominates(a, b):
    """Conservative outcome dominance; returns (bool, reasons).

    Requires identity-superset resources, no new locks, and at least one
    strict improvement.  ``field_empty``/``grave_empty``/``deck_total`` are
    compared explicitly because more resources can disable state conditions.
    """
    bad = []
    if not set(a["locks"]) <= set(b["locks"]):
        bad.append("locks")
    if b["field_empty"] and not a["field_empty"]:
        bad.append("field_empty_broken")
    if b["grave_empty"] and not a["grave_empty"]:
        bad.append("grave_empty_broken")
    if not _superset([h["cid"] for h in a["remaining_hand"]],
                     [h["cid"] for h in b["remaining_hand"]]):
        bad.append("hand_not_superset")
    if not _superset([f["cid"] for f in a["field"]],
                     [f["cid"] for f in b["field"]]):
        bad.append("field_not_superset")
    if not _superset(a["grave"], b["grave"]):
        bad.append("grave_not_superset")
    if not _consumed_le(a["extra_consumed"], b["extra_consumed"]):
        bad.append("extra_consumed")
    if not _consumed_le(a["deck_consumed"], b["deck_consumed"]):
        bad.append("deck_consumed")
    if a["interaction_count"] < b["interaction_count"]:
        bad.append("interaction")
    if a["usable_hand_count"] < b["usable_hand_count"]:
        bad.append("usable_hand")
    if a["cap_count"] < b["cap_count"]:
        bad.append("cap_count")
    if a["normal_slots"] < b["normal_slots"]:
        bad.append("normal_slots")
    if a.get("pending", 0) < b.get("pending", 0):
        bad.append("pending")
    if not _superset(a.get("szone", []), b.get("szone", [])):
        bad.append("szone_not_superset")
    if not _superset(a.get("removed", []), b.get("removed", [])):
        bad.append("removed_not_superset")
    if bad:
        return False, bad
    strict = (a["interaction_count"] > b["interaction_count"]
              or a["usable_hand_count"] > b["usable_hand_count"]
              or a["cap_count"] > b["cap_count"]
              or a["normal_slots"] > b["normal_slots"]
              or a["hand_count"] > b["hand_count"]
              or a["field_count"] > b["field_count"]
              or a["grave"] != b["grave"]
              or a["locks"] != b["locks"]
              or a["extra_count_left"] > b["extra_count_left"]
              or a["deck_total"] > b["deck_total"])
    return strict, ([] if strict else ["equal"])


def partial_order(a, b):
    d1, r1 = dominates(a, b)
    if d1:
        return {"relation": "a_dominates_b", "reasons": []}
    d2, r2 = dominates(b, a)
    if d2:
        return {"relation": "b_dominates_a", "reasons": []}
    if not r1 and not r2:
        return {"relation": "equal", "reasons": []}
    return {"relation": "incomparable",
            "reasons": {"a_not_dominate_b": r1, "b_not_dominate_a": r2}}


def pareto_frontier(outcomes):
    kept = list(outcomes)
    for o in outcomes:
        if any(dominates(k, o)[0] for k in outcomes if k is not o):
            kept = [x for x in kept if x is not o]
    return kept
