"""Goal predicates and route summary helpers for R25.11.1 discovery."""
from experiments.circular_v2.r25102 import engine_hand as EH


def route_score(r):
    t = r.get("terminal") or {}
    lu = t.get("legal_units") or {}
    cu = t.get("conditional_units") or {}
    su = t.get("static_units") or {}
    return (sum(int(v) for v in lu.values()) * 3 +
            sum(int(v) for v in su.values()) * 2 +
            sum(int(v) for v in cu.values()), len(r.get("steps") or []))


def verify(deck, hand, r, seed=7):
    try:
        v = EH.verify_route(deck, hand, r, seed=seed)
        ch = v.get("chosen") or {}
        return {"ok": bool(v.get("ok")), "executed": ch.get("executed"),
                "zones_match": ch.get("zones_match_model"),
                "mismatch": ch.get("mismatch"),
                "seconds": ch.get("seconds"), "route_id": r.get("route_id")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200],
                "route_id": r.get("route_id")}


def _brief(r):
    t = r.get("terminal") or {}
    return {
        "route_id": r.get("route_id"), "depth": r.get("depth"),
        "steps": [(s.get("op"), s.get("card"), s.get("effect"),
                   s.get("target"), s.get("targets"), s.get("materials"),
                   s.get("search"), s.get("discard"), s.get("or_op"))
                  for s in r.get("steps") or []],
        "field": (r.get("final_zones") or {}).get("field"),
        "szone": (r.get("final_zones") or {}).get("szone"),
        "grave": (r.get("final_zones") or {}).get("grave"),
        "extra_used": r.get("extra_used"), "equips": r.get("equips"),
        "xyz_mats": r.get("xyz_mats"), "normal_used": r.get("normal_used"),
        "legal_units": t.get("legal_units"),
        "static_units": t.get("static_units"),
        "cond_units": t.get("conditional_units"),
        "capacity_set": (r.get("capability_set") or [])[:24],
    }


def goal_field(cid, overlay_min=0):
    key = str(int(cid))

    def f(st, pool, o):
        if st["field"].get(int(cid), 0) <= 0:
            return False
        if overlay_min:
            mats = ((st.get("flags") or {}).get("xyz_mats") or {}).get(
                key) or []
            if len(mats) < overlay_min:
                return False
        return True
    return f


def goal_desirae_equip(st, pool, o):
    eq = (st.get("flags") or {}).get("equips") or []
    return st["field"].get(11464648, 0) > 0 and any(
        int(e.get("equip")) == 49867899 and int(e.get("target")) == 11464648
        for e in eq)


def goal_two_lvl6_fiend(st, pool, o):
    n = 0
    for cid, k in st["field"].items():
        if int(k) > 0 and pool.feat(int(cid)).get("level") == 6 and \
                pool.feat(int(cid)).get("race") == 8:
            n += int(k)
    return n >= 2 and not st["normal_used"]


def goal_unchained(st, pool, o):
    return int(st["szone"].get(53417695, 0)) > 0 or \
        int(st["field"].get(24269961, 0)) > 0


def _summ(res, deck, hand, label, verify_n=1, use_goal=False):
    src = (res.get("goal_routes") or []) if use_goal else \
        (res.get("routes") or [])
    routes = [r for r in src if r.get("steps")]
    routes.sort(key=route_score, reverse=True)
    out = {"label": label, "hand": hand, "status": res.get("status"),
           "goal_met": bool(res.get("goal_met")),
           "n_goal_states": res.get("n_goal_states"),
           "n_routes": len(routes), "stats": {k: res.get("stats", {}).get(k)
                                              for k in ("expanded", "visited",
                                                        "stop_reason",
                                                        "seconds")},
           "top": [], "verifies": []}
    for r in routes[:max(1, verify_n)]:
        out["top"].append(_brief(r))
        out["verifies"].append(verify(deck, hand, r))
    return out

