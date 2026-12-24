"""R17 search-algorithm helpers (kept separate from engine backend)."""
import hashlib
import marshal


def fast_state_digest(snap):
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
    return hashlib.sha1(marshal.dumps(key)).hexdigest()
