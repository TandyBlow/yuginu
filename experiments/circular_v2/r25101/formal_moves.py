"""Formal move expansion with strict pending-trigger windows."""
from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_triggers as FT
from experiments.circular_v2.r2510 import forward_extra as FE
from experiments.circular_v2.r2510 import forward_rules as FR


def _legal_pending(st, pool, opts):
    out = []
    for idx, p in enumerate(st.get("pending") or ()):
        cid = p["cid"]
        acts = pool.actions(cid)
        act = next((a for a in acts if a.get("eid") == p.get("eid")), None)
        if act is None:
            continue
        src = FT.legal_trigger(st, pool, cid, act, opts, p["event"],
                               p.get("is_last", True))
        if src is not None:
            out.append((idx, p, act, src))
    return out


def expand_formal(st, pool, opts):
    pend = _legal_pending(st, pool, opts)
    if pend:
        moves = []
        for idx, p, act, src in pend:
            if p.get("forced"):
                moves.append(("trigger", idx, p["cid"], act, src))
            else:
                moves.append(("trigger", idx, p["cid"], act, src))
                moves.append(("skip_trigger", idx))
        return moves
    out = []
    cards = set(st["hand"]) | set(st["field"]) | set(st["grave"]) | \
        set(st["banished"]) | set(st["szone"])
    for cid in sorted(cards):
        for act in pool.actions(cid):
            if act.get("tkind") is not None:
                continue
            if act.get("external") and not opts.get("allow_external"):
                continue
            if act.get("fusion") and not opts.get("allow_extra", True):
                continue
            if not FR._hopt_ok(st, act):
                continue
            if opts.get("no_cost_payoff") and any(
                    not c.get("self") for c in act.get("costs") or ()):
                continue
            for src in FR._src_zones(st, cid, act):
                if opts.get("no_gy_event") and src in ("GRAVE", "REMOVED"):
                    continue
                if FR._action_available(st, pool, cid, act, src, opts):
                    out.append(("action", int(cid), act, src))
    if not st["normal_used"] and not opts.get("no_normal_summon"):
        for cid, n in sorted(st["hand"].items()):
            if n > 0 and pool.feat(cid).get("normal_summonable"):
                out.append(("normal", int(cid), None, None))
    if opts.get("allow_extra", True) and not opts.get("no_extra"):
        for kind, tgt, refs in FE._extra_targets(pool, st, opts):
            out.append(("extra", kind, tgt, refs))
    return out


def apply_move_formal(st, pool, mv, opts):
    tag = mv[0]
    if tag == "action":
        _, cid, act, src = mv
        return FA.apply_action_formal(st, pool, cid, act, src, opts)
    if tag == "trigger":
        _, idx, cid, act, src = mv
        ev = None
        if st.get("pending") and idx < len(st["pending"]):
            ev = st["pending"][idx].get("event")
        return FA.apply_action_formal(st, pool, cid, act, src, opts,
                                      pending_idx=idx, trigger_event=ev)
    if tag == "skip_trigger":
        return FA.skip_trigger_formal(st, pool, mv[1], opts)
    if tag == "normal":
        return FA.normal_summon_formal(st, pool, mv[1], opts)
    if tag == "extra":
        return FA.extra_apply_formal(st, pool, mv[1], mv[2], mv[3], opts)
    return []
