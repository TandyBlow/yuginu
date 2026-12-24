"""Full bounded reachability over canonical states with capability evidence."""
from collections import deque

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import state as ST

from . import canon
from . import capability as CAP
from . import patches

RESOURCE_COST_KEYS = ("hand", "board", "deck", "extra", "grave", "removed",
                      "lp")


def _summary(act):
    t = act.get("type")
    out = {"type": t}
    if t in ("normal_summon", "tribute_summon", "set_trap",
             "activate_place"):
        out["cid"] = act.get("cid")
        if t == "tribute_summon":
            out["tributes"] = list(act.get("uids") or ())
    elif t in ("activate", "trigger"):
        out["cid"] = act.get("cid")
        out["eid"] = act.get("eid")
        out["zone"] = act.get("zone")
    elif t == "extra_summon":
        out["cid"] = act.get("cid")
        out["materials"] = list(act.get("uids") or ())
    return out


def _stochastic(act):
    eff = act.get("eff") or {}
    for s in eff.get("supplies") or ():
        if s.get("kind") == "draw":
            continue
        if s.get("random"):
            return True
    return False


def _diff(st, s2):
    def uids(state, zone):
        return {x["uid"]: x["cid"] for x in getattr(state, zone)}
    diff = {}
    for z, label in (("hand", "hand_added"), ("mzone", "field_added"),
                     ("emz", "field_added"), ("grave", "grave_added"),
                     ("removed", "removed_added"), ("szone", "szone_added")):
        before = uids(st, z)
        after = [x["cid"] for x in getattr(s2, z) if x["uid"] not in before]
        if after:
            diff.setdefault(label, []).extend(sorted(after))
    return diff


def metrics(state):
    return {
        "board": len(state.mzone) + len(state.emz),
        "hand": len(state.hand),
        "grave": len(state.grave),
        "removed": len(state.removed),
        "szone": len(state.szone),
        "deck": sum(state.deck.values()),
        "extra": sum(state.extra.values()),
        "normal_used": state.normal_used,
        "extra_normal": state.extra_normal,
        "extra_summoned": list(state.flags.get("extra_summoned") or ()),
        "fetched": len(state.flags.get("fetched") or ()),
        "deck_sent": len(state.flags.get("deck_sent") or ()),
        "drawn": state.drawn,
        "pending": len(state.pending or ()),
        "locks": len(state.locks or ()),
        "lp": state.lp,
    }


def explore(start, depth=4, budget=260, choice_cap=2, want_states=False):
    patches.install()
    seen = {canon.canon_sig(start)}
    start_cap = CAP.capability(start)
    records = [{"depth": 0, "trace": [], "metrics": metrics(start),
                "capability": start_cap, "state": start,
                "stochastic": False}]
    stack = deque([(start, [], 0)])
    nodes = 1
    truncated = {"budget": False, "depth": False}
    while stack:
        st, trace, d = stack.popleft()
        if d >= depth:
            if AC.enumerate_actions(st):
                truncated["depth"] = True
            continue
        acts = AC.enumerate_actions(st)
        for act in acts:
            for s2 in AC.apply_action(st, act, cap=choice_cap):
                nodes += 1
                sig = canon.canon_sig(s2)
                if sig in seen:
                    continue
                seen.add(sig)
                step = _summary(act)
                step["added"] = _diff(st, s2)
                if act.get("type") == "extra_summon":
                    mc = []
                    for uid in act.get("uids") or ():
                        _, mi = ST.find_inst(st, uid)
                        if mi is not None:
                            mc.append(mi["cid"])
                    step["material_cids"] = mc
                stoch = _stochastic(act)
                step["_stoch"] = stoch
                tr = trace + [step]
                cap = CAP.capability(s2)
                rec = {"depth": d + 1, "trace": tr, "metrics": metrics(s2),
                       "capability": cap, "state": s2,
                       "stochastic": stoch or any(x.get("_stoch")
                                                   for x in trace)}
                records.append(rec)
                if nodes >= budget:
                    truncated["budget"] = True
                    return _result(records, nodes, seen, truncated,
                                   want_states)
                stack.append((s2, tr, d + 1))
    return _result(records, nodes, seen, truncated, want_states)


def _result(records, nodes, seen, truncated, want_states):
    eff = [r for r in records if r["capability"]["effective"]]
    out = {
        "records": records,
        "nodes": nodes,
        "states": len(seen),
        "truncated": truncated,
        "budget_exhausted": bool(truncated.get("budget")),
        "depth_exhausted": bool(truncated.get("depth")),
        "effective": bool(eff),
        "effective_records": len(eff),
        "max_effective": max((r["capability"]["cap_count"] for r in eff),
                             default=0),
    }
    if want_states:
        out["states_obj"] = [r["state"] for r in records]
    return out


def compact_trace(trace, names=None):
    out = []
    for a in trace or ():
        item = dict(a)
        cid = item.get("cid")
        if cid is not None and names:
            item["name"] = names.get(cid, "")
        out.append(item)
    return out


def effective_states(res):
    return [r for r in res.get("records") or []
            if r["capability"]["effective"]]


def first_evidence(res):
    eff = effective_states(res)
    if not eff:
        return None
    return eff[0]
