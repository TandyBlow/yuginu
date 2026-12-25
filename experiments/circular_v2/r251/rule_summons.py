"""Game-rule actions: normal summon, set, and link/synchro/xyz extra summons."""
from . import cards as C
from . import materials as MT
from . import procedures as P
from . import state as ST


def normal_summon(s, cid):
    if s["normal_used"] or len(s["mzone"]) >= 5:
        return None
    if not C.is_monster(cid) or C.is_extra(cid) or C.level(cid) > 4:
        return None
    if not ST.in_zone(s, cid, "HAND"):
        return None
    ns = ST.clone(s)
    _remove_hand(ns, cid)
    ST.add_to(ns, "MZONE", cid, normal=True)
    ns["normal_used"] = True
    ST.add_event(ns, "EVENT_SUMMON_SUCCESS", cid)
    ST.add_event(ns, "EVENT_NORMAL_SUMMON", cid)
    ST.add_event(ns, "EVENT_SUMMON", cid)
    ns["steps"].append({"action": "rule:normal_summon", "card": cid})
    return ns


def set_card(s, cid):
    if not ST.in_zone(s, cid, "HAND") or len(s["szone"]) >= 5:
        return None
    if not (C.is_spell(cid) or C.is_trap(cid)) or C.is_extra(cid):
        return None
    ns = ST.clone(s)
    _remove_hand(ns, cid)
    ST.add_to(ns, "SZONE", cid, set_turn=ns["turn"])
    ST.add_event(ns, "EVENT_SET", cid)
    ns["steps"].append({"action": "rule:set", "card": cid})
    return ns


def _remove_hand(ns, cid):
    ST.remove_one(ns, "HAND", cid)


def _pop_entry(ns, entry):
    for i, x in enumerate(ns["mzone"]):
        if x is entry:
            ns["mzone"].pop(i)
            for m in x.get("mats") or ():
                ST.add_to(ns, "GRAVE", m)
            return True
    return False


def rule_summons(s, limit=6):
    """Return legal game-rule extra-deck summons from current field."""
    if len(s["mzone"]) >= 6:
        return []
    pool = list(s["mzone"])
    out = []
    for cid in sorted(s["extra"]):
        if s["extra"][cid] <= 0:
            continue
        spec = P.procedure(int(cid))
        kind = spec.get("kind")
        if kind not in ("link", "synchro", "xyz"):
            continue
        res = MT.check(cid, pool, limit=3, spec=spec)
        if not res.get("legal"):
            continue
        for combo in (res.get("combinations") or ())[:2]:
            out.append({"target": int(cid), "kind": kind,
                        "materials": combo})
    return out


def apply_extra_summon(s, move):
    target = int(move["target"])
    kind = move["kind"]
    combo = move["materials"]
    idxs = []
    for e in combo:
        idx = next((i for i, x in enumerate(s["mzone"])
                    if x is e and i not in idxs), None)
        if idx is None:
            idx = next((i for i, x in enumerate(s["mzone"])
                        if x["cid"] == e["cid"] and i not in idxs), None)
        if idx is None:
            return None
        idxs.append(idx)
    ns = ST.clone(s)
    mats = []
    for i in sorted(idxs, reverse=True):
        x = ns["mzone"].pop(i)
        mats.append(x["cid"])
        ST.add_event(ns, "EVENT_BE_MATERIAL", x["cid"])
        for m in x.get("mats") or ():
            ST.add_to(ns, "GRAVE", m)
    if kind == "xyz":
        ST.add_to(ns, "MZONE", target, mats=list(mats))
    else:
        ST.add_to(ns, "MZONE", target)
        for m in mats:
            ST.add_to(ns, "GRAVE", m)
    ST.add_event(ns, "EVENT_SPSUMMON_SUCCESS", target)
    ST.add_event(ns, "EVENT_SPSUMMON", target)
    ev = {"link": "EVENT_LINK_SUMMON", "synchro": "EVENT_SYNC_SUMMON",
          "xyz": "EVENT_XYZ_SUMMON"}[kind]
    ST.add_event(ns, ev, target)
    ns["steps"].append({"action": "rule:extra_summon:" + kind,
                        "target": target, "materials": mats})
    return ns
