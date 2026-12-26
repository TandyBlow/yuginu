"""Formal action application with trigger windows and normalized events."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25101 import events as EVM
from experiments.circular_v2.r25101 import formal_triggers as FT
from experiments.circular_v2.r2510 import equip as EQ
from experiments.circular_v2.r2510 import forward as FW
from experiments.circular_v2.r2510 import forward_costs as FC
from experiments.circular_v2.r2510 import forward_extra as FE
from experiments.circular_v2.r2510 import forward_move_ops as FMO
from experiments.circular_v2.r2510 import forward_fusion as FF
from experiments.circular_v2.r2510 import state as ST


def apply_moves_full(st, pool, cid, act, src_zone, step, opts, cost_refs):
    step = dict(step)
    step["source_zone"] = src_zone
    if cost_refs:
        step["costs"] = [{"cid": r.get("cid"), "zone": r.get("zone"),
                          "slot": r.get("slot"), "kind": r.get("kind")}
                         for r in cost_refs if not r.get("self")]
    if act.get("fusion"):
        return [(EQ.prune_equips(s), sp)
                for s, sp in FF.fusion_apply(st, step, pool, cid, act, opts)]
    moves = act.get("moves") or []
    if act.get("or_moves"):
        alts = []
        for grp in act["or_moves"]:
            g = set(grp)
            base = [m for i, m in enumerate(moves) if i not in g]
            for i in grp:
                alts.append((base + [moves[i]], moves[i].get("op")))
        if not alts:
            alts = [(moves, None)]
    else:
        alts = [(moves, None)]
    results = []
    for mvlist, orop in alts:
        cur = [(st, step)]
        for mv in mvlist:
            nxt = []
            for s, sp in cur:
                for ns, nsp in FMO._apply_move(s, sp, mv, pool, cid, act,
                                               opts):
                    nxt.append((ns, nsp))
            cur = nxt
            if not cur:
                break
        for s, sp in cur:
            if orop:
                sp = dict(sp)
                sp["or_op"] = orop
            EQ.prune_equips(s)
            results.append((s, sp))
    return results


def _finish_events(st, ns, pool, opts, pending_idx=None):
    start = len(st.get("events") or ())
    new = FT.normalize_new_events(ns, start)
    remaining = []
    if pending_idx is not None and st.get("pending"):
        remaining = [p for i, p in enumerate(st["pending"])
                     if i != pending_idx]
    elif st.get("pending"):
        remaining = list(st["pending"])
    ns["events"] = [dict(e) for e in new]
    ns["pending"] = FT.pending_after(ns, pool, opts, ns["events"], remaining)
    return ns


def apply_action_formal(st, pool, cid, act, src, opts, pending_idx=None,
                        trigger_event=None):
    cid = int(cid)
    eid = act.get("eid")
    op = "trigger" if pending_idx is not None else "activate"
    step = {"op": op, "card": cid, "effect": eid}
    if trigger_event is not None:
        step["trigger_event"] = {
            "kind": trigger_event.get("kind"),
            "cid": trigger_event.get("cid"),
            "from_zone": trigger_event.get("from_zone"),
            "to_zone": trigger_event.get("to_zone")}
    typ = C.type_bits(cid)
    base = st
    if (typ & (C.TYPE_SPELL | C.TYPE_TRAP)) and src == "HAND":
        base = ST.clone(st)
        ST.consume(base, "hand", cid, 1)
        base["szone"][cid] += 1
    out = []
    for s0, cref in FC.cost_options(base, pool, cid, act, src, opts):
        for ns, st2 in apply_moves_full(s0, pool, cid, act, src, step, opts,
                                        cref):
            if typ & (C.TYPE_SPELL | C.TYPE_TRAP):
                if ns["szone"].get(cid, 0) > 0 and not (typ & FW.CONT_STAY):
                    ST.consume(ns, "szone", cid, 1)
                    ns["grave"][cid] += 1
            if int(act.get("hopt_n") or 99) <= 90:
                key = str(act.get("hopt") or "")
                ns["hopt"][key] = int(ns["hopt"].get(key, 0)) + 1
            for lk in act.get("locks") or ():
                ns["locks"].append({"kind": lk.get("kind"),
                                    "text": lk.get("text"), "source": cid})
            ns["steps"].append({k: v for k, v in st2.items()
                                if not k.startswith("_")})
            ns["depth"] = int(ns.get("depth", 0)) + 1
            ns["flags"].setdefault("snapshots", []).append(
                FW._snap(ns, st2.get("op"), cid))
            _finish_events(st, ns, pool, opts, pending_idx=pending_idx)
            out.append(ns)
    return out


def normal_summon_formal(st, pool, cid, opts):
    ns = FW.normal_summon(st, pool, cid, opts)
    if ns is None:
        return []
    return [_finish_events(st, ns, pool, opts)]


def extra_apply_formal(st, pool, kind, tgt, refs, opts):
    ns = FE._extra_apply(st, pool, kind, tgt, refs, opts)
    if ns is None:
        return []
    EQ.prune_equips(ns)
    return [_finish_events(st, ns, pool, opts)]


def skip_trigger_formal(st, pool, idx, opts):
    ns = ST.clone(st)
    pend = list(ns.get("pending") or [])
    if idx < 0 or idx >= len(pend):
        return []
    p = pend[idx]
    if p.get("forced"):
        return []
    pend.pop(idx)
    ns["pending"] = pend
    ns["notes"].append("skip_trigger:%s:%s" % (p.get("cid"), p.get("eid")))
    ns["trace"].append({"kind": "skip_trigger", "cid": p.get("cid"),
                        "eid": p.get("eid")})
    return [ns]
