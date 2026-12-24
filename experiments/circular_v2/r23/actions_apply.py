"""Apply normalized R23 actions to cloned states."""
from . import demands as DM
from . import effect_parse as EP
from . import matching as M
from . import state as ST
from . import supplies as SUP
from .state import find_inst, put_in_zone
from .actions_common import _finalize, _mark_hopt, _post_place


def apply_action(state, act, cap=3):
    t = act["type"]
    if t == "skip_pending":
        s2 = state.clone()
        s2.pending = []
        return [s2]
    if t == "normal_summon":
        s2 = state.clone()
        uid = act["inst_uid"]
        z, inst = find_inst(s2, uid)
        if inst is None or z != "hand" or len(s2.mzone) >= 5:
            return []
        s2.hand = [x for x in s2.hand if x["uid"] != uid]
        inst["faceup"] = True
        inst["enter_turn"] = s2.turn
        inst["prov"] = "normal_summoned"
        s2.mzone.append(inst)
        if s2.normal_used == 0:
            s2.normal_used = 1
        else:
            s2.extra_normal = max(0, s2.extra_normal - 1)
        s2.events.append(M.event(inst, "SUMMON_SUCCESS",
                                 cause="normal_summon"))
        return [_finalize(s2)]
    if t == "activate_place":
        s2 = state.clone()
        uid = act["inst_uid"]
        z, inst = find_inst(s2, uid)
        if inst is None or z != "hand":
            return []
        fl = inst["ident"]["flags"]
        to_zone = "fzone" if fl.get("field_spell") else "szone"
        if to_zone == "fzone" and len(s2.fzone) >= 1:
            return []
        if to_zone == "szone" and len(s2.szone) >= 5:
            return []
        s2.hand = [x for x in s2.hand if x["uid"] != uid]
        inst["faceup"] = True
        getattr(s2, to_zone).append(inst)
        s2.events.append(M.event(inst, "ACTIVATE_FIELD"))
        return [_finalize(s2)]
    if t == "set_trap":
        s2 = state.clone()
        uid = act["inst_uid"]
        z, inst = find_inst(s2, uid)
        if inst is None or z != "hand" or len(s2.szone) >= 5:
            return []
        s2.hand = [x for x in s2.hand if x["uid"] != uid]
        inst["faceup"] = False
        inst["set_turn"] = s2.turn
        inst["ready_same_turn"] = False
        s2.szone.append(inst)
        s2.events.append(M.event(inst, "SET"))
        return [_finalize(s2)]
    if t == "extra_summon":
        s2 = state.clone()
        cid = int(act["cid"])
        if s2.extra.get(cid, 0) <= 0:
            return []
        mats = []
        for uid in act["uids"]:
            z, inst = find_inst(s2, uid)
            if inst is None or z not in ("mzone", "emz"):
                return []
            mats.append((z, inst))
        for z, inst in mats:
            setattr(s2, z, [x for x in getattr(s2, z)
                            if x["uid"] != inst["uid"]])
            if not inst.get("token"):
                inst["prov"] = "material"; inst["faceup"] = True
                s2.grave.append(inst)
                s2.events.append(M.event(inst, "TO_GRAVE", cause="material"))
        s2.extra[cid] -= 1
        inst = s2.new_inst(cid, prov="extra_summoned", faceup=True)
        inst["origin_extra"] = True
        inst["mat_count"] = len(mats)
        to_zone = act.get("to_zone") or ("emz" if len(s2.emz) < 1
                                         else "mzone")
        if to_zone == "emz" and len(s2.emz) >= 1:
            to_zone = "mzone"
        if to_zone == "mzone" and len(s2.mzone) >= 5:
            return []
        put_in_zone(s2, inst, to_zone)
        s2.flags.setdefault("extra_summoned", []).append(cid)
        s2.events.append(M.event(inst, "SPSUMMON_SUCCESS",
                                 cause="extra_summon"))
        return [_finalize(s2)]
    if t == "trigger":
        s2 = state.clone()
        pending = act.get("pending") or {}
        s2.pending = [p for p in s2.pending
                      if not (p.get("inst_uid") == pending.get("inst_uid")
                              and p.get("eid") == pending.get("eid")
                              and p.get("event_type") ==
                              pending.get("event_type"))]
        z, inst = find_inst(s2, act["inst_uid"])
        eff = next((e for e in EP.card_semantics(inst["cid"])["effects"]
                    if e.get("eid") == act["eid"]), None) if inst else None
        if inst is None or eff is None:
            return []
        hk = eff.get("hopt_key")
        if hk and hk in s2.hopt:
            return []
        _mark_hopt(s2, eff)
        old_pending = list(s2.pending)
        out = []
        for st in DM.satisfy_demands(s2, eff, inst, cap=cap):
            inst2 = find_inst(st, act["inst_uid"])[1] or inst
            for s3 in SUP.apply_supplies(st, eff, inst2, cap=cap):
                SUP.add_locks(s3, eff)
                s3 = _finalize(s3)
                s3.pending = old_pending + s3.pending
                out.append(s3)
        return out[:cap * 2]
    if t == "activate":
        s2 = state.clone()
        uid = act["inst_uid"]
        z, inst = find_inst(s2, uid)
        eff = next((e for e in EP.card_semantics(inst["cid"])["effects"]
                    if e.get("eid") == act["eid"]), None) if inst else None
        if inst is None or eff is None:
            return []
        hk = eff.get("hopt_key")
        if hk and hk in s2.hopt:
            return []
        _mark_hopt(s2, eff)
        fl = inst["ident"]["flags"]
        if z == "hand" and (fl.get("spell") or fl.get("trap")):
            s2.hand = [x for x in s2.hand if x["uid"] != uid]
            inst["faceup"] = True
            s2.szone.append(inst)
            z = "szone"
        out = []
        for st in DM.satisfy_demands(s2, eff, inst, cap=cap):
            inst2 = find_inst(st, uid)[1] or inst
            for s3 in SUP.apply_supplies(st, eff, inst2, cap=cap):
                SUP.add_locks(s3, eff)
                _post_place(s3, uid, eff)
                out.append(_finalize(s3))
        return out[:cap * 2]
    return []
