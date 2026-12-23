"""Matching helpers: filters, restrictions, op destinations, actors."""
from . import v2_filters as F
from .retrieve_base import ROLE_FLIP, abs_role

_OP_DEST = {
    "to_hand": ("HAND",), "search": ("HAND",), "special_summon": ("MZONE",),
    "normal_summon": ("MZONE",), "set_szone": ("SZONE",),
    "place_field": ("SZONE", "FZONE"), "send_to_grave": ("GRAVE",),
    "banish": ("REMOVED",), "to_deck": ("DECK",), "destroy": ("GRAVE",),
    "release": ("GRAVE",), "discard": ("GRAVE",), "to_extra": ("EXTRA",),
    "create_token": ("MZONE",), "change_position": (),
    "control_change": (), "control_swap": (), "raise_event": (),
    "negate_summon": (), "negate_activation": (), "negate_effect": (),
    "negate_related_chain": (), "negate_attack": (), "grant_effect": (),
}


def loc_base(locs):
    return [str(x).replace("LOCATION_", "") for x in (locs or ())]


def abs_owner(owner, side):
    return abs_role(owner, side)


def filters_overlap(a, b):
    """Conservative: False only when provably disjoint constraints."""
    a = a or {}
    b = b or {}
    if F.filter_is_empty(a) or F.filter_is_empty(b):
        return True
    for gkey in ("type_groups",):
        for ga in a.get(gkey) or ():
            for gb in b.get(gkey) or ():
                if (ga["mask"] & gb["mask"]) == 0:
                    return False
                if ga.get("all") and (gb["mask"] & ~ga["mask"]):
                    return False
                if gb.get("all") and (ga["mask"] & ~gb["mask"]):
                    return False
    for gkey in ("race_groups", "attr_groups"):
        for ga in a.get(gkey) or ():
            for gb in b.get(gkey) or ():
                if (ga["bits"] & gb["bits"]) == 0:
                    return False
    ca, cb = a.get("codes") or [], b.get("codes") or []
    if ca and cb and not (set(ca) & set(cb)):
        return False
    for fld in ("level", "rank", "link", "attack", "defense"):
        amin, amax = a.get(fld + "_min"), a.get(fld + "_max")
        bmin, bmax = b.get(fld + "_min"), b.get(fld + "_max")
        if amin is not None and bmax is not None and amin > bmax:
            return False
        if bmin is not None and amax is not None and bmin > amax:
            return False
        if a.get(fld + "_eq") is not None:
            v = a[fld + "_eq"]
            if (bmin is not None and v < bmin) or \
                    (bmax is not None and v > bmax) or \
                    (b.get(fld + "_eq") is not None and
                     b[fld + "_eq"] != v):
                return False
        if b.get(fld + "_eq") is not None:
            v = b[fld + "_eq"]
            if (amin is not None and v < amin) or \
                    (amax is not None and v > amax):
                return False
    if a.get("tuner") is True and b.get("negated") and \
            "TYPE_TUNER" in b["negated"]:
        return False
    return True


def card_matches_filter(meta, filt):
    return F.match_filter(meta or {}, filt or {})


def has_restriction(card_json, name, scope="self_card"):
    for eff in card_json.get("effects") or ():
        for p in eff.get("provisions") or ():
            if p.get("kind") == "restriction" and p.get("name") == name:
                if not scope or p.get("scope") == scope:
                    return True
    for eff in card_json.get("effects") or ():
        for p in eff.get("provisions") or ():
            if p.get("kind") == "capability" and p.get("name") == name:
                if p.get("scope") == scope:
                    return True
    return False


def op_controller(prov, side):
    """Resolve an op provision's controller to absolute self/opponent."""
    ctrl = prov.get("controller") or prov.get("to") or \
        (prov.get("target") or {}).get("controller")
    if ctrl == "swap":
        return "swap"
    if ctrl in (None, "unknown"):
        return side
    return abs_role(ctrl, side)


def op_destination(prov, side):
    op = prov.get("op")
    locs = _OP_DEST.get(op, ())
    tgt = prov.get("target") or {}
    if op in ("place_field", "set_szone") and tgt.get("locations"):
        locs = tuple(loc_base(tgt.get("locations") or ()))
    if op == "to_extra" or tgt.get("to_extra"):
        locs = ("EXTRA",)
    ctrl = op_controller(prov, side)
    return locs, ctrl


def meta_matches_effect_targets(eff, meta):
    """Check card metadata against the effect's target-selection filters."""
    if not eff:
        return True
    for r in eff.get("requirements") or ():
        if r.get("kind") != "exists_card":
            continue
        if r.get("role") not in ("target", "target_select"):
            continue
        if r.get("owner") not in ("self", "unknown", None):
            continue
        filt = r.get("filter") or {}
        if F.filter_is_empty(filt):
            continue
        if not F.match_filter(meta or {}, filt):
            return False
    return True


def op_origin(prov, side):
    tgt = prov.get("target") or {}
    locs = loc_base(tgt.get("locations") or prov.get("from") or ())
    owner = tgt.get("owner")
    return locs, (abs_owner(owner, side) if owner else None)


def provider_actor(prov_actor, provider_side):
    """Effective absolute actor of a provision controlled by provider_side."""
    if prov_actor in ("self", "opponent"):
        return abs_role(prov_actor, provider_side)
    if prov_actor == "any":
        return "any"
    return None


def actor_ok(required_abs, prov_abs):
    return required_abs == "any" or prov_abs == "any" or \
        required_abs == prov_abs
