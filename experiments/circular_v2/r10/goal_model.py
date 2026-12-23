"""Generic goal conditions: zone containment, counts, bounds, implication."""
import json
from collections import Counter

ZONES = ("field", "faceup_szone", "set_szone", "hand", "grave",
         "removed", "overlays")
COUNT_ZONES = ZONES + ("total", "deck")
TOTAL_ZONES = ("field", "faceup_szone", "set_szone", "hand")
_ZONE_ALIASES = {
    "mzone": "field", "faceup_backrow": "faceup_szone", "szone": "faceup_szone",
    "set": "set_szone", "backrow": "set_szone", "grave_contains": "grave",
    "xyz_materials": "overlays", "overlay_codes": "overlays",
    "extra_materials": "overlays",
}


def _counts(x):
    if x is None:
        return {}
    if isinstance(x, dict):
        return {int(k): int(v) for k, v in x.items() if int(v) > 0}
    return {int(k): int(v) for k, v in Counter(x).items() if int(v) > 0}


def _merge_bounds(dst, src):
    for z, b in src.items():
        cur = dst.setdefault(z, {})
        if b.get("min") is not None:
            cur["min"] = max(cur.get("min", 0), int(b["min"]))
        if b.get("max") is not None:
            cur["max"] = (int(b["max"]) if cur.get("max") is None
                          else min(int(cur["max"]), int(b["max"])))


def _parse_bounds(goal):
    out = {}
    for z in COUNT_ZONES:
        for key in (f"{z}_count_min", f"{z}_min", f"{z}_at_least"):
            if goal.get(key) is not None:
                out.setdefault(z, {})["min"] = int(goal[key])
        for key in (f"{z}_count_max", f"{z}_max", f"{z}_at_most"):
            if goal.get(key) is not None:
                out.setdefault(z, {})["max"] = int(goal[key])
    counts = goal.get("counts") or goal.get("bounds") or goal.get("zone_bounds")
    if isinstance(counts, dict):
        for z, b in counts.items():
            z = _ZONE_ALIASES.get(z, z)
            if isinstance(b, dict):
                _merge_bounds(out, {z: b})
            elif isinstance(b, (list, tuple)) and len(b) == 2:
                _merge_bounds(out, {z: {"min": b[0], "max": b[1]}})
    return out


def _one(goal):
    out = {"zones": {z: {} for z in ZONES},
           "bounds": {}, "normal_used": None, "contradiction": False}
    if not isinstance(goal, dict):
        return out
    for k, v in goal.items():
        if k in ("all_of", "and", "goals"):
            continue
        if k in ZONES or k in _ZONE_ALIASES:
            z = _ZONE_ALIASES.get(k, k)
            c = _counts(v)
            for code, n in c.items():
                out["zones"][z][code] = max(out["zones"][z].get(code, 0), n)
    if "normal_used" in goal and goal.get("normal_used") is not None:
        out["normal_used"] = bool(goal["normal_used"])
    out["bounds"] = _parse_bounds(goal)
    return out


def _absorb(dst, src):
    for z, c in src["zones"].items():
        for code, n in c.items():
            dst["zones"][z][code] = max(dst["zones"][z].get(code, 0), n)
    _merge_bounds(dst["bounds"], src["bounds"])
    if src["normal_used"] is not None:
        if dst["normal_used"] is not None and dst["normal_used"] != src["normal_used"]:
            dst["contradiction"] = True
        dst["normal_used"] = src["normal_used"]


def _check_contradiction(g):
    for z, req in g["zones"].items():
        b = g["bounds"].get(z) or {}
        lo = max(b.get("min", 0), sum(req.values()))
        hi = b.get("max")
        if hi is not None and lo > hi:
            g["contradiction"] = True
    b = g["bounds"].get("total") or {}
    if b.get("max") is not None and b.get("min", 0) > b["max"]:
        g["contradiction"] = True
    return g


def is_normalized(goal):
    return isinstance(goal, dict) and {"zones", "bounds", "contradiction"} <= set(goal)


def normalize_goal(goal):
    if is_normalized(goal):
        return {"zones": {z: dict(goal["zones"].get(z, {})) for z in ZONES},
                "bounds": {z: dict(b) for z, b in goal["bounds"].items()},
                "normal_used": goal.get("normal_used"),
                "contradiction": bool(goal.get("contradiction"))}
    out = _one(goal)
    for sub in (goal or {}).get("all_of", ()) if isinstance(goal, dict) else ():
        _absorb(out, normalize_goal(sub))
    return _check_contradiction(out)


def goal_key(goal):
    g = normalize_goal(goal)
    obj = {"zones": {z: sorted(c.items()) for z, c in g["zones"].items()},
           "bounds": g["bounds"], "normal_used": g["normal_used"],
           "contradiction": g["contradiction"]}
    return json.dumps(obj, sort_keys=True)


def goal_implies(a, b):
    ga, gb = normalize_goal(a), normalize_goal(b)
    if ga["contradiction"]:
        return True
    if gb["contradiction"]:
        return False
    for z, req in gb["zones"].items():
        for code, n in req.items():
            if int(ga["zones"][z].get(code, 0)) < int(n):
                return False
    for z, bb in gb["bounds"].items():
        ba = ga["bounds"].get(z) or {}
        a_min = max(int(ba.get("min", 0)),
                    sum(ga["zones"][z].values()) if z in ga["zones"] else 0)
        if bb.get("min") is not None and a_min < int(bb["min"]):
            return False
        if bb.get("max") is not None:
            if ba.get("max") is None or int(ba["max"]) > int(bb["max"]):
                return False
    if gb.get("normal_used") is not None:
        if ga.get("normal_used") != gb["normal_used"]:
            return False
    return True


def goals_equivalent(a, b):
    return goal_implies(a, b) and goal_implies(b, a)


def goal_intersection(a, b):
    out = normalize_goal(a)
    _absorb(out, normalize_goal(b))
    return _check_contradiction(out)


from .goal_state import (state_from_final, state_from_goal,  # noqa: E402
                         state_satisfies)
