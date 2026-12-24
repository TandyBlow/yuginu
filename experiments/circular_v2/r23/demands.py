"""Demand/cost feasibility and consumption."""
from . import effect_parse as EP
from . import v2_extra as V2X
from . import matching as M
from .state import find_inst, free_mzone, state_sig


def _supply_possible(state, src, s):
    k = s.get("kind")
    zones = s.get("zones") or ["hand"]
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    if k == "self_summon":
        return isinstance(src, dict) and src.get("uid") is not None
    if k == "tokens":
        return free_mzone(state, include_emz=False) > 0 or \
            len(state.emz) < 1
    if k in ("search", "to_hand", "send_to_grave", "summon", "destroy",
             "banish", "to_deck", "release", "set", "place_field", "equip",
             "discard_effect", "steal"):
        if k == "release":
            owner = "self"
        if k == "steal":
            owner = "opp"
        return bool(M.candidates(state, zones, owner, filt))
    if k == "equip":
        return isinstance(src, dict) or bool(M.candidates(
            state, zones, owner, filt))
    return True


def supplies_feasible(state, eff, src):
    from .supplies import _group_supplies
    groups = _group_supplies(eff.get("supplies") or ())
    if not groups:
        return False
    for g in groups:
        if not any(_supply_possible(state, src, s) for s in g):
            return False
    return True


def source_uid(src):
    if isinstance(src, dict):
        return src.get("uid")
    return None


def static_flags(state):
    extra_normal, trap_same = 0, False
    for zone in ("mzone", "emz", "szone", "fzone"):
        for inst in getattr(state, zone):
            if inst.get("token"):
                continue
            cs = EP.card_semantics(inst["cid"])
            for eff in cs["effects"]:
                if not eff.get("passive"):
                    continue
                for s in eff.get("supplies") or ():
                    if s.get("kind") == "extra_normal_summon":
                        extra_normal += 1
                    elif s.get("kind") == "trap_same_turn":
                        trap_same = True
    return extra_normal, trap_same


def trap_ready(state, inst):
    if inst is None:
        return False
    if inst.get("ready_same_turn"):
        return True
    if inst.get("set_turn") is not None and inst["set_turn"] < state.turn:
        return True
    if state.flags.get("trap_same_turn_effects", 0) > 0:
        return True
    _, static_same = static_flags(state)
    return static_same


def summon_allowed(state, ident, zone="mzone"):
    for lk in state.locks:
        if not lk.get("resolved_on_action"):
            continue
        r = V2X.eval_lock_allowed(lk, ident, zone, state={}, viewer=0)
        if r is False:
            return False
    return True


def conditions_ok(state, eff):
    for c in eff.get("conditions") or ():
        k = c.get("kind")
        if k in ("requires_chain", "reaction_window"):
            if not state.flags.get("opponent_window"):
                return False
        elif k == "phase_window":
            ph = c.get("phases") or []
            if ph and not any("MAIN" in str(x) for x in ph):
                return False
    return True


def _can_pay(state, d, src):
    """Single-demand feasibility check without consuming."""
    k = d.get("kind")
    uid = source_uid(src)
    if k in ("have_zone", "target_zone"):
        zones = d.get("zones") or ["hand"]
        owner = d.get("owner") or "self"
        ex = uid if d.get("exclude_self") else None
        if d.get("require_extra_origin"):
            cands = M.candidates(state, zones, owner, d.get("filter") or {},
                                 ex)
            n = sum(1 for c in cands if c[0] == "inst" and
                    (c[1].get("origin_extra") or
                     c[1].get("prov") == "setup_extra"))
            return n >= max(1, int(d.get("min_count") or 1))
        return M.count_candidates(state, zones, owner, d.get("filter") or {},
                                  ex) >= max(1, int(d.get("min_count") or 1))
    if k == "consume_zone":
        zones = d.get("zones") or ["hand"]
        owner = d.get("owner") or "self"
        ex = uid if d.get("exclude_self") else None
        need = max(1, int(d.get("min_count") or 1))
        cand = M.candidates(state, zones, owner, d.get("filter") or {}, ex)
        total = sum(1 if c[0] == "inst" else
                    getattr(state, c[0]).get(c[1], 0) for c in cand)
        return total >= need
    if k == "cost_any":
        return any(_can_pay(state, a, src)
                   for a in d.get("alternatives") or ())
    if k == "consume_self":
        return isinstance(src, dict) and src.get("uid") is not None
    if k == "pay_lp":
        return state.lp >= int(d.get("value") or 0)
    if k == "free_mzone":
        return free_mzone(state, include_emz=False) >= 1
    if k == "field_empty":
        owner = d.get("owner") or "self"
        if owner == "opp":
            return len(state.opp.get("mzone", ())) == 0
        return (len(state.mzone) + len(state.emz)) == 0
    if k == "field_nonempty":
        owner = d.get("owner") or "self"
        if owner == "opp":
            return len(state.opp.get("mzone", ())) > 0
        return (len(state.mzone) + len(state.emz)) > 0
    if k == "absent_zone":
        zones = d.get("zones") or ["mzone"]
        owner = d.get("owner") or "self"
        cand = M.candidates(state, zones, owner, d.get("filter") or {})
        return not cand
    if k == "trap_ready":
        return trap_ready(state, src) if isinstance(src, dict) else True
    return True


def demands_feasible(state, eff, src):
    return all(_can_pay(state, d, src)
               for d in eff.get("demands") or ())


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
