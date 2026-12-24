"""Board, zone, equip and utility supply handlers."""
from . import matching as M
from .state import find_inst
from .supplies_move import _remap_desc, _to_deck


def _apply_zone_change(st, s, cap):
    k = s.get("kind")
    zones = s.get("zones") or ["mzone"]
    owner = s.get("owner") or "self"
    if k == "release":
        owner = "self"
    filt = s.get("filter") or {}
    cands = M.candidates(st, zones, owner, filt)
    out = []
    for desc in cands[:cap]:
        s2 = st.clone()
        d2 = _remap_desc(s2, desc)
        if k == "destroy":
            inst = M.move_desc(s2, d2, "grave", prov="destroyed")
            if inst:
                s2.events.append(M.event(inst, "DESTROYED"))
                s2.events.append(M.event(inst, "TO_GRAVE"))
        elif k == "banish":
            inst = M.move_desc(s2, d2, "removed", prov="banished")
            if inst:
                s2.events.append(M.event(inst, "REMOVE"))
        elif k == "release":
            inst = M.move_desc(s2, d2, "grave", prov="released")
            if inst:
                s2.events.append(M.event(inst, "RELEASE"))
                s2.events.append(M.event(inst, "TO_GRAVE"))
        else:
            s2 = _to_deck(s2, d2)
        if s2 is not None:
            out.append(s2)
    return out


def _apply_set_field(st, s, cap):
    k = s.get("kind")
    zones = s.get("zones") or (["hand"] if k == "set" else ["hand", "deck"])
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    cands = M.candidates(st, zones, owner, filt)
    if k == "set":
        cands = [c for c in cands if M.desc_ident(c)["flags"].get("trap")]
    out = []
    for desc in cands[:cap]:
        s2 = st.clone()
        if k == "set":
            inst = M.move_desc(s2, _remap_desc(s2, desc), "szone",
                               prov="set_trap", faceup=False)
            if inst is None:
                continue
            inst["set_turn"] = s2.turn
            inst["ready_same_turn"] = bool(s.get("same_turn"))
            s2.events.append(M.event(inst, "SET"))
        else:
            inst = M.move_desc(s2, _remap_desc(s2, desc), "fzone",
                               prov="field_spell", faceup=True)
            if inst is None:
                continue
            s2.events.append(M.event(inst, "ACTIVATE_FIELD"))
        out.append(s2)
    return out


def _apply_equip(st, src, s):
    s2 = st.clone()
    uid = src.get("uid") if isinstance(src, dict) else None
    if uid is not None:
        z, inst = find_inst(s2, uid)
        if inst is not None and z in ("grave", "mzone", "hand", "emz"):
            setattr(s2, z, [x for x in getattr(s2, z)
                            if x["uid"] != uid])
            inst["prov"] = "equip"; inst["faceup"] = True
            s2.szone.append(inst)
            s2.events.append(M.event(inst, "EQUIP"))
            return [s2]
    zones = s.get("zones") or ["mzone"]
    cands = M.candidates(s2, zones, s.get("owner") or "self",
                         s.get("filter") or {})
    if cands:
        s2.flags["equipped"] = s2.flags.get("equipped", 0) + 1
        s2.events.append(M.event(None, "EQUIP"))
        return [s2]
    return []


def _apply_steal(st, s, cap):
    zones = s.get("zones") or ["mzone"]
    cands = M.candidates(st, zones, "opp", s.get("filter") or {})
    out = []
    for desc in cands[:cap]:
        if len(st.mzone) + len(st.emz) >= 6:
            break
        s2 = st.clone()
        uid = M.desc_uid(desc)
        z, inst = find_inst(s2, uid)
        if inst is None:
            continue
        s2.opp["mzone"] = [x for x in s2.opp["mzone"]
                           if x["uid"] != uid]
        (s2.emz if len(s2.mzone) >= 5 else s2.mzone).append(inst)
        s2.events.append(M.event(inst, "CONTROL_CHANGE"))
        out.append(s2)
    return out


def _apply_discard(st, s, cap):
    zones = s.get("zones") or ["hand"]
    cands = M.candidates(st, zones, "self", s.get("filter") or {})
    out = []
    for desc in cands[:cap]:
        s2 = st.clone()
        inst = M.move_desc(s2, _remap_desc(s2, desc), "grave",
                           prov="discarded")
        if inst is None:
            continue
        s2.events.append(M.event(inst, "TO_GRAVE"))
        out.append(s2)
    return out


def _apply_flags(st, eff, src, s, k):
    s2 = st.clone()
    if k == "extra_normal_summon":
        s2.flags["extra_normal_effects"] = \
            s2.flags.get("extra_normal_effects", 0) + 1
        s2.events.append(M.event(None, "UTILITY"))
        return [s2]
    if k == "trap_same_turn":
        s2.flags["trap_same_turn_effects"] = \
            s2.flags.get("trap_same_turn_effects", 0) + 1
        s2.events.append(M.event(None, "UTILITY"))
        return [s2]
    if k in ("interaction", "utility"):
        key = k + "_used"
        s2.flags[key] = s2.flags.get(key, 0) + 1
        if k == "utility" and s.get("type") == "level_change":
            from . import identity as ID
            desc = ID.identity(eff["card"]).get("desc") or ""
            delta = 0
            if "等级上升" in desc or "等级提高" in desc:
                m = __import__("re").search(r"等级(?:上升|提高)\s*(\d+)", desc)
                if m:
                    delta = int(m.group(1))
                elif "那个数量" in desc or "那个数" in desc:
                    delta = max([int(x.get("count") or 1)
                                 for x in eff.get("supplies") or ()
                                 if x.get("kind") == "tokens"] or [0])
            if delta and isinstance(src, dict):
                z, inst = find_inst(s2, src.get("uid"))
                if inst is not None:
                    ident2 = dict(inst["ident"])
                    ident2["level"] = (ident2.get("level") or 0) + delta
                    inst["ident"] = ident2
        s2.events.append(M.event(None, "INTERACTION" if k == "interaction"
                                 else "UTILITY"))
        return [s2]
    if k == "recover" and s.get("value"):
        s2.lp += int(s["value"])
    s2.events.append(M.event(None, "UTILITY"))
    return [s2]
