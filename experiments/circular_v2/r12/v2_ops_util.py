"""Operation mapping constants and helpers."""
from . import v2_ast as A
from . import v2_groups as G


_OP_EVENTS = {
    "Destroy": ("destroy", ["EVENT_DESTROYED", "EVENT_DESTROY"]),
    "SendtoGrave": ("send_to_grave", ["EVENT_TO_GRAVE"]),
    "Remove": ("banish", ["EVENT_REMOVE"]),
    "SendtoHand": ("to_hand", ["EVENT_TO_HAND"]),
    "SendtoDeck": ("to_deck", ["EVENT_TO_DECK"]),
    "Release": ("release", ["EVENT_RELEASE"]),
    "DiscardHand": ("discard", ["EVENT_DISCARD"]),
    "Draw": ("draw", ["EVENT_DRAW"]),
    "Damage": ("damage", ["EVENT_DAMAGE"]),
    "Recover": ("recover", ["EVENT_RECOVER"]),
    "ChangePosition": ("change_position", ["EVENT_CHANGE_POS"]),
    "SSet": ("set_szone", ["EVENT_SSET"]),
    "MoveToField": ("place_field", []),
    "Equip": ("equip", ["EVENT_EQUIP"]),
    "Overlay": ("overlay", []),
    "CreateToken": ("create_token", ["EVENT_SPSUMMON", "EVENT_SPSUMMON_SUCCESS"]),
}

_GROUP_ARG = {
    "Destroy": 0, "SendtoGrave": 0, "Remove": 0, "SendtoHand": 0,
    "SendtoDeck": 0, "Release": 0, "ChangePosition": 0, "SSet": 1,
    "MoveToField": 0, "Equip": 0, "Overlay": 1, "GetControl": 0,
}


def _reason_flags(args):
    return [c for a in args for c in A.const_names(a)
            if c.startswith("REASON_")]


def _player_role(expr, aliases):
    if isinstance(expr, dict) and expr.get("node") == "Lit" and \
            expr.get("value") is None:
        return "owner"
    return G.player_role(expr, aliases)


def _negate_modes(effect):
    ev = set(effect.get("event_codes") or ())
    modes = []
    if "EVENT_SUMMON" in ev or "EVENT_SUMMON_SUCCESS" in ev:
        modes.append("summon")
    if "EVENT_SPSUMMON" in ev or "EVENT_SPSUMMON_SUCCESS" in ev:
        modes.append("spsummon")
    if "EVENT_FLIP_SUMMON" in ev or "EVENT_FLIP_SUMMON_SUCCESS" in ev:
        modes.append("flip")
    if not modes:
        modes = ["summon", "spsummon", "flip", "any"]
    return modes


def _neg_event(mode):
    return {"summon": "EVENT_SUMMON_NEGATED",
            "spsummon": "EVENT_SPSUMMON_NEGATED",
            "flip": "EVENT_FLIP_SUMMON_NEGATED",
            "any": "EVENT_SUMMON_NEGATED"}.get(mode, "EVENT_SUMMON_NEGATED")
