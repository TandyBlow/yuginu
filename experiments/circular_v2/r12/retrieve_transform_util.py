"""Transform location helpers."""
from . import retrieve_match as M

def _effect_selflocs(eff):
    locs = []
    for r in eff.get("requirements") or ():
        if r.get("kind") == "self_location":
            locs.extend(M.loc_base(r.get("locations") or ()))
    locs.extend(M.loc_base(eff.get("ranges") or ()))
    return sorted(set(locs))

def _origin_locs(tprov, op):
    tgt = tprov.get("target") or {}
    locs = M.loc_base(tgt.get("locations") or ())
    if locs:
        return locs
    if op == "special_summon":
        return ["HAND", "DECK", "EXTRA", "GRAVE", "REMOVED"]
    if op in ("to_hand", "search"):
        return ["HAND", "DECK"]
    return ["HAND"]

