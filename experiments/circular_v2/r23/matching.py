"""Zone/card candidate matching for the R23 local simulator."""
from itertools import combinations

from . import identity as ID
from .state import find_inst, remove_inst, put_in_zone

_ZONES = ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
          "removed")


def inst_matches(inst, filt):
    return ID.match_filter(inst["ident"], filt or {})


def _owner_lists(state, owner, zone):
    if owner in ("self", "any"):
        if zone in _ZONES:
            yield "self", getattr(state, zone)
        if zone == "mzone":
            yield "self", state.emz
    if owner in ("opp", "any"):
        if zone in ("mzone", "szone", "grave", "removed", "hand"):
            yield "opp", state.opp.get(zone, [])
        if zone == "mzone":
            yield "opp", state.opp.get("emz", [])


def candidates(state, zones, owner, filt, exclude_uid=None):
    """Return candidate descriptors: ('inst', inst) / ('deck', cid) /
    ('extra', cid)."""
    out = []
    zones = list(zones or ())
    for zset in ([zones] if zones else [["hand", "mzone", "emz", "szone",
                                          "grave", "removed", "deck",
                                          "extra"]]):
        for z in zset:
            if z in ("deck", "extra"):
                pool = getattr(state, z)
                for cid, n in sorted(pool.items()):
                    if n <= 0:
                        continue
                    ident = ID.identity(cid)
                    if ID.match_filter(ident, filt or {}):
                        out.append((z, int(cid)))
                continue
            for _, lst in _owner_lists(state, owner, z):
                for inst in lst:
                    if exclude_uid is not None and \
                            inst["uid"] == exclude_uid:
                        continue
                    if inst_matches(inst, filt):
                        out.append(("inst", inst))
    return out


def count_candidates(state, zones, owner, filt, exclude_uid=None):
    out = candidates(state, zones, owner, filt, exclude_uid)
    n = 0
    for kind, val in out:
        if kind == "inst":
            n += 1
        else:
            n += getattr(state, kind).get(val, 0)
    return n


def take_combinations(state, zones, owner, filt, min_count, exclude_uid=None,
                      cap=4):
    """Return up to cap lists of descriptors totalling min_count cards."""
    raw = candidates(state, zones, owner, filt, exclude_uid)
    units = []
    for kind, val in raw:
        if kind == "inst":
            units.append((kind, val))
        else:
            pool = getattr(state, kind)
            take = min(pool.get(val, 0), max(1, min_count))
            units.extend([(kind, val)] * take)
    out, seen = [], set()
    if min_count <= 1:
        for u in units:
            key = _desc_key(u)
            if key not in seen:
                seen.add(key)
                out.append([u])
                if len(out) >= cap:
                    break
        return out
    for comb in combinations(range(len(units)), min_count):
        sel = [units[i] for i in comb]
        key = tuple(sorted(_desc_key(u) for u in sel))
        if key in seen:
            continue
        # deck copies may only repeat if the pool has enough copies
        if not _valid_counts(state, sel):
            continue
        seen.add(key)
        out.append(sel)
        if len(out) >= cap:
            break
    return out


def _desc_key(u):
    kind, val = u
    return (kind, val["uid"] if kind == "inst" else val)


def _valid_counts(state, sel):
    need = {}
    for kind, val in sel:
        if kind != "inst":
            need[(kind, val)] = need.get((kind, val), 0) + 1
    for (kind, val), n in need.items():
        if getattr(state, kind).get(val, 0) < n:
            return False
    return True


def desc_ident(desc):
    kind, val = desc
    if kind == "inst":
        return val["ident"]
    return ID.identity(val)


def desc_uid(desc):
    return desc[1]["uid"] if desc[0] == "inst" else None


def move_desc(state, desc, to_zone, prov="sent", faceup=True,
              owner="self"):
    kind, val = desc
    if kind == "inst":
        _, inst = remove_inst(state, val["uid"])
        if inst is None:
            return None
        inst["prov"] = prov
        inst["faceup"] = faceup
        inst["enter_turn"] = state.turn
        put_in_zone(state, inst, to_zone, owner)
        return inst
    pool = getattr(state, kind)
    if pool.get(val, 0) <= 0:
        return None
    pool[val] -= 1
    inst = state.new_inst(val, prov=prov, faceup=faceup)
    inst["origin_extra"] = (kind == "extra")
    put_in_zone(state, inst, to_zone, owner)
    return inst


def event(subject=None, etype="", **extra):
    if subject is not None:
        extra.setdefault("subject_uid", subject.get("uid"))
        extra.setdefault("subject_cid", subject.get("cid"))
        extra.setdefault("subject_ident", subject.get("ident"))
    extra["type"] = etype
    return extra
