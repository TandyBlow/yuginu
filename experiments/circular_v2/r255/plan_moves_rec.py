"""Recursive move application for plan_moves."""
from . import plan_state as PS, semantics as SM, support_index as SI
from .plan_moves_util import (PAYOFF, ZKEY, _apply_select, _co, _cs,
                              _finish_step, _move, _sel)

def apply_moves(st, cid, act, src_zone, step, events, opts):
    base = {"card": cid, "eid": act["eid"], "moves": [], "payoffs": [],
            "external": list(st.get("external") or [])}
    out = []
    _rec(st, cid, act, src_zone, list(act.get("moves") or ()), step,
         list(events), base, out, opts)
    return out



def _rec(st, cid, act, src_zone, moves, step, events, outcome, out, opts):
    step = _cs(step)
    outcome = _co(outcome)
    if len(out) >= 24:
        return
    if not moves:
        out.append((st, step, outcome, events))
        return
    mv = moves[0]
    op = mv.get("op")
    flt = mv.get("filter") or {}
    frm = [str(z).upper() for z in mv.get("from") or ()]
    if op == "summon_self":
        s = PS.clone(st)
        if not _move(s, cid, src_zone, "MZONE"):
            return
        ev = [{"kind": "SPSUMMON", "cid": cid, "from_zone": src_zone.upper(),
               "by_effect": True, "source_cid": cid, "controller": "self"},
              {"kind": "SPSUMMON_SUCCESS", "cid": cid,
               "from_zone": src_zone.upper(), "by_effect": True,
               "source_cid": cid, "controller": "self"}]
        _finish_step(s, step, outcome, {"op": "summon_self", "target": cid,
                                        "from": src_zone.upper()},
                     PAYOFF.get(op), ev, events, cid, cid)
        _rec(s, cid, act, src_zone, moves[1:], step, events + ev, outcome,
             out, opts)
        return
    if op == "draw":
        s = PS.clone(st)
        n = int(mv.get("count") or 1)
        s["draw_credit"] = s.get("draw_credit", 0) + n
        ev = [{"kind": "DRAW", "count": n, "cid": cid, "by_effect": True,
               "source_cid": cid, "controller": "self", "from_zone": "DECK"}]
        _finish_step(s, step, outcome, {"op": "draw", "count": n},
                     PAYOFF.get(op), ev, events, cid, None)
        _rec(s, cid, act, src_zone, moves[1:], step, events + ev, outcome,
             out, opts)
        return
    if op == "destroy":
        s = PS.clone(st)
        opp_filter = flt or {"type_groups": [{"mask": 1,
                                             "names": ["TYPE_MONSTER"],
                                             "all": False}]}
        tgt = SI.first_support(opp_filter, exclude=(), limit=1, zone="DECK")
        tgt = tgt[0] if tgt else 89631139
        ext = {"kind": "opp_field_card", "cid": tgt, "filter": opp_filter}
        if not any(e.get("kind") == "opp_field_card" and e.get("cid") == tgt
                   for e in s.get("external") or ()):
            s["external"].append(ext)
        if "targets" not in step:
            step["targets"] = []
        step["targets"].append(tgt)
        ev = [{"kind": "DESTROY", "cid": tgt, "from_zone": "MZONE",
               "by_effect": True, "source_cid": cid, "controller": "opp"}]
        _finish_step(s, step, outcome, {"op": "destroy", "target": tgt,
                                        "controller": "opp"},
                     PAYOFF.get(op), ev, events, cid, tgt,
                     extra_ext=[ext])
        _rec(s, cid, act, src_zone, moves[1:], step, events + ev, outcome,
             out, opts)
        return
    if op == "discard_effect":
        zones = frm or ["HAND"]
        sels = _sel(st, zones, flt, cid, opts, open_hand=False)
        if st.get("draw_credit", 0) > 0 and not sels:
            sels = [(None, "HAND", False, False)]
        if not sels:
            sels = _sel(st, zones, flt, cid, opts, open_hand=True)
        if not sels:
            return
        for cand, fz, need_open, sup in sels:
            s = PS.clone(st)
            step_b, outcome_b = _cs(step), _co(outcome)
            if cand is None:
                s["draw_credit"] -= 1
                step_b.setdefault("discard", []).append(0)
                _finish_step(s, step_b, outcome_b, {"op": "discard_effect",
                                                    "target": None},
                             None, [], events, cid, None)
                _rec(s, cid, act, src_zone, moves[1:], step_b, events,
                     outcome_b, out, opts)
                continue
            if not _apply_select(s, cand, fz, need_open, sup, cid, opts):
                continue
            _move(s, cand, ZKEY.get(fz, "hand"), "GRAVE")
            ev = [{"kind": "TO_GRAVE", "cid": cand, "from_zone": fz,
                   "by_effect": True, "source_cid": cid,
                   "controller": "self"}]
            step_b.setdefault("discard", []).append(cand)
            _finish_step(s, step_b, outcome_b, {"op": "discard_effect",
                                                "target": cand},
                         None, ev, events, cid, cand)
            _rec(s, cid, act, src_zone, moves[1:], step_b, events + ev,
                 outcome_b, out, opts)
        return
    zones = frm or (["DECK"] if op in ("search", "send_to_grave",
                                       "summon_deck", "set_szone") else
                    (["GRAVE"] if op == "revive" else ["HAND"]))
    sels = _sel(st, zones, flt, cid, opts, open_hand="HAND" in zones)
    if not sels:
        return
    for cand, fz, need_open, sup in sels:
        s = PS.clone(st)
        step_b, outcome_b = _cs(step), _co(outcome)
        if not _apply_select(s, cand, fz, need_open, sup, cid, opts):
            continue
        if op == "search":
            _move(s, cand, "deck", "HAND")
            evs = [{"kind": "TO_HAND", "cid": cand, "from_zone": "DECK",
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"}]
            step_b.setdefault("search", []).append(cand)
            outcome_mv = {"op": "search", "target": cand, "from": "DECK"}
        elif op == "send_to_grave":
            _move(s, cand, ZKEY.get(fz, "deck"), "GRAVE")
            evs = [{"kind": "TO_GRAVE", "cid": cand, "from_zone": fz,
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"}]
            if fz == "DECK":
                step_b.setdefault("search", []).append(cand)
            else:
                step_b.setdefault("targets", []).append(cand)
            outcome_mv = {"op": "send_to_grave", "target": cand, "from": fz}
        elif op == "summon_deck" or op == "summon_from_hand":
            _move(s, cand, ZKEY.get(fz, "deck"), "MZONE")
            evs = [{"kind": "SPSUMMON", "cid": cand, "from_zone": fz,
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"},
                   {"kind": "SPSUMMON_SUCCESS", "cid": cand, "from_zone": fz,
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"}]
            if fz == "DECK":
                step_b.setdefault("search", []).append(cand)
            else:
                step_b.setdefault("targets", []).append(cand)
            outcome_mv = {"op": op, "target": cand, "from": fz}
        elif op == "revive":
            _move(s, cand, "grave", "MZONE")
            evs = [{"kind": "SPSUMMON", "cid": cand, "from_zone": "GRAVE",
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"},
                   {"kind": "SPSUMMON_SUCCESS", "cid": cand,
                    "from_zone": "GRAVE", "by_effect": True,
                    "source_cid": cid, "controller": "self"}]
            step_b.setdefault("targets", []).append(cand)
            outcome_mv = {"op": "revive", "target": cand, "from": "GRAVE"}
        elif op == "set_szone":
            _move(s, cand, ZKEY.get(fz, "deck"), "SZONE")
            evs = [{"kind": "SSET", "cid": cand, "from_zone": fz,
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"}]
            if fz == "DECK":
                step_b.setdefault("search", []).append(cand)
            else:
                step_b.setdefault("targets", []).append(cand)
            outcome_mv = {"op": "set_szone", "target": cand, "from": fz}
        else:
            dest = {"to_deck": "DECK", "to_hand": "HAND",
                    "banish": "REMOVED", "release": "GRAVE"}.get(op)
            if not dest:
                continue
            _move(s, cand, ZKEY.get(fz, "grave"), dest)
            evk = {"to_deck": "TO_DECK", "to_hand": "TO_HAND",
                   "banish": "REMOVE", "release": "RELEASE"}[op]
            evs = [{"kind": evk, "cid": cand, "from_zone": fz,
                    "by_effect": True, "source_cid": cid,
                    "controller": "self"}]
            step_b.setdefault("targets", []).append(cand)
            outcome_mv = {"op": op, "target": cand, "from": fz}
        _finish_step(s, step_b, outcome_b, outcome_mv, PAYOFF.get(op), evs,
                     events, cid, cand)
        _rec(s, cid, act, src_zone, moves[1:], step_b, events + evs,
             outcome_b, out, opts)


