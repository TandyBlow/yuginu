"""Symbolic/concrete matching, canonical keys and serialization."""
from collections import Counter

from .state_core import ZONES, consume, opening_size


def matching_in(st, zone, flt, exclude=()):
    """List of concrete cid or symbolic entity indexes matching filter."""
    from . import semantics as SM
    if zone not in ZONES:
        return []
    from . import equip as EQ
    excl = set(int(x) for x in exclude or ())
    out = []
    for cid, n in st[zone].items():
        if n > 0 and cid not in excl and EQ.match_zone(st, zone, cid, flt):
            out.append(("cid", cid))
    for i, ent in enumerate(st["symbolic"][zone]):
        from . import state as _state
        if _state.match_entity(ent, flt or {}, excl):
            out.append(("sym", i))
    return out


def consume_matching(st, zone, flt, exclude=()):
    """Consume one concrete/symbolic entity matching filter; returns entity."""
    got = matching_in(st, zone, flt, exclude)
    if not got:
        return None
    kind, val = got[0]
    if kind == "cid":
        consume(st, zone, val, 1)
        return {"cid": val}
    ent = st["symbolic"][zone].pop(val)
    return {"symbolic": ent}


def mark_slot_spent(st, slot_id):
    for s in st["opening"]:
        if s["id"] == slot_id:
            s["spent"] = True
            s["symbolic"] = True
            return s
    return None


def bind_slot(st, slot_id, flt):
    if not flt:
        return
    s = mark_slot_spent(st, slot_id)
    if s is None:
        return
    if not s.get("filter"):
        s["filter"] = dict(flt)
        return
    merged = dict(s["filter"])
    for k, v in flt.items():
        if k in ("codes", "not_codes", "setcards", "abilities"):
            merged[k] = sorted(set(merged.get(k) or []) | set(v or []))
        elif k not in merged:
            merged[k] = v
    s["filter"] = merged


def count_matching(st, zone, cid=None, flt=None, exclude=()):
    if cid is not None:
        return int(st[zone].get(int(cid), 0))
    return len(matching_in(st, zone, flt or {}, exclude))


def all_zone_entities(st):
    out = []
    for z in ZONES:
        for cid, n in st[zone_counter_name(z)].items():
            for _ in range(n):
                out.append({"zone": z, "cid": int(cid), "sym": None})
        for e in st["symbolic"][z]:
            out.append({"zone": z, "cid": None, "sym": e})
    return out


def zone_counter_name(z):
    return z


def canonical_key(st):
    """State key for memoization (concrete + symbolic + opening + hopt)."""
    parts = []
    for z in ZONES:
        parts.append((z, tuple(sorted(st[z].items())),
                      tuple(sorted((tuple(sorted((e.get("filter") or {}).items(),
                                                 key=str)), e.get("slot"))
                                   for e in st["symbolic"][z]))))
    parts.append(tuple(sorted(st["hopt"].items())))
    parts.append(bool(st["normal_used"]))
    parts.append(tuple((s.get("cid"), str(s.get("filter")), s.get("spent"))
                       for s in st["opening"]))
    parts.append(tuple(st["events"]) if all(
        isinstance(e, str) for e in st["events"]) else str(st["events"]))
    fl = st.get("flags") or {}
    parts.append(str(fl.get("fired_triggers") or []))
    parts.append(str(sorted((fl.get("overlay") or {}).items())))
    return repr(parts)


def serialize(st):
    out = {}
    for k in ("opening", "hand", "field", "grave", "banished", "szone",
              "symbolic", "deck_req", "extra_req", "deck_roles", "extra_roles",
              "normal_used", "hopt", "steps", "reasons", "locks", "external",
              "notes", "depth", "flags", "trace"):
        v = st.get(k)
        out[k] = {str(a): int(b) for a, b in v.items()} if isinstance(v, Counter) \
            else v
    out["opening_size"] = opening_size(st)
    if isinstance(out.get("hand"), dict):
        out["hand"] = {str(a): int(b) for a, b in out["hand"].items()}
    for k in ("field", "grave", "banished", "szone"):
        out[k] = {str(a): int(b) for a, b in st[k].items()}
    return out
