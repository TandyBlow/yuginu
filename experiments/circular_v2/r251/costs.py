"""Card matching and cost-clause candidate checks."""
from . import cards as C
from . import filters as F
from . import state as ST

_OPP_KEY = {"HAND": "hand", "MZONE": "mzone", "SZONE": "szone",
            "ONFIELD": "mzone", "GRAVE": "grave", "DECK": "deck",
            "EXTRA": "extra", "REMOVED": "removed"}


def matches(cid, filt):
    return F.match(C.meta(int(cid)), filt or {})


def _opp_count(s, zones):
    m = s["opp"]
    if "ONFIELD" in zones:
        return m.get("mzone", 0) + m.get("szone", 0)
    return sum(m.get(_OPP_KEY.get(z, z.lower()), 0) for z in zones)


def _cands(s, owner, zones, filt, exclude=None, limit=12):
    out = []
    seen = set()
    if owner == "opponent":
        if _opp_count(s, zones) > 0:
            return ["<opp>"]
        return []
    for z in zones:
        for cid in ST.zones_of(s, z, "self"):
            if cid == exclude or cid in seen:
                continue
            if matches(cid, filt):
                seen.add(cid)
                out.append(cid)
                if len(out) >= limit:
                    return out
    return out


def _source_zones(action):
    zs = []
    for p in action.get("P") or ():
        if p.get("k") == "self_zone":
            zs.extend(p.get("zones") or ())
    return zs


def _source_present(s, cid, action):
    zs = _source_zones(action)
    if not zs:
        zs = ["HAND", "MZONE", "GRAVE", "SZONE", "REMOVED", "EXTRA"]
    return any(ST.in_zone(s, cid, z) for z in zs), zs


def check_cost(s, cid, clause, exclude_source=True, src_zones=None):
    cost = clause.get("cost")
    zones = list(clause.get("zones") or [])
    filt = clause.get("filter") or {}
    if clause.get("self") and not zones and src_zones:
        zones = list(src_zones)
    if cost in ("banish_self", "send_self_to_grave") or (
            clause.get("self") and cost in ("release", "send_to_grave",
                                            "banish", "discard")):
        ok, zs = _source_present(s, cid, {"P": [{"k": "self_zone", "zones": zones}]})
        if cost in ("banish_self", "send_self_to_grave") and ok:
            return True, [{"cid": cid, "zone": zs[0]}]
        if ok:
            z = next((zz for zz in zones if ST.in_zone(s, cid, zz)), zs[0])
            return True, [{"cid": cid, "zone": z}]
        return False, []
    if clause.get("self") and cost == "release":
        return False, []
    if cost == "detach":
        for x in s["mzone"]:
            if x["cid"] == cid and x.get("mats"):
                return True, [{"cid": x["mats"][0], "zone": "MATERIAL"}]
        return False, []
    if cost == "remove_counter":
        for x in s["mzone"]:
            if x["cid"] == cid and x.get("counters", 0) > 0:
                return True, [{"cid": cid, "zone": "COUNTER"}]
        return False, []
    if not zones:
        zones = ["HAND", "ONFIELD"]
    ex = cid if exclude_source else None
    cands = _cands(s, "self", zones, filt, exclude=ex)
    if not cands:
        return False, []
    return True, [{"cid": x, "zone": _where(s, x, zones)} for x in cands[:4]]


def _where(s, cid, zones):
    for z in zones:
        if ST.in_zone(s, cid, z):
            return z
    return zones[0]
