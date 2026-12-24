"""Demand feasibility checks and supply feasibility primitives."""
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
    from . import demands as DM
    return all(DM._can_pay(state, d, src)
               for d in eff.get("demands") or ())
