"""Small helpers for action compilation."""
import json


def _moves(action):
    return [e for e in action["E"] if e.get("k") == "move"]

def _keep_resource(subtype, action):
    if subtype == "hand_self_summon":
        return True
    if subtype.startswith("extra_"):
        return True
    moves = _moves(action)
    if subtype == "search_deck":
        return any(e["op"] in ("search", "to_hand") and "DECK" in e["from"]
                   for e in moves)
    if subtype == "summon_deck":
        return any(e["op"] == "special_summon" and "DECK" in e["from"]
                   for e in moves)
    if subtype == "revive_gy":
        return any(e["op"] == "special_summon" and "GRAVE" in e["from"]
                   for e in moves)
    if subtype == "place_from_deck":
        return any(e["op"] in ("place_field", "set_szone") and "DECK" in e["from"]
                   for e in moves)
    if subtype == "send_deck_or_extra_to_grave":
        return any(e["op"] == "send_to_grave"
                   and ({"DECK", "EXTRA"} & set(e["from"])) for e in moves)
    return True


def _dedupe_r(R):
    out, seen = [], set()
    for r in R:
        key = (r.get("k"), r.get("owner"), tuple(r.get("zones") or ()),
               r.get("min"), json.dumps(r.get("filter") or {}, sort_keys=True))
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out
