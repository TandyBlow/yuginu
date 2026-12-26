"""Replay a recorded route under an entity mapping and resource constraints."""
from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r2510 import forward_extra as FE
from experiments.circular_v2.r2510 import forward_rules as FR
from experiments.circular_v2.r2510 import state as ST


def initial_state(route, drop_extra=False):
    st = ST.new_state()
    st["turn"] = 1
    st["phase"] = "MAIN1"
    st["pending"] = []
    for req in route.get("opening_requirements") or ():
        if req.get("slot") == 0 and req.get("role") == "target" and \
                req.get("card") is not None:
            ST.add_slot(st, cid=req["card"], role="target",
                        reason=req.get("reason") or "target")
            continue
        if drop_extra:
            continue
        if req.get("card") is not None:
            ST.add_slot(st, cid=req["card"],
                        role=req.get("role") or "opening",
                        reason=req.get("reason") or "")
        else:
            ST.add_slot(st, cid=None, flt=req.get("filter") or {},
                        role=req.get("role") or "extra_opening",
                        reason=req.get("reason") or "")
    return st


from experiments.circular_v2.r25101.route_match_common import (
    _concrete, _same_multiset, _spec_matches_pending, map_cid, map_list)
from experiments.circular_v2.r25101.route_match_ops import (
    _apply_nonpending, _apply_pending, _narrow_opts, _result_matches,
    apply_spec)

def _dedup(states):
    seen, out = set(), []
    for s in states:
        k = FK.state_key(s)
        if k in seen:
            continue
        seen.add(k)
        out.append(s)
    return out


def settle(states, pool, opts, spec, mapping, max_steps=24):
    for _ in range(max_steps):
        nxt, changed = [], False
        for s in states:
            pend = FM._legal_pending(s, pool, opts)
            if not pend:
                nxt.append(s)
                continue
            if any(_spec_matches_pending(spec, p, mapping)
                   for _, p, _, _ in pend):
                nxt.append(s)
                continue
            forced = [x for x in pend if x[1].get("forced")]
            changed = True
            if forced:
                idx, p, act, src = forced[0]
                nxt.extend(FA.apply_action_formal(
                    s, pool, p["cid"], act, src, opts, pending_idx=idx,
                    trigger_event=p.get("event")))
            else:
                idx, p, act, src = pend[0]
                nxt.extend(FA.skip_trigger_formal(s, pool, idx, opts))
        states = _dedup(nxt)
        if not changed:
            return states
        if not states:
            return []
    return states


def replay(pool, route, mapping=None, drop_extra=False, opts=None,
           max_states=64):
    opts = FP.formal_opts(**(opts or {}))
    mapping = {int(k): int(v) for k, v in (mapping or {}).items()}
    states = [initial_state(route, drop_extra=drop_extra)]
    truncated = False
    for j, spec in enumerate(route.get("steps") or ()):
        nxt = []
        for st in states:
            for s0 in settle([st], pool, opts, spec, mapping):
                for ns, _note in apply_spec(s0, pool, spec, opts, mapping):
                    nxt.append(ns)
        nxt = _dedup(nxt)
        if len(nxt) > max_states:
            nxt = sorted(nxt, key=FK.state_key)[:max_states]
            truncated = True
        if not nxt:
            return {"ok": False, "failed_at": j, "spec": spec,
                    "states": [], "truncated": truncated}
        states = nxt
    # settle forced pending triggers left after the last recorded step
    for _ in range(12):
        out = []
        for s in states:
            pend = FM._legal_pending(s, pool, opts)
            forced = [x for x in pend if x[1].get("forced")]
            if not forced:
                out.append(s)
                continue
            idx, p, act, src = forced[0]
            out.extend(FA.apply_action_formal(
                s, pool, p["cid"], act, src, opts, pending_idx=idx,
                trigger_event=p.get("event")))
        states = _dedup(out)
    return {"ok": True, "states": states, "n_states": len(states),
            "truncated": truncated, "failed_at": None}