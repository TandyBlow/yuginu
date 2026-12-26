"""Raw-Lua signal parser for generic handtrap capability extraction."""
import re

_LOC = ("HAND", "MZONE", "SZONE", "GRAVE", "REMOVED", "EXTRA", "DECK",
        "FZONE", "ONFIELD")


def _tokens(lua, prefix, limit=32):
    out = []
    for m in re.finditer(r"\b" + prefix + r"([A-Z0-9_+]+)", lua or ""):
        v = m.group(1).lower()
        if v not in out:
            out.append(v)
        if len(out) >= limit:
            break
    return out


def parse(lua):
    lua = lua or ""
    ranges = []
    for m in re.finditer(r"LOCATION_([A-Z0-9_+]+)", lua):
        for part in m.group(1).split("+"):
            z = part.lower()
            if z in ("hand", "mzone", "szone", "grave", "removed", "extra",
                     "deck", "fzone", "onfield") and z not in ranges:
                ranges.append(z)
    has = lambda *xs: any(x in lua for x in xs)
    out = {
        "len": len(lua),
        "ranges": ranges,
        "quick": has("EFFECT_TYPE_QUICK_O", "EFFECT_TYPE_QUICK_F"),
        "continuous": "EFFECT_TYPE_CONTINUOUS" in lua,
        "trigger": has("EFFECT_TYPE_TRIGGER_O", "EFFECT_TYPE_TRIGGER_F"),
        "activate_effect": "EFFECT_TYPE_ACTIVATE" in lua,
        "events": _tokens(lua, "EVENT_"),
        "phases": _tokens(lua, "PHASE_"),
        "resets": _tokens(lua, "RESET_"),
        "count_limits": [int(x) for x in
                         re.findall(r"SetCountLimit\s*\(\s*(\d+)", lua)],
        "negate_activation": "NegateActivation" in lua,
        "negate_effect": "NegateEffect" in lua,
        "negate_summon": "NegateSummon" in lua,
        "destroy": has("Duel.Destroy(", "Destroy("),
        "banish": has("Duel.Remove(", "Remove("),
        "send_grave": has("SendToGrave", "SendtoGrave"),
        "draw": "Duel.Draw(" in lua,
        "release": has("Duel.Release(", "Release("),
        "discard": has("DiscardHand", "REASON_COST"),
        "special_summon": "SpecialSummon" in lua,
        "search_call": has("Search", "Duel.ConfirmCards"),
        "lock_tokens": sorted(set(
            re.findall(r"EFFECT_CANNOT_[A-Z0-9_]+", lua))),
        "get_chain_info": "Duel.GetChainInfo" in lua,
        "chain_solving": "EVENT_CHAIN_SOLVING" in lua,
        "opp_turn_check": bool(
            re.search(r"GetTurnPlayer\s*\(\s*\)\s*~=\s*tp", lua)),
        "own_turn_check": bool(
            re.search(r"GetTurnPlayer\s*\(\s*\)\s*==\s*tp", lua)),
        "target_opp_hint": bool(
            re.search(r"IsControler\s*\(\s*0\s*,\s*1\s*-\s*tp", lua) or
            re.search(r"IsControler\s*\(\s*1\s*-\s*tp", lua)),
        "target_self_hint": bool(
            re.search(r"IsControler\s*\(\s*0\s*,\s*tp", lua) or
            re.search(r"IsControler\s*\(\s*tp", lua)),
        "face_target": bool(re.search(r"IsFacedown|faceup|POS_FACEUP", lua)),
        "chain_target": "Duel.IsExistingTarget" in lua or "GetChainInfo" in lua,
        "cost_reason_cost": "REASON_COST" in lua,
    }
    return out
