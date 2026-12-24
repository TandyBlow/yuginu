"""Enumerate and apply local actions (summons, effects, triggers, extra)."""
from . import effect_parse as EP
from . import extra as EX
from . import matching as M
from . import demands as DM
from . import supplies as SUP
from . import triggers as TRG
from .state import find_inst, free_mzone, normal_slots, put_in_zone

_ACTIVE = {"activate", "ignition", "quick"}
_SRC_ZONES = ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed")


def _zone_of(state, uid):
    z, inst = find_inst(state, uid)
    return z, inst


def _trap_ok(state, inst, eff, zone):
    flags = inst["ident"]["flags"]
    if not flags.get("trap"):
        return True
    if zone == "szone":
        return DM.trap_ready(state, inst)
    if zone == "hand":
        return ("hand" in (eff.get("zones") or [])) and \
            not eff.get("needs_prior_set")
    return False


def _can_self_summon_action(state, inst, eff, zone, hopt):
    if not eff.get("active"):
        return False
    if eff.get("kind") not in _ACTIVE and not any(
            s.get("kind") == "self_summon" for s in eff.get("supplies") or ()):
        return False
    if not eff.get("supplies"):
        return False
    if eff.get("zones") and zone not in eff["zones"] and not (
            zone == "emz" and "mzone" in eff["zones"]):
        return False
    if hopt and hopt in state.hopt:
        return False
    if not DM.conditions_ok(state, eff):
        return False
    if not _trap_ok(state, inst, eff, zone):
        return False
    if not DM.demands_feasible(state, eff, inst):
        return False
    if not DM.supplies_feasible(state, eff, inst):
        return False
    return True


def enumerate_actions(state, ctx=None):
    if state.pending:
        out = []
        for p in state.pending:
            act = TRG.trigger_action(state, p)
            if act is None:
                continue
            eff = act["eff"]
            hk = eff.get("hopt_key")
            if hk and hk in state.hopt:
                continue
            if not DM.conditions_ok(state, eff):
                continue
            if not DM.demands_feasible(state, eff, act):
                continue
            if not DM.supplies_feasible(state, eff, act):
                continue
            out.append(act)
        out.append({"type": "skip_pending"})
        return out
    acts = []
    # normal summon
    if normal_slots_with_static(state) > 0 and len(state.mzone) < 5:
        for inst in state.hand:
            f = inst["ident"]["flags"]
            if not f.get("monster") or f.get("extra_deck"):
                continue
            if f.get("ritual"):
                continue
            lv = inst["ident"].get("level") or 0
            if lv < 1 or lv > 4:
                continue
            if not DM.summon_allowed(state, inst["ident"], "mzone"):
                continue
            acts.append({"type": "normal_summon", "inst_uid": inst["uid"],
                         "cid": inst["cid"]})
    # trap setting from hand
    if len(state.szone) < 5:
        for inst in state.hand:
            if inst["ident"]["flags"].get("trap"):
                acts.append({"type": "set_trap", "inst_uid": inst["uid"],
                             "cid": inst["cid"]})
    # continuous/field spell activation from hand
    for inst in state.hand:
        fl = inst["ident"]["flags"]
        if not fl.get("spell"):
            continue
        if not (fl.get("field_spell") or fl.get("continuous")):
            continue
        cs = EP.card_semantics(inst["cid"])
        ok = False
        for eff in cs["effects"]:
            if eff.get("trigger_like"):
                continue
            if eff.get("kind") not in ("field", "continuous", "activate"):
                continue
            if "hand" in (eff.get("zones") or []):
                ok = True
                break
        if ok:
            acts.append({"type": "activate_place", "inst_uid": inst["uid"],
                         "cid": inst["cid"]})
    # card effect activation
    for z in _SRC_ZONES:
        for inst in getattr(state, z):
            if inst.get("token") or inst.get("cid", 0) <= 0:
                continue
            cs = EP.card_semantics(inst["cid"])
            for eff in cs["effects"]:
                hk = eff.get("hopt_key")
                if _can_self_summon_action(state, inst, eff, z, hk):
                    acts.append({"type": "activate", "inst_uid": inst["uid"],
                                 "cid": inst["cid"], "eid": eff.get("eid"),
                                 "eff": eff, "zone": z})
    # extra deck summons
    for cid, n in sorted(state.extra.items()):
        if n <= 0:
            continue
        cs = EP.card_semantics(cid)
        if not DM.summon_allowed(state, cs["identity"], "extra"):
            continue
        sets = EX.material_sets(state, cid, cs.get("materials"), limit=3)
        for combo in sets:
            uids = [x["uid"] for x in combo]
            if len(state.emz) < 1:
                to_zone = "emz"
            elif len(state.mzone) < 5:
                to_zone = "mzone"
            else:
                continue
            acts.append({"type": "extra_summon", "cid": int(cid),
                         "uids": uids, "to_zone": to_zone})
    return acts


def normal_slots_with_static(state):
    ex, _ = DM.static_flags(state)
    return normal_slots(state) + ex


def _mark_hopt(state, eff):
    hk = eff.get("hopt_key")
    if hk:
        state.hopt.add(hk)


def _finalize(st):
    evs = st.events
    st.events = []
    st.pending = TRG.collect(st, evs)
    if not st.pending:
        st.events = []
    return st


def _post_place(st, uid, eff):
    z, inst = find_inst(st, uid)
    if inst is None:
        return
    flags = inst["ident"]["flags"]
    kind = eff.get("kind")
    if flags.get("spell"):
        if flags.get("field_spell") or kind == "field":
            if z != "fzone":
                _relocate(st, z, inst, "fzone")
        elif flags.get("continuous") or flags.get("equip"):
            if z not in ("szone", "fzone"):
                inst["faceup"] = True
                _relocate(st, z, inst, "szone")
        else:
            if z in ("hand", "szone", "fzone"):
                _relocate(st, z, inst, "grave")
    elif flags.get("trap"):
        if flags.get("continuous") or kind == "continuous":
            if z == "hand":
                inst["faceup"] = True
                _relocate(st, z, inst, "szone")
        else:
            if z in ("hand", "szone"):
                _relocate(st, z, inst, "grave")


def _relocate(st, z, inst, to_zone):
    if z.startswith("opp_"):
        st.opp[z[4:]] = [x for x in st.opp[z[4:]]
                         if x["uid"] != inst["uid"]]
    elif z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
               "removed"):
        setattr(st, z, [x for x in getattr(st, z)
                        if x["uid"] != inst["uid"]])
    put_in_zone(st, inst, to_zone)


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
