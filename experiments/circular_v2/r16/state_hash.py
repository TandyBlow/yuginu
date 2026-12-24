"""Canonical state digest and compact summaries from snap2."""
import hashlib
import json


def state_digest(snap):
    if not snap:
        return "none"
    key = {
        "tp": snap.get("turn_player"), "tc": snap.get("turn_count"),
        "ph": snap.get("phase"), "lp": snap.get("lp"),
        "dc": snap.get("deck_counts"), "z": snap.get("zones"),
        "ns": snap.get("normal_summon_activity"),
        "do": snap.get("deck_order"), "act": snap.get("activity"),
        "dyn": snap.get("dyn_effects"), "pe": snap.get("player_effects"),
        "fl": snap.get("flags"), "re": snap.get("restrictions"),
        "ch": snap.get("chain"), "be": snap.get("blocked_effects"),
        "ad": snap.get("atkdef"),
    }
    blob = json.dumps(key, sort_keys=True, separators=(",", ":"),
                      default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def public_snapshot(snap, viewer):
    """Hide private zones for public-information search."""
    if not snap:
        return snap
    out = dict(snap)
    out["zones"] = {}
    for p in (0, 1):
        z = snap["zones"][str(p)]
        nz = {}
        for name in ("hand", "mzone", "szone", "grave", "removed", "extra"):
            items = z.get(name, [])
            if name == "hand" and p != viewer:
                nz[name] = [{"code": 0, "sequence": i, "position": 10,
                             "disabled": False} for i in range(len(items))]
            elif name == "extra":
                nz[name] = [{"code": 0, "sequence": i, "position": 8,
                             "disabled": False} for i in range(len(items))]
            else:
                nz[name] = items
        out["zones"][str(p)] = nz
    out["deck_order"] = [[], []]
    return out


def _cards(snap, p, zone):
    return snap["zones"][str(p)][zone]


def summary2(snap):
    if not snap:
        return None
    out = {
        "turn": snap["turn_count"], "turn_player": snap["turn_player"],
        "phase": snap["phase"], "lp": list(snap["lp"]),
        "deck_counts": list(snap["deck_counts"]),
        "hand_counts": [len(_cards(snap, 0, "hand")),
                        len(_cards(snap, 1, "hand"))],
        "mzone": {}, "szone": {}, "grave": {}, "removed": {}, "extra": {},
    }
    for p in (0, 1):
        z = snap["zones"][str(p)]
        out["mzone"][str(p)] = [
            {"code": c["code"], "sequence": c["sequence"],
             "position": c["position"]} for c in z["mzone"]]
        out["szone"][str(p)] = [
            {"code": c["code"], "sequence": c["sequence"],
             "position": c["position"]} for c in z["szone"]]
        out["grave"][str(p)] = [c["code"] for c in z["grave"]]
        out["removed"][str(p)] = [c["code"] for c in z["removed"]]
        out["extra"][str(p)] = [c["code"] for c in z["extra"]]
    if snap.get("atkdef"):
        out["atkdef"] = snap["atkdef"]
    return out
