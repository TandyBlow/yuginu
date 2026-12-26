"""Deterministic scoring helpers for P0/P1/P2 public policy choices."""
import hashlib

from experiments.circular_v2.r258 import handtrap as HT


def hash_key(*parts):
    raw = "|".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode()).hexdigest()


def cat_match(cid, etype):
    cap = HT.capability(cid)
    cats = set(cap.get("categories") or ())
    if not cap.get("handtrap_like"):
        return 0
    if etype == "opponent_chain_link":
        if cats & {"hand_activation_negate_activation",
                   "hand_activation_effect_negate", "gy_disruption"}:
            return 3
        if cats & {"destroy", "banish", "continuous_lock"}:
            return 2
        return 1
    if etype == "free_timing":
        if "self_special_or_indirect" in cats or "draw" in cats:
            return 2
        if "continuous_lock" in cats:
            return 1
        return 0
    return 1 if cap.get("interference_effect") else 0
