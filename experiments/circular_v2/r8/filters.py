"""Generic card-filter matching against card DB rows."""
from .core import TYPE_LINK, TYPE_TUNER, decode_level
from .filter_consts import (ATTR_BITS, LOCATION_BITS, RACE_BITS, TYPE_BITS)
from .filter_parse import _bits, analyze_filter_text, filter_is_empty

__all__ = ["ATTR_BITS", "LOCATION_BITS", "RACE_BITS", "TYPE_BITS",
           "analyze_filter_text", "filter_is_empty", "card_matches_filter"]


def card_matches_filter(db, filt, exclude_code=None, actor_db=None, seq=None):
    """Match a card DB row against an extracted filter dict."""
    db = db or {}
    filt = filt or {}
    if filt.get("any_of"):
        return any(card_matches_filter(db, sub, exclude_code=exclude_code,
                                       actor_db=actor_db, seq=seq)
                   for sub in filt["any_of"])
    if seq is not None:
        if filt.get("sequence_eq") and int(seq) not in [
                int(x) for x in filt["sequence_eq"]]:
            return False
        if filt.get("sequence_ne") and int(seq) in [
                int(x) for x in filt["sequence_ne"]]:
            return False
    cid = int(db.get("id", 0))
    typ = int(db.get("type", 0))
    if exclude_code is not None and cid == int(exclude_code):
        if filt.get("not_self") or filt.get("code_eq") is not None:
            return False
    if filt.get("code_eq") is not None and cid != int(filt["code_eq"]):
        return False
    if cid in (filt.get("not_codes") or ()):
        return False
    if filt.get("setcards"):
        sc = int(db.get("setcode", 0))
        if not any((sc & s) == s for s in filt["setcards"]):
            return False
    for tm in filt.get("type_masks") or ():
        mask = int(tm["mask"])
        if tm.get("all"):
            if (typ & mask) != mask:
                return False
        elif (typ & mask) == 0:
            return False
    rb = int(filt.get("race_bits") or 0)
    if rb and (int(db.get("race", 0)) & rb) == 0:
        return False
    ab = int(filt.get("attribute_bits") or 0)
    if ab and (int(db.get("attribute", 0)) & ab) == 0:
        return False
    lrb = int(filt.get("link_race_bits") or 0)
    if lrb and (int(db.get("race", 0)) & lrb) == 0:
        return False
    ltb = int(filt.get("link_type_bits") or 0)
    if ltb and (typ & ltb) == 0:
        return False
    lv = decode_level(db)
    has_level_query = any(filt.get(k) is not None for k in
                          ("level_max", "level_min", "level_eq"))
    if has_level_query and (typ & (0x800000 | 0x4000000)):
        return False
    if filt.get("level_max") is not None and lv > int(filt["level_max"]):
        return False
    if filt.get("level_min") is not None and lv < int(filt["level_min"]):
        return False
    if filt.get("level_eq") is not None and lv != int(filt["level_eq"]):
        return False
    if filt.get("link_max") is not None:
        if not (typ & TYPE_LINK) or lv > int(filt["link_max"]):
            return False
    if filt.get("link_min") is not None:
        if not (typ & TYPE_LINK) or lv < int(filt["link_min"]):
            return False
    if filt.get("attack_max") is not None and \
            int(db.get("atk", 0)) > int(filt["attack_max"]):
        return False
    if filt.get("attack_min") is not None and \
            int(db.get("atk", 0)) < int(filt["attack_min"]):
        return False
    if filt.get("attack_eq") is not None and \
            int(db.get("atk", 0)) != int(filt["attack_eq"]):
        return False
    if filt.get("summon_type_normal") and \
            db.get("normal_summoned") is False:
        return False
    if filt.get("is_tuner") and not (typ & TYPE_TUNER):
        return False
    if (filt.get("is_not_tuner") or filt.get("requires_non_tuner")) and \
            (typ & TYPE_TUNER):
        return False
    if filt.get("is_facedown"):
        return False
    if filt.get("is_continuous_spell"):
        if not ((typ & 0x2) and (typ & 0x20000)):
            return False
    if filt.get("is_continuous_trap"):
        if not ((typ & 0x4) and (typ & 0x20000)):
            return False
    if filt.get("attribute_diff") and actor_db is not None:
        if int(db.get("attribute", 0)) == int(actor_db.get("attribute", 0)):
            return False
    return True
