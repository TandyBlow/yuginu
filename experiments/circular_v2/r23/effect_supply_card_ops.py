"""Supply handlers for search, summon and board-card operations."""
from . import effect_util as U
from .effect_supply_match import _exists_for


def _emit_card_op(b, o, eff, name, tgt, f, zones, owner, desc, alt):
    meta = b.fresh_meta
    if name == "search":
        ex = _exists_for(meta, zones or ["deck"], f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["deck"]
        if ex and not zones:
            zz = ex["zone"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        b.add({"kind": "search", "filter": f, "zones": zz or ["deck"],
               "owner": owner, "count": max(1, int(tgt.get("min_count") or 1)),
               "alt": alt, "to": "hand"})
        return True
    if name == "to_hand":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["grave"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        k = "search" if "deck" in zz else "to_hand"
        b.add({"kind": k, "filter": f, "zones": zz, "owner": owner,
               "count": max(1, int(tgt.get("min_count") or 1)),
               "alt": alt, "to": "hand"})
        return True
    if name == "special_summon":
        self_summon = bool(tgt.get("self_card")) or (
            tgt.get("call") == "handler" and owner == "self")
        if self_summon:
            b.add({"kind": "self_summon", "filter": {}, "owner": "self",
                   "count": 1, "alt": None, "from_self": True,
                   "activation_zones": U.zones_from(
                       b.meta.get("self_locs") or []) or
                   [z for z in (eff.get("ranges") or [])]})
            return True
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["hand", "deck", "grave"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        cnt = 1
        if "最多" in desc or "只以上" in desc:
            cnt = max(1, U.text_max_count(desc, 1))
        b.add({"kind": "summon", "filter": f, "zones": zz, "owner": owner,
               "count": cnt, "alt": alt, "to": "mzone",
               "text": desc[:120]})
        return True
    if name == "create_token":
        cnt = U.text_max_count(desc, 1)
        b.add({"kind": "tokens", "filter": {}, "owner": "self",
               "count": cnt, "alt": alt, "to": "mzone"})
        return True
    if name == "send_to_grave":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["deck", "hand", "mzone"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        cnt = 1
        if "最多" in desc:
            cnt = max(1, U.text_max_count(desc, 1))
        b.add({"kind": "send_to_grave", "filter": f, "zones": zz,
               "owner": owner, "count": cnt, "alt": alt,
               "to": "grave"})
        return True
    if name == "destroy":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["mzone", "szone"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        cnt = U.text_max_count(desc, 1) if "最多" in desc else 1
        b.add({"kind": "destroy", "filter": f, "zones": zz,
               "owner": owner if owner != "self" else "any",
               "count": cnt, "alt": alt})
        return True
    if name == "banish":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["mzone", "szone"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        b.add({"kind": "banish", "filter": f, "zones": zz, "owner": owner,
               "count": 1, "alt": alt, "to": "removed"})
        return True
    if name == "to_deck":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["mzone", "hand", "grave"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        b.add({"kind": "to_deck", "filter": f, "zones": zz, "owner": owner,
               "count": 1, "alt": alt, "to": "deck"})
        return True
    if name == "release":
        b.add({"kind": "release", "filter": f, "zones": ["mzone"],
               "owner": "self", "count": 1, "alt": alt})
        return True
    return False
