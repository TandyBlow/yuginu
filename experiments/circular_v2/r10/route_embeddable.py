"""Legal-deck embeddability checks for R10 route constraints."""


def _assign_generic(conds, caps):
    conds = sorted(conds, key=lambda g: len(g.get("eligible", ())))
    chosen = []

    def rec(i):
        if i == len(conds):
            return True
        for code in conds[i].get("eligible", ()):
            code = int(code)
            if caps.get(code, 0) <= 0:
                continue
            caps[code] -= 1
            chosen.append(code)
            if rec(i + 1):
                return True
            chosen.pop()
            caps[code] += 1
        return False
    return chosen if rec(0) else None


def route_embeddable(route, pool_codes, extra_counts=None, max_copies=3,
                     main_size=40, hand_size=5, extra_size=15):
    pool = set(int(x) for x in pool_codes)
    hmin = {int(k): int(v) for k, v in (route.get("hand_min") or {}).items()}
    dmin = {int(k): int(v) for k, v in (route.get("deck_min") or {}).items()}
    emin = {int(k): int(v) for k, v in (route.get("extra_min") or {}).items()}
    reasons = []
    for code in set(hmin) | set(dmin):
        if code not in pool:
            reasons.append(f"not_in_pool:{code}")
        if hmin.get(code, 0) + dmin.get(code, 0) > max_copies:
            reasons.append(f"copy_limit:{code}")
    generic = list(route.get("generic") or ())
    if sum(hmin.values()) + len(generic) > hand_size:
        reasons.append("hand_slots_exceeded")
    caps = {c: max_copies - hmin.get(c, 0) - dmin.get(c, 0) for c in pool}
    for g in generic:
        elig = [int(x) for x in g.get("eligible", ()) if int(x) in pool]
        if not elig:
            reasons.append("generic_no_pool_candidate")
    assignment = _assign_generic(
        [{"eligible": [c for c in g.get("eligible", ()) if int(c) in pool]}
         for g in generic], caps) if generic else []
    if generic and assignment is None:
        reasons.append("generic_capacity_insufficient")
    total_main = sum(hmin.values()) + len(generic) + sum(dmin.values())
    if total_main > main_size:
        reasons.append("main_size_exceeded")
    if sum(emin.values()) > extra_size:
        reasons.append("extra_size_exceeded")
    for code, n in emin.items():
        if n > max_copies:
            reasons.append(f"extra_copy_limit:{code}")
        if extra_counts is not None and int(extra_counts.get(code, 0)) < n:
            reasons.append(f"extra_missing:{code}")
    return {"ok": not reasons, "reasons": reasons,
            "generic_assignment": assignment, "total_main": total_main}


def validate_routes(routes, pool_codes, extra_counts=None, **kw):
    bad = []
    for r in routes:
        res = route_embeddable(r, pool_codes, extra_counts=extra_counts, **kw)
        if not res["ok"]:
            bad.append({"tactic_id": r.get("tactic_id"),
                        "tactic_ids": r.get("tactic_ids"),
                        "reasons": res["reasons"]})
    return bad
