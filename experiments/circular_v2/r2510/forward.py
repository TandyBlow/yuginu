"""Forward action availability and application for R25.10."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import forward_costs as FC, forward_moves as FM, semantics as SM, state as ST
from .forward_extra import _extra_apply, _extra_targets, _proc_groups
from .forward_rules import (CONT_STAY, SUMMON_KINDS, _action_available,
                            _deck_has, _hopt_ok, _match_trigger, _snap,
                            _src_zones, clause_ok, reqs_ok)
























def normal_summon(st, pool, cid, opts):
    cid = int(cid)
    if st["normal_used"] or st["hand"].get(cid, 0) <= 0:
        return None
    f = pool.feat(cid)
    if not f.get("normal_summonable"):
        return None
    ns = ST.clone(st)
    ST.consume(ns, "hand", cid, 1)
    ns["field"][cid] += 1
    ns["normal_used"] = True
    FM._add_event(ns, "SUMMON_SUCCESS", cid=cid, frm="HAND", to="FIELD",
                  by_effect=False, source=cid, normal=True)
    FM._add_event(ns, "NORMAL_SUMMONED", cid=cid, frm="HAND", to="FIELD",
                  by_effect=False, source=cid)
    step = {"op": "normal_summon", "card": cid}
    ns["steps"].append(step)
    ns["trace"].append({"kind": "normal_summon", "cid": cid})
    ns["depth"] = int(ns.get("depth", 0)) + 1
    ns["flags"].setdefault("snapshots", []).append(_snap(ns, "normal_summon",
                                                        cid))
    return ns




def apply_action(st, pool, cid, act, src, opts):
    cid = int(cid)
    eid = act.get("eid")
    op = "trigger" if act.get("tkind") else "activate"
    step = {"op": op, "card": cid, "effect": eid}
    if act.get("tkind"):
        ps = _match_trigger(st, cid, act)
        if ps:
            fired = {tuple(x) for x in (st["flags"].get("fired_triggers") or ())}
            avail = [p for p in ps if (cid, eid, p) not in fired]
            if avail:
                step["_trigger_pos"] = avail[0]
    typ = C.type_bits(cid)
    base = st
    if (typ & (C.TYPE_SPELL | C.TYPE_TRAP)) and src == "HAND":
        base = ST.clone(st)
        ST.consume(base, "hand", cid, 1)
        base["szone"][cid] += 1
    out = []
    for s0, cref in FC.cost_options(base, pool, cid, act, src, opts):
        for ns, st2 in FM.apply_moves(s0, pool, cid, act, src, step, opts, cref):
            if (typ & (C.TYPE_SPELL | C.TYPE_TRAP)):
                if ns["hand"].get(cid, 0) > 0:
                    ST.consume(ns, "hand", cid, 1)
                    ns["szone"][cid] += 1
                if ns["szone"].get(cid, 0) > 0 and not (typ & CONT_STAY):
                    ST.consume(ns, "szone", cid, 1)
                    ns["grave"][cid] += 1
            if int(act.get("hopt_n") or 99) <= 90:
                key = str(act.get("hopt") or "")
                ns["hopt"][key] = int(ns["hopt"].get(key, 0)) + 1
            if st2.get("_trigger_pos") is not None:
                ns["flags"].setdefault("fired_triggers", []).append(
                    [cid, eid, st2["_trigger_pos"]])
            for lk in act.get("locks") or ():
                ns["locks"].append({"kind": lk.get("kind"),
                                    "text": lk.get("text"), "source": cid})
            ns["steps"].append({k: v for k, v in st2.items()
                                if not k.startswith("_")})
            ns["depth"] = int(ns.get("depth", 0)) + 1
            ns["flags"].setdefault("snapshots", []).append(
                _snap(ns, st2.get("op"), int(cid)))
            out.append(ns)
    return out


def expand(st, pool, opts):
    """List all applicable moves: action tuples, normals, extra summons."""
    out = []
    cards = set(st["hand"]) | set(st["field"]) | set(st["grave"]) | \
        set(st["banished"]) | set(st["szone"])
    for cid in sorted(cards):
        for act in pool.actions(cid):
            if act.get("external") and not opts.get("allow_external"):
                continue
            if act.get("fusion") and not opts.get("allow_extra", True):
                continue
            if not _hopt_ok(st, act):
                continue
            if opts.get("no_cost_payoff") and any(
                    not c.get("self") for c in act.get("costs") or ()):
                continue
            for src in _src_zones(st, cid, act):
                if opts.get("no_gy_event") and src in ("GRAVE", "REMOVED"):
                    continue
                if _action_available(st, pool, cid, act, src, opts):
                    out.append(("action", cid, act, src))
    if not st["normal_used"]:
        for cid, n in st["hand"].items():
            if n > 0 and pool.feat(cid).get("normal_summonable"):
                out.append(("normal", int(cid), None, None))
    if opts.get("allow_extra", True):
        for kind, tgt, refs in _extra_targets(pool, st, opts):
            out.append(("extra", kind, tgt, refs))
    return out


def apply_move(st, pool, mv, opts):
    tag = mv[0]
    if tag == "action":
        _, cid, act, src = mv
        return apply_action(st, pool, cid, act, src, opts)
    if tag == "normal":
        ns = normal_summon(st, pool, mv[1], opts)
        return [ns] if ns else []
    if tag == "extra":
        ns = _extra_apply(st, pool, mv[1], mv[2], mv[3], opts)
        return [ns] if ns else []
    return []
