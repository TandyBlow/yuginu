"""R25.7 game-state representation and observation views.

State schema is a plain dict; it keeps both players' physical game state.
`available_resource_count` is deliberately NOT defined: "available resources"
is goal- and action-model-relative (see MATH_MODEL.md section 4).
"""
from collections import Counter

SCHEMA = "r257_state_v1"
OBS_SCHEMA = "r257_observation_v1"
MZONE, SZONE, HAND, DECK, GRAVE, REMOVED, EXTRA = 4, 8, 2, 1, 16, 32, 64
FACEDOWN_MASK = 0x0A


class NotDefinedError(NotImplementedError):
    pass


def is_facedown_position(position):
    try:
        return bool(int(position) & FACEDOWN_MASK)
    except (TypeError, ValueError):
        return False


def _zone_entry(e):
    if not isinstance(e, dict):
        return {"code": int(e), "sequence": None, "position": 1,
                "disabled": False, "overlays": []}
    return {
        "code": int(e.get("code")),
        "sequence": e.get("sequence"),
        "position": e.get("position", 1),
        "disabled": bool(e.get("disabled")),
        "overlays": [int(o.get("code")) if isinstance(o, dict) else int(o)
                     for o in (e.get("overlays") or ())],
    }


def _codes(entries):
    return [int(e.get("code")) if isinstance(e, dict) else int(e)
            for e in (entries or ())]


def empty_player(lp=8000):
    return {"lp": int(lp), "hand": [], "mzone": [], "szone": [], "grave": [],
            "banished": [], "banished_positions": [], "extra": [],
            "extra_faceup": [], "deck_count": 0, "deck_order_known": None}


def empty_state(lp=(8000, 8000)):
    return {
        "schema": SCHEMA, "turn": 0, "phase": None, "active": 0,
        "players": {"0": empty_player(lp[0]), "1": empty_player(lp[1])},
        "chain": [],
        "constraints": {
            "normal_summon_activity": [],
            "flags": {},
            "restrictions": {"0": {"cannot_ss": False, "cannot_summon": False,
                                   "cannot_activate": False},
                             "1": {"cannot_ss": False, "cannot_summon": False,
                                   "cannot_activate": False}},
            "blocked_effects": [],
        },
    }


def from_snapshot(snap):
    """Build the r257 state from ocgcore snapshot2() output."""
    st = empty_state()
    st["turn"] = snap.get("turn_count")
    st["phase"] = snap.get("phase")
    st["active"] = snap.get("turn_player")
    lps = snap.get("lp") or (8000, 8000)
    dcounts = snap.get("deck_counts") or (0, 0)
    for p in (0, 1):
        zp = (snap.get("zones") or {}).get(str(p)) or {}
        pl = st["players"][str(p)]
        pl["lp"] = int(lps[p])
        pl["hand"] = _codes(zp.get("hand"))
        pl["mzone"] = [_zone_entry(e) for e in (zp.get("mzone") or ())]
        pl["szone"] = [_zone_entry(e) for e in (zp.get("szone") or ())]
        pl["grave"] = _codes(zp.get("grave"))
        pl["banished"] = _codes(zp.get("removed"))
        pl["banished_positions"] = [e.get("position", 1) if isinstance(e, dict)
                                    else 1 for e in (zp.get("removed") or ())]
        pl["extra"] = _codes(zp.get("extra"))
        pl["extra_faceup"] = _codes(zp.get("fzone"))
        pl["deck_count"] = int(dcounts[p])
        order = (snap.get("deck_order") or [None, None])[p] or []
        pl["deck_order_known"] = [int(x.get("code")) for x in order]
    st["chain"] = [{"code": int(c.get("code")), "controller": int(c.get("controller")),
                    "desc_code": None, "desc_index": None}
                   for c in (snap.get("chain") or ())]
    st["constraints"]["normal_summon_activity"] = list(
        snap.get("normal_summon_activity") or ())
    st["constraints"]["flags"] = snap.get("flags") or {}
    st["constraints"]["restrictions"] = {
        str(p): dict(v) for p, v in (snap.get("restrictions") or {}).items()}
    st["constraints"]["blocked_effects"] = list(snap.get("blocked_effects") or ())
    return st


def card_counts_by_zone(state, player):
    pl = state["players"][str(player)]
    return {"hand": len(pl["hand"]), "mzone": len(pl["mzone"]),
            "szone": len(pl["szone"]), "grave": len(pl["grave"]),
            "banished": len(pl["banished"]), "extra": len(pl["extra"]),
            "extra_faceup": len(pl["extra_faceup"]),
            "deck": int(pl["deck_count"])}


def physical_card_count(state, player):
    """Sum of all physical card objects owned/controlled by `player`."""
    c = card_counts_by_zone(state, player)
    return (c["hand"] + c["mzone"] + c["szone"] + c["grave"] + c["banished"]
            + c["extra"] + c["extra_faceup"] + c["deck"])


def available_resource_count(state, player, goal=None, model=None):
    """Not defined as a direct state quantity (see MATH_MODEL.md)."""
    raise NotDefinedError(
        "available resources require a goal and an action/transition model; "
        "a physical card count is not an available-resource count")


def validate_state(state):
    errs = []
    if state.get("schema") != SCHEMA:
        errs.append("bad_schema")
    for p in ("0", "1"):
        pl = (state.get("players") or {}).get(p)
        if not isinstance(pl, dict):
            errs.append("missing_player_" + p)
            continue
        for k in ("lp", "hand", "mzone", "szone", "grave", "banished",
                  "extra", "extra_faceup", "deck_count"):
            if k not in pl:
                errs.append("missing_field_%s_%s" % (p, k))
        if not isinstance(pl.get("hand"), list) or \
                not isinstance(pl.get("mzone"), list) or \
                not isinstance(pl.get("szone"), list):
            errs.append("bad_zone_type_" + p)
    if not isinstance(state.get("constraints"), dict):
        errs.append("missing_constraints")
    return errs
