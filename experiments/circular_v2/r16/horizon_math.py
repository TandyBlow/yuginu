"""Outcome intervals and max/min/chance combination for finite-horizon play."""
OUTCOMES = ("win", "loss", "draw", "continue")


def leaf(kind):
    dist = {k: 1.0 if k == kind else 0.0 for k in OUTCOMES}
    win = 1.0 if kind == "win" else 0.0
    return {"win_L": win, "win_U": win, "unknown_U": 0.0,
            "complete": True, "dist": dist}


def unknown():
    return {"win_L": 0.0, "win_U": 1.0, "unknown_U": 1.0,
            "complete": False, "dist": None}


def rank(dist, rule):
    if rule == "max":
        order = ("win", "draw", "continue", "loss")
    else:
        order = ("loss", "draw", "continue", "win")
    return tuple(dist[k] for k in order)


def combine_decision(results, rule):
    if not results:
        return unknown()
    win_l = (max if rule == "max" else min)(r["win_L"] for r in results)
    win_u = (max if rule == "max" else min)(r["win_U"] for r in results)
    unknown_u = max(r["unknown_U"] for r in results)
    complete = all(r["complete"] and r["unknown_U"] == 0 for r in results)
    dist = None
    if complete:
        best = max(results, key=lambda r: rank(r["dist"], rule))
        dist = dict(best["dist"])
    return {"win_L": win_l, "win_U": win_u, "unknown_U": unknown_u,
            "complete": complete, "dist": dist}


def average_chance(outcomes):
    """outcomes: list of (result_dict, probability)."""
    if not outcomes:
        return unknown()
    mass = sum(p for _r, p in outcomes)
    win_l = sum(p * r["win_L"] for r, p in outcomes)
    win_u = sum(p * r["win_U"] for r, p in outcomes)
    unknown_u = sum(p * r["unknown_U"] for r, p in outcomes)
    complete = all(r["complete"] and r["unknown_U"] == 0 for r, _p in outcomes)
    dist = None
    if complete and abs(mass - 1.0) <= 1e-9:
        dist = {k: sum(p * r["dist"][k] for r, p in outcomes)
                for k in OUTCOMES}
    if mass < 1.0 - 1e-9:
        rest = 1.0 - mass
        win_u = min(1.0, win_u + rest)
        unknown_u = min(1.0, unknown_u + rest)
        complete = False
        dist = None
    return {"win_L": win_l, "win_U": win_u, "unknown_U": unknown_u,
            "complete": complete, "dist": dist}


def bounds_for_report(res):
    if res["complete"] and res["dist"] is not None:
        d = res["dist"]
        return {
            "win": [d["win"], d["win"]],
            "loss": [d["loss"], d["loss"]],
            "draw": [d["draw"], d["draw"]],
            "continue": [d["continue"], d["continue"]],
            "unknown": [0.0, 0.0],
            "complete": True,
            "dist": d,
        }
    return {
        "win": [res["win_L"], res["win_U"]],
        "loss": [0.0, 1.0],
        "draw": [0.0, 1.0],
        "continue": [0.0, 1.0],
        "unknown": [0.0, res["unknown_U"]],
        "complete": False,
        "dist": None,
    }
