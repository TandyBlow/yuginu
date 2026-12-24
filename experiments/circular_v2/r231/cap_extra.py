"""Extra-deck effectful check and terminal resource scanning."""
from experiments.circular_v2.r23 import demands as DM
from experiments.circular_v2.r23 import extra as EX
from experiments.circular_v2.r23 import state as ST

from . import patches
from .cap_common import (EFFECTIVE_SUPPLY, TERMINAL_SUPPLY, ZONES_FIELD,
                         _has_kind, _sem, _usable_effect)


def _extra_effectful(state, cid):
    cs = _sem(cid)
    if not DM.summon_allowed(state, cs.get("identity") or {}, "extra"):
        return None
    if not patches._fusion_allowed(state, cid):
        return None
    mats = cs.get("materials")
    if not mats or not mats.get("parts"):
        return None
    sets = EX.material_sets(state, cid, mats, limit=2)
    if not sets:
        return None
    effs = cs.get("effects") or []
    for combo in sets:
        s2 = state.clone()
        ok = True
        for inst in combo:
            z, x = ST.find_inst(s2, inst["uid"])
            if x is None:
                ok = False
                break
            setattr(s2, z, [y for y in getattr(s2, z) if y["uid"] != x["uid"]])
            if not x.get("token"):
                s2.grave.append(x)
        if not ok:
            continue
        ex_inst = s2.new_inst(cid, prov="extra_summoned", faceup=True)
        ex_inst["origin_extra"] = True
        if len(s2.mzone) < 5:
            s2.mzone.append(ex_inst)
        elif len(s2.emz) < 1:
            s2.emz.append(ex_inst)
        else:
            continue
        has_effect = False
        ex_desc = (cs.get("identity") or {}).get("desc") or ""
        for e in effs:
            k = e.get("kind")
            ezs = set(e.get("zones") or ())
            on_field_zone = (not ezs) or bool(ezs & {"mzone", "emz"})
            if k in ("field", "continuous", "single", "passive"):
                if on_field_zone and (e.get("supplies") or e.get("locks")
                                      or "对方不能" in ex_desc):
                    has_effect = True
                    break
                continue
            if e.get("trigger_like"):
                evs = set(e.get("trigger_events") or ())
                on_field_trigger = bool(
                    {"SPSUMMON_SUCCESS", "SUMMON_SUCCESS"} & evs) or \
                    bool(ezs & {"mzone", "emz"})
                if on_field_trigger and _has_kind(
                        e, EFFECTIVE_SUPPLY | TERMINAL_SUPPLY):
                    has_effect = True
                    break
            if e.get("active") and on_field_zone and \
                    _usable_effect(s2, e, ex_inst) and (
                        _has_kind(e, EFFECTIVE_SUPPLY | TERMINAL_SUPPLY)
                        or not (e.get("demands") or [])):
                has_effect = True
                break
        if has_effect:
            return {"cid": int(cid), "materials": [x["uid"] for x in combo],
                    "has_effect": True}
    return None


def terminal_resources(state):
    out = []
    for z in ZONES_FIELD:
        for inst in getattr(state, z):
            if inst.get("token") or inst.get("cid", 0) <= 0:
                continue
            if not inst.get("faceup") and z in ("mzone", "emz"):
                continue
            cs = _sem(inst["cid"])
            cdesc = (cs.get("identity") or {}).get("desc") or ""
            for e in cs.get("effects") or ():
                kind = e.get("kind")
                ezs = e.get("zones") or []
                if ezs and z not in ezs:
                    continue
                if kind == "trigger_like":
                    continue
                if ("不能作为" in cdesc or "不能攻击" in cdesc) and \
                        all(s.get("kind") == "interaction"
                            for s in e.get("supplies") or ()):
                    continue
                if kind in ("field", "continuous", "single", "passive"):
                    if any(s.get("kind") in TERMINAL_SUPPLY
                           for s in e.get("supplies") or ()):
                        out.append({"cid": inst["cid"], "zone": z,
                                    "eid": e.get("eid"),
                                    "reason": "passive"})
                elif e.get("active"):
                    if any(s.get("kind") in TERMINAL_SUPPLY
                           for s in e.get("supplies") or ()) and \
                            _usable_effect(state, e, inst):
                        out.append({"cid": inst["cid"], "zone": z,
                                    "eid": e.get("eid"),
                                    "reason": "active"})
    return out
