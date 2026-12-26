"""Explicit generic capability predicates G over R25.8 states/traces."""
from experiments.circular_v2.r258 import cardinfo as CI
from experiments.circular_v2.r258 import handtrap as HT

PREDICATES = (
    "has_field_body", "field_ge_2", "field_ge_3", "has_synchro", "has_xyz",
    "has_fusion", "has_link", "usable_negates_ge1", "usable_negates_ge2",
    "has_hand_resource", "hand_ge_2", "has_gy_resource",
    "extra_deck_resource", "retained_starter", "has_field_effect_card",
    "has_protection_or_lock",
)


def _negate_cap(code):
    try:
        c = HT.capability(code)
    except Exception:
        return False
    r = c.get("resolution") or {}
    return bool(r.get("negate_activation") or r.get("negate_effect") or
                r.get("negate_summon"))


def _interaction_cap(code):
    try:
        c = HT.capability(code)
    except Exception:
        return False
    r = c.get("resolution") or {}
    return bool(_negate_cap(code) or r.get("destroy") or r.get("banish") or
                r.get("lock") or r.get("release") or r.get("bounce") or
                r.get("gy_disruption"))


def capability_set(state, player=0, starter_codes=None):
    pl = state["players"][str(player)]
    field = [e for e in pl["mzone"] if not e.get("token")]
    szone = list(pl["szone"])
    all_field = field + szone + list(pl["extra_faceup"])
    types = lambda e, mask: bool(CI.type_bits(e["code"]) & mask)
    neg_cards = [e for e in all_field if not e.get("disabled") and
                 _negate_cap(e["code"])]
    field_effect = [e for e in all_field if _interaction_cap(e["code"])]
    prot_lock = [e for e in all_field if _interaction_cap(e["code"]) and (
        (HT.capability(e["code"]).get("resolution") or {}).get("lock") or
        (HT.capability(e["code"]).get("resolution") or {}).get("protection"))]
    hand_codes = [e["code"] for e in pl["hand"]]
    if starter_codes is None:
        retained = None
    else:
        ss = set(int(x) for x in starter_codes)
        retained = any(c in ss for c in hand_codes)
    preds = {
        "has_field_body": len(field) >= 1,
        "field_ge_2": len(field) >= 2,
        "field_ge_3": len(field) >= 3,
        "has_synchro": any(types(e, CI.T_SYNCHRO) for e in all_field),
        "has_xyz": any(types(e, CI.T_XYZ) for e in all_field),
        "has_fusion": any(types(e, CI.T_FUSION) for e in all_field),
        "has_link": any(types(e, CI.T_LINK) for e in all_field),
        "usable_negates_ge1": len(neg_cards) >= 1,
        "usable_negates_ge2": len({(e["code"], e.get("fid")) for e in neg_cards}) >= 2,
        "has_hand_resource": len(pl["hand"]) >= 1,
        "hand_ge_2": len(pl["hand"]) >= 2,
        "has_gy_resource": len(pl["grave"]) >= 1,
        "extra_deck_resource": len(pl["extra"]) >= 1,
        "retained_starter": retained,
        "has_field_effect_card": len(field_effect) >= 1,
        "has_protection_or_lock": len(prot_lock) >= 1,
    }
    return {
        "predicates": preds,
        "field_codes": sorted(e["code"] for e in field),
        "szone_codes": sorted(e["code"] for e in szone),
        "gy_codes": sorted(e["code"] for e in pl["grave"]),
        "hand_codes": sorted(hand_codes),
        "hand_count": len(pl["hand"]),
        "gy_count": len(pl["grave"]),
        "overlay_count": sum(len(e.get("overlays") or ()) for e in pl["mzone"]),
        "lp": pl["lp"],
        "negate_cards": [e["code"] for e in neg_cards],
        "field_signature": sorted((e["code"], e.get("fid")) for e in field),
    }


def summary_set(cap):
    return {k: v for k, v in cap["predicates"].items() if v is True}
