"""Endboard state construction and satisfaction checks for R10 goal model."""
from collections import Counter

from .goal_model import TOTAL_ZONES, normalize_goal


def state_from_final(final):
    final = final or {}
    field = Counter(int(x["code"]) for x in final.get("field", ()))
    fs, ss = Counter(), Counter()
    for x in final.get("szone", ()):
        faceup = x.get("faceup")
        if faceup is None:
            faceup = (int(x.get("position", 0)) & 8) == 0
        (fs if faceup else ss)[int(x["code"])] += 1
    hand = final.get("hand")
    if hand is None:
        hand = final.get("hand_codes", ())
    grave = final.get("grave", ())
    removed = final.get("removed", ())
    overlays = list(final.get("overlays", ()) or ())
    for e in final.get("field", ()):
        overlays.extend(e.get("overlays") or ())
    dc = final.get("deck_counts")
    deck_total = sum(dc) if isinstance(dc, (list, tuple)) else None
    return {
        "zones": {
            "field": field, "faceup_szone": fs, "set_szone": ss,
            "hand": Counter(int(x) for x in hand),
            "grave": Counter(int(x) for x in grave),
            "removed": Counter(int(x) for x in removed),
            "overlays": Counter(int(x) for x in overlays),
        },
        "deck_total": deck_total,
        "normal_used": final.get("normal_used"),
    }


def state_from_goal(goal):
    g = normalize_goal(goal)
    return {
        "zones": {z: Counter(g["zones"][z]) for z in
                  ("field", "faceup_szone", "set_szone", "hand", "grave",
                   "removed", "overlays")},
        "deck_total": None, "normal_used": g["normal_used"],
    }


def _count(state, state_zone):
    zs = state["zones"]
    if state_zone == "total":
        return sum(sum(zs.get(z, {}).values()) for z in TOTAL_ZONES)
    if state_zone == "deck":
        return state.get("deck_total")
    return sum(zs.get(state_zone, {}).values())


def state_satisfies(state, goal):
    g = goal if isinstance(goal, dict) and "contradiction" in goal else \
        normalize_goal(goal)
    if g.get("contradiction"):
        return False
    zs = state["zones"]
    for z, req in g["zones"].items():
        have = zs.get(z, {})
        for code, n in req.items():
            if int(have.get(code, 0)) < int(n):
                return False
    for z, b in g["bounds"].items():
        n = _count(state, z)
        if n is None:
            return False
        if b.get("min") is not None and n < int(b["min"]):
            return False
        if b.get("max") is not None and n > int(b["max"]):
            return False
    if g.get("normal_used") is not None and \
            state.get("normal_used") != g["normal_used"]:
        return False
    return True
