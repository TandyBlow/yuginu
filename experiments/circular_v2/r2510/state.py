"""Explicit resource state S=(D,H,F,G,B,X,U,L,E,T,Q) for R25.10."""
from .state_core import (MAX_OPENING, ZONE_NAMES, ZONES, add_deck_req,
                         add_extra_req, add_slot, clone, consume, move_card,
                         new_state, opening_size, spend_existing_slot,
                         spend_generic_slot)

def match_entity(ent, flt, exclude=()):
    from . import semantics as SM
    if ent.get("cid") is not None:
        return int(ent["cid"]) not in set(exclude) and SM.filter_match(
            ent["cid"], flt or {})
    ef = ent.get("filter") or {}
    if not flt or not ef:
        return True
    # symbolic filter must be at least as specific as requested
    return _filter_subset(ef, flt)


def _filter_subset(a, b):
    """True when every card matching filter a also matches filter b."""
    if not b:
        return True
    if not a:
        return False
    for k in ("codes", "not_codes", "setcards", "type_groups", "race_groups",
              "attr_groups", "level_eq", "level_min", "level_max", "rank_eq",
              "link_eq", "tuner", "wrapped", "abilities"):
        if k not in b:
            continue
        if k not in a:
            return False
        av, bv = a[k], b[k]
        if isinstance(bv, list) and k in ("codes", "setcards"):
            if not set(bv) <= set(av if isinstance(av, list) else []):
                return False
        elif av != bv:
            return False
    return True

from .state_match import (all_zone_entities, bind_slot, canonical_key,
                          consume_matching, count_matching, mark_slot_spent,
                          matching_in, serialize, zone_counter_name)
