"""Incremental post-interference state/resource metrics (no history inflation)."""
from ..resource_meta import card_locations

ZONES = ("hand", "mzone", "szone", "grave", "removed", "extra")
HAND_TRAPS = (14558127, 23434538, 59438930, 94145021, 97268402, 42141493,
              70088809, 10045474, 57160136)


def _own_cards(snap, self_player=0):
    out = {}
    zs = snap["zones"][str(self_player)]
    for name in ZONES:
        for c in zs[name]:
            out[c["fid"]] = {"code": c["code"], "zone": name,
                             "seq": c["sequence"], "pos": c["position"],
                             "disabled": bool(c.get("disabled"))}
            if name == "mzone":
                for i, o in enumerate(c.get("overlays", ())):
                    out[o["fid"]] = {"code": o["code"], "zone": "overlay",
                                     "seq": c["sequence"], "pos": i,
                                     "overlay_of": c["code"]}
    for c in snap.get("deck_order", [[], []])[self_player]:
        out[c["fid"]] = {"code": c["code"], "zone": "deck",
                         "seq": c["sequence"], "pos": 0}
    return out


def snapshot_state(snap, self_player=0):
    if snap is None:
        return None
    z = snap["zones"][str(self_player)]
    opp = snap["zones"][str(1 - self_player)]
    return {
        "turn_count": snap.get("turn_count"), "phase": snap.get("phase"),
        "lp": list(snap.get("lp", ())),
        "hand_codes": sorted(c["code"] for c in z["hand"]),
        "field_entries": [
            {"code": c["code"], "seq": c["sequence"], "pos": c["position"],
             "disabled": bool(c.get("disabled")),
             "overlays": [o["code"] for o in c.get("overlays", ())]}
            for c in z["mzone"]],
        "szone_codes": sorted(c["code"] for c in z["szone"]),
        "grave_codes": sorted(c["code"] for c in z["grave"]),
        "removed_codes": sorted(c["code"] for c in z["removed"]),
        "extra_codes": sorted(c["code"] for c in z["extra"]),
        "deck_count": len(snap.get("deck_order", [[], []])[self_player]),
        "hand_count": len(z["hand"]), "field_count": len(z["mzone"]),
        "szone_count": len(z["szone"]), "grave_count": len(z["grave"]),
        "removed_count": len(z["removed"]), "extra_count": len(z["extra"]),
        "opponent_hand_codes": sorted(c["code"] for c in opp["hand"]),
        "opponent_hand_count": len(opp["hand"]),
        "opponent_field_codes": sorted(c["code"] for c in opp["mzone"]),
        "opponent_szone_codes": sorted(c["code"] for c in opp["szone"]),
        "normal_summon_activity": list(
            snap.get("normal_summon_activity", (0, 0))),
        "restrictions": snap.get("restrictions"),
    }


def snapshot_delta(pre, post, self_player=0):
    if pre is None or post is None:
        return None
    a, b = _own_cards(pre, self_player), _own_cards(post, self_player)
    moved = []
    for fid, info in a.items():
        if fid in b and b[fid]["zone"] != info["zone"]:
            moved.append({"code": info["code"], "from": info["zone"],
                          "to": b[fid]["zone"]})
        elif fid not in b:
            moved.append({"code": info["code"], "from": info["zone"],
                          "to": "left"})
    for fid, info in b.items():
        if fid not in a:
            moved.append({"code": info["code"], "from": "new", "to": info["zone"]})
    accessed = sorted({
        info["code"] for fid, info in a.items()
        if info["zone"] in ("deck", "extra")
        and (fid not in b or b[fid]["zone"] != info["zone"])})
    added = {}
    removed = {}
    for zone in ("hand", "mzone", "szone", "grave", "removed", "extra", "deck"):
        ac = sorted(i["code"] for i in a.values() if i["zone"] == zone)
        bc = sorted(i["code"] for i in b.values() if i["zone"] == zone)
        added[zone] = _multiset_sub(bc, ac)
        removed[zone] = _multiset_sub(ac, bc)
    overlay_before, overlay_after = _overlay_codes(a), _overlay_codes(b)
    new_field = added["mzone"]
    new_szone = added["szone"]
    new_hand = added["hand"]
    new_grave = added["grave"]
    new_overlay = _multiset_sub(overlay_after, overlay_before)
    resource_gain = (len(new_field) + len(new_szone) + len(new_hand)
                     + len(new_grave) + len(new_overlay))
    return {
        "moved": moved, "accessed_codes": accessed,
        "added": added, "removed": removed,
        "new_field_codes": new_field, "new_szone_codes": new_szone,
        "new_hand_codes": new_hand, "new_grave_codes": new_grave,
        "new_overlay_codes": new_overlay,
        "new_zone_counts": {
            "field": len(new_field), "szone": len(new_szone),
            "hand": len(new_hand), "grave": len(new_grave),
            "overlay": len(new_overlay)},
        "deck_delta": len(b.get("deck", {})) - len(a.get("deck", {})),
        "resource_gain": resource_gain,
        "resource_gain_non_grave": (len(new_field) + len(new_szone)
                                    + len(new_hand) + len(new_overlay)),
        "hand_count_delta": len(post["zones"][str(self_player)]["hand"])
        - len(pre["zones"][str(self_player)]["hand"]),
    }


def _overlay_codes(cards):
    out = []
    for i in cards.values():
        if i["zone"] == "overlay":
            out.append(i["code"])
    return sorted(out)


def _multiset_sub(xs, ys):
    out = list(ys)
    res = []
    for x in xs:
        if x in out:
            out.remove(x)
        else:
            res.append(x)
    return res


def activated_delta(pre_activated, post_activated):
    a = {tuple(x) for x in (pre_activated or ())}
    b = {tuple(x) for x in (post_activated or ())}
    return [list(x) for x in sorted(b - a)]


def incremental_summary(pre_snap, post_snap, pre_activated, post_activated,
                        self_player=0):
    delta = snapshot_delta(pre_snap, post_snap, self_player)
    new_actions = activated_delta(pre_activated, post_activated)
    opp_hand = (post_snap["zones"][str(1 - self_player)]["hand"]
                if post_snap else [])
    remaining_ht = sorted({c["code"] for c in opp_hand} & set(HAND_TRAPS))
    return {
        "new_actions": new_actions,
        "new_action_count": len(new_actions),
        "delta": delta,
        "new_resource_gain": (delta or {}).get("resource_gain", 0),
        "new_cards_moved": len((delta or {}).get("moved", ())),
        "opponent_remaining_hand_traps": remaining_ht,
        "opponent_remaining_hand_count": len(opp_hand),
        "post_available_opponent_hand": sorted(c["code"] for c in opp_hand),
    }
