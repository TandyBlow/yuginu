"""Demand/cost feasibility and consumption."""
from . import matching as M
from .state import find_inst, state_sig
from .demands_core import (_can_pay, _supply_possible, conditions_ok,
                           demands_feasible, source_uid, static_flags,
                           summon_allowed, supplies_feasible, trap_ready)


def _move_and_event(st, desc, d, cost):
    to = d.get("to") or "grave"
    uid = M.desc_uid(desc)
    owner = "self"
    if uid is not None:
        z, _ = find_inst(st, uid)
        if z and z.startswith("opp_"):
            owner = "opp"
    prov = "discarded" if cost == "discard" else "sent"
    if d.get("source") == "cost_alt" and cost == "banish":
        prov = "banished"
    origin = desc[0]
    inst = M.move_desc(st, desc, to, prov=prov, owner=owner)
    if inst is None:
        return
    if origin == "deck" and to in ("grave", "removed"):
        st.flags.setdefault("deck_sent", []).append(inst["uid"])
    if to == "grave":
        st.events.append(M.event(inst, "TO_GRAVE", cause="cost"))
    elif to == "removed":
        st.events.append(M.event(inst, "REMOVE", cause="cost"))
    elif to == "hand":
        st.events.append(M.event(inst, "TO_HAND", cause="cost"))


def _satisfy_zone(st, d, src, cap):
    owner = d.get("owner") or "self"
    zones = d.get("zones") or ["hand"]
    filt = d.get("filter") or {}
    ex = source_uid(src) if d.get("exclude_self") else None
    need = max(1, int(d.get("min_count") or 1))
    combos = M.take_combinations(st, zones, owner, filt, need, ex, cap=cap)
    out = []
    for comb in combos:
        s2 = st.clone()
        for desc in comb:
            _move_and_event(s2, desc, d, d.get("cost"))
        out.append(s2)
    return out


def _satisfy_one(st, d, src, cap):
    k = d.get("kind")
    if not _can_pay(st, d, src):
        return []
    if k in ("have_zone", "target_zone", "free_mzone", "field_empty",
             "field_nonempty", "absent_zone", "trap_ready", "phase"):
        return [st]
    if k == "consume_zone":
        return _satisfy_zone(st, d, src, cap)
    if k == "cost_any":
        out = []
        for alt in d.get("alternatives") or ():
            sub = _satisfy_one(st, alt, src, cap)
            key = state_sig(sub[0]) if sub else None
            if sub and all(state_sig(x) != key for x in out):
                out.extend(sub)
            if len(out) >= cap:
                break
        return out[:cap]
    if k == "consume_self":
        if not isinstance(src, dict):
            return []
        uid = src.get("uid")
        z, inst = find_inst(st, uid)
        if inst is None:
            return []
        s2 = st.clone()
        _, inst2 = find_inst(s2, uid)
        s2 = s2
        to = d.get("to") or "grave"
        # remove from current location in cloned state
        if z.startswith("opp_"):
            s2.opp[z[4:]] = [x for x in s2.opp[z[4:]]
                             if x["uid"] != uid]
        else:
            setattr(s2, z, [x for x in getattr(s2, z)
                            if x["uid"] != uid])
        inst2["faceup"] = True
        getattr(s2, to).append(inst2)
        s2.events.append(M.event(inst2,
                                 "REMOVE" if to == "removed" else "TO_GRAVE",
                                 cause="cost"))
        return [s2]
    if k == "pay_lp":
        s2 = st.clone()
        s2.lp -= int(d.get("value") or 0)
        return [s2]
    return [st]


def satisfy_demands(state, eff, src, cap=3):
    states = [state]
    for d in eff.get("demands") or ():
        nxt, seen = [], set()
        for st in states:
            for s2 in _satisfy_one(st, d, src, cap):
                key = state_sig(s2)
                if key not in seen:
                    seen.add(key)
                    nxt.append(s2)
                if len(nxt) >= cap * 2:
                    break
        states = nxt[:cap * 2]
        if not states:
            return []
    return states
