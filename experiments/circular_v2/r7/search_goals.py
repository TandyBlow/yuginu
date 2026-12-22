"""Generic snapshot goal predicates and milestone observation."""


def _zone(snap, self_player=0):
    return ((snap or {}).get("zones", {}).get(str(int(self_player)), {}))


def _field_codes(snap, self_player=0):
    return {int(x["code"]) for x in _zone(snap, self_player).get("mzone", ())}


def _faceup_szone_codes(snap, self_player=0):
    return {int(x["code"]) for x in _zone(snap, self_player).get("szone", ())
            if (int(x.get("position", 0)) & 8) == 0}


def _hand_codes(snap, self_player=0):
    return {int(x["code"]) for x in _zone(snap, self_player).get("hand", ())}


def normalize_goal(goal):
    out = {"field": [], "faceup_szone": [], "hand": []}
    for k, v in (goal or {}).items():
        if k in out:
            out[k] = [int(x) for x in v]
        elif k == "faceup_backrow":
            out["faceup_szone"].extend(int(x) for x in v)
    return out


def snapshot_holds(snap, goal, self_player=0):
    g = normalize_goal(goal)
    if not (g["field"] or g["faceup_szone"] or g["hand"]):
        return False
    return (set(g["field"]) <= _field_codes(snap, self_player) and
            set(g["faceup_szone"]) <= _faceup_szone_codes(snap, self_player) and
            set(g["hand"]) <= _hand_codes(snap, self_player))


B_ENDBOARD_GOAL = {
    "field": [50954680, 84815190],
    "faceup_szone": [64491754, 24092792],
    "hand": [56651978],
}


def goal_fn_for(goal, self_player=0):
    g = normalize_goal(goal)

    def fn(snap, res=None):
        if snapshot_holds(snap, g, self_player):
            return {k: list(v) for k, v in g.items() if v}
        return None
    return fn


def goal_with_observer(goal, observer=None, self_player=0):
    fn = goal_fn_for(goal, self_player)

    def wrapped(snap, res=None):
        if observer is not None:
            observer.observe(snap, res)
        return fn(snap, res)
    return wrapped
