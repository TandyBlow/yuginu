"""Procedural effect handlers that generic move clauses cannot express."""
from itertools import combinations

from . import cards as C
from . import materials as MT
from . import state as ST

def handler_for(action):
    """Resolve procedural semantics from compiled hints/costs, never card ids."""
    hints = {e.get("call") for e in action.get("E") or ()
             if e.get("k") == "procedural_hint"}
    if {"SynchroSummon", "XyzSummon"} <= hints:
        return "graveyard_extra_summon"
    if "LinkSummon" in hints and any(
            c.get("cost") == "banish_self"
            for c in action.get("C") or ()):
        return "grave_link_summon"
    return None


def _mzone_free(s):
    return max(0, 5 - len(s["mzone"]))


def _pool_from_counter(counter):
    out = []
    for cid, n in counter.items():
        out.extend([{"cid": int(cid)}] * int(n))
    return out


def _superfactorial(s, action):
    free = min(_mzone_free(s), 3)
    if free <= 0:
        return []
    rf = next((r.get("filter") or {} for r in action.get("R") or ()
               if r.get("zones") and "GRAVE" in r["zones"]), {})
    grave = [c for c in ST.zones_of(s, "GRAVE", "self") if C.meta(c).get("setcode") is not None
             and C.in_setcode(c, 0x132)]
    grave = [c for c in grave if MT._ok({"cid": c}, rf, 0)]
    out = []
    for n in range(1, free + 1):
        for combo in combinations(sorted(set(grave)), n):
            pool = [{"cid": c} for c in combo]
            for xcid in sorted(s["extra"]):
                if s["extra"][xcid] <= 0 or not C.in_setcode(xcid, 0x132):
                    continue
                spec = MT.P.procedure(int(xcid))
                kind = spec.get("kind")
                if kind not in ("xyz", "synchro"):
                    continue
                res = MT.check(xcid, pool, limit=1, spec=spec)
                if res.get("legal"):
                    out.append({"branch": kind, "target": int(xcid),
                                "materials": list(combo)})
                    if len(out) >= 8:
                        return out
    return out


def _link_from_grave(s, action):
    rf = next((r.get("filter") or {} for r in action.get("R") or ()
               if "EXTRA" in (r.get("zones") or ())), {})
    pool = list(s["mzone"])
    out = []
    for xcid in sorted(s["extra"]):
        if s["extra"][xcid] <= 0:
            continue
        if not MT._ok({"cid": int(xcid)}, rf, 0):
            continue
        spec = MT.P.procedure(int(xcid))
        if spec.get("kind") != "link":
            continue
        res = MT.check(xcid, pool, limit=2, spec=spec)
        if res.get("legal"):
            for combo in res.get("combinations") or ():
                out.append({"branch": "link", "target": int(xcid),
                            "materials": combo})
                if len(out) >= 8:
                    return out
    return out


def outcomes(s, action):
    kind = handler_for(action)
    if kind == "graveyard_extra_summon":
        return _graveyard_extra_summon(s, action)
    if kind == "grave_link_summon":
        return _link_from_grave(s, action)
    return []


def _pop_entry(ns, entry):
    for i, x in enumerate(ns["mzone"]):
        if x is entry or x["cid"] == entry["cid"]:
            ns["mzone"].pop(i)
            for m in x.get("mats") or ():
                ST.add_to(ns, "GRAVE", m)
            return True
    return False


def apply_effect(ns, action, binding, choices):
    oc = choices.get("outcome")
    if oc is None:
        outs = outcomes(ns, action)
        if not outs:
            return False, "no_procedural_outcome"
        oc = outs[0]
    kind = handler_for(action)
    target = int(oc["target"])
    if ns["extra"].get(target, 0) <= 0:
        return False, "extra_absent"
    if kind == "graveyard_extra_summon":
        mats = list(oc["materials"])
        for c in mats:
            if not ST.in_zone(ns, c, "GRAVE"):
                return False, "material_absent"
            ST.remove_one(ns, "GRAVE", c)
            ST.add_event(ns, "EVENT_BE_MATERIAL", c)
        ST.remove_one(ns, "EXTRA", target)
        if oc["branch"] == "xyz":
            ST.add_to(ns, "MZONE", target, mats=mats)
        else:
            ST.add_to(ns, "MZONE", target)
            for c in mats:
                ST.add_to(ns, "DECK", c)
        ST.add_event(ns, "EVENT_SPSUMMON_SUCCESS", target)
        ST.add_event(ns, "EVENT_SPSUMMON", target)
        return True, "ok"
    if kind == "grave_link_summon":
        combo = oc["materials"]
        mats = []
        for entry in combo:
            if not _pop_entry(ns, entry):
                return False, "material_absent"
            mats.append(entry["cid"])
            ST.add_event(ns, "EVENT_BE_MATERIAL", entry["cid"])
        ST.remove_one(ns, "EXTRA", target)
        for m in mats:
            ST.add_to(ns, "GRAVE", m)
        ST.add_to(ns, "MZONE", target)
        ST.add_event(ns, "EVENT_SPSUMMON_SUCCESS", target)
        ST.add_event(ns, "EVENT_SPSUMMON", target)
        ST.add_event(ns, "EVENT_LINK_SUMMON", target)
        return True, "ok"
    return False, "unknown_handler"
