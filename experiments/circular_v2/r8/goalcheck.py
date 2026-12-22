"""Goal representation and snapshot summaries for R8."""
from collections import Counter


def _zone(snap, player):
    return (snap or {}).get("zones", {}).get(str(int(player)), {})


def snapshot_summary(snap, player=0):
    z = _zone(snap, player)
    field = [{"code": int(x["code"]), "sequence": int(x.get("sequence", -1)),
              "position": int(x.get("position", 0)),
              "overlays": [int(o["code"]) for o in x.get("overlays", ())]}
             for x in z.get("mzone", ())]
    szone = [{"code": int(x["code"]), "sequence": int(x.get("sequence", -1)),
              "position": int(x.get("position", 0)),
              "faceup": int(x.get("position", 0)) & 8 == 0}
             for x in z.get("szone", ())]
    hand = [int(x["code"]) for x in z.get("hand", ())]
    grave = [int(x["code"]) for x in z.get("grave", ())]
    removed = [int(x["code"]) for x in z.get("removed", ())]
    extra = [int(x["code"]) for x in z.get("extra", ())]
    nact = (snap or {}).get("normal_summon_activity") or [0, 0]
    return {
        "turn_player": (snap or {}).get("turn_player"),
        "turn_count": (snap or {}).get("turn_count"),
        "phase": (snap or {}).get("phase"),
        "field": field,
        "field_codes": sorted({x["code"] for x in field}),
        "field_slots": {str(x["sequence"]): x["code"] for x in field},
        "szone": szone,
        "faceup_szone": sorted({x["code"] for x in szone if x["faceup"]}),
        "set_szone": sorted({x["code"] for x in szone if not x["faceup"]}),
        "hand": hand, "hand_codes": sorted(set(hand)),
        "grave": grave, "removed": removed, "extra": extra,
        "extra_codes": sorted({o for x in field for o in x["overlays"]}),
        "overlays": sorted({o for x in field for o in x["overlays"]}),
        "normal_activity": list(nact),
        "normal_used": bool(int(nact[player]) > 0),
        "deck_counts": list((snap or {}).get("deck_counts") or [0, 0]),
        "locks": {k: v for k, v in ((snap or {}).get("restrictions") or {}).items()
                  if isinstance(v, dict)},
    }


def normalize_goal(goal):
    out = {"field": [], "faceup_szone": [], "set_szone": [], "hand": []}
    for k, v in (goal or {}).items():
        if k in out:
            out[k] = [int(x) for x in v]
        elif k in ("faceup_backrow", "szone"):
            out["faceup_szone"].extend(int(x) for x in v)
        elif k in ("set", "backrow"):
            out["set_szone"].extend(int(x) for x in v)
    return out


def goal_missing(snap, goal, player=0):
    s = snapshot_summary(snap, player)
    g = normalize_goal(goal)
    avail = {
        "field": Counter(x["code"] for x in s["field"]),
        "faceup_szone": Counter(x["code"] for x in s["szone"]
                                if x["faceup"]),
        "set_szone": Counter(x["code"] for x in s["szone"]
                             if not x["faceup"]),
        "hand": Counter(s["hand"]),
    }
    left = []
    for loc in ("field", "faceup_szone", "set_szone", "hand"):
        req = Counter(g[loc])
        for code, need in sorted(req.items()):
            if avail[loc][code] < need:
                left.extend([(loc, code)] * (need - avail[loc][code]))
    return left


def goal_holds(snap, goal, player=0):
    g = normalize_goal(goal)
    if not (g["field"] or g["faceup_szone"] or g["set_szone"] or g["hand"]):
        return False
    return not goal_missing(snap, goal, player)


def goal_fn_for(goal, player=0):
    g = normalize_goal(goal)

    def fn(snap, res=None):
        if goal_holds(snap, g, player):
            return {"goal": g}
        return None
    return fn
