"""Shared axis helpers."""
from . import profile_rules as R

"""Automatic tactical axis candidates from the resource graph (no card hardcoding)."""
from collections import defaultdict

from . import model as M, paths as P, profile as PR, profile_rules as R
from . import relations as REL

_ATTR = {"ATTRIBUTE_EARTH": "EARTH", "ATTRIBUTE_WATER": "WATER",
         "ATTRIBUTE_FIRE": "FIRE", "ATTRIBUTE_WIND": "WIND",
         "ATTRIBUTE_LIGHT": "LIGHT", "ATTRIBUTE_DARK": "DARK",
         "ATTRIBUTE_DIVINE": "DIVINE"}


def _aid(kind, cards, extra=""):
    return "ax_" + P.canonical_sha({"k": kind, "c": sorted(cards),
                                    "x": extra})[:12]


def _union_outputs(profiles, cards):
    real, cond = set(), set()
    for c in cards:
        p = profiles[c]
        real.update(p["outputs"]["realized"])
        cond.update(p["outputs"]["conditional"])
    return {"realized": sorted(real), "conditional": sorted(cond)}


def _ext_inputs(profiles, cards):
    out = []
    for c in cards:
        for n in profiles[c].get("needs") or ():
            if n["kind"] in ("reveal", "pay_cost", "require", "target",
                             "require_target", "consume", "slot"):
                out.append({"cid": c, "eid": n["eid"], "kind": n["kind"],
                            "owner": n["owner"], "zones": n["zones"],
                            "attrs": R.attr_names(n["filter"]),
                            "min_count": n["min_count"],
                            "condition": n["condition"]})
    return out


def _locks(profiles, cards):
    out = []
    for c in cards:
        for lk in profiles[c].get("all_locks") or ():
            out.append({"card": c, "lock": lk})
    return out


def _narrow_filter(flt):
    f = flt or {}
    if f.get("setcards") or f.get("codes") or f.get("race_groups") or \
            f.get("attr_groups") or f.get("level_min") is not None or \
            f.get("level_max") is not None or f.get("level_eq") is not None:
        return True
    for g in f.get("type_groups") or ():
        if int(g.get("mask") or 0) not in (0, 1):
            return True
    return False


def _narrow_supply(pp, eid):
    for s in pp.get("supplies") or ():
        if s["eid"] == eid and _narrow_filter(s["filter"]):
            return True
    return False
