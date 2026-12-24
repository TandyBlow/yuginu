"""Bounded reachability exploration over local combo transitions."""
from collections import deque

from . import actions as AC
from . import effect_parse as EP
from . import extra as EX
from . import demands as DM
from . import matching as M
from .state import find_inst, state_sig
from .explore_eval import (RESOURCE_KINDS, _diff, _extra_inst_effective,
                           _fetched_usable, _pending_feasible,
                           _resource_actions, _summary, can_extra_summon,
                           eff_has_resource, evaluate_effective)


def metrics(state):
    return {
        "board": len(state.mzone) + len(state.emz),
        "hand": len(state.hand),
        "grave": len(state.grave),
        "removed": len(state.removed),
        "extra_summoned": list(state.flags.get("extra_summoned") or ()),
        "fetched": len(state.flags.get("fetched") or ()),
        "deck_sent": len(state.flags.get("deck_sent") or ()),
        "drawn": state.drawn,
        "pending": len(state.pending or ()),
    }


def explore(start, depth=6, budget=600, choice_cap=3, stop_on_effective=True,
            ctx=None):
    seen = {state_sig(start)}
    base_eff = evaluate_effective(start)
    records = []
    stack = deque([(start, [], 0)])
    nodes = 1
    truncated = {"budget": False, "depth": False}
    found_effective = bool(base_eff)
    if base_eff:
        records.append({"depth": 0, "trace": [], "metrics": metrics(start),
                        "effective": base_eff, "state": start})
    while stack:
        st, trace, d = stack.popleft()
        if d >= depth:
            if AC.enumerate_actions(st):
                truncated["depth"] = True
            continue
        acts = AC.enumerate_actions(st, ctx)
        for act in acts:
            for s2 in AC.apply_action(st, act, cap=choice_cap):
                nodes += 1
                sig = state_sig(s2)
                if sig in seen:
                    continue
                seen.add(sig)
                step = _summary(act)
                step["added"] = _diff(st, s2)
                tr = trace + [step]
                eff = evaluate_effective(s2)
                rec = {"depth": d + 1, "trace": tr, "metrics": metrics(s2),
                       "effective": eff, "state": s2}
                records.append(rec)
                if eff:
                    found_effective = True
                    if stop_on_effective:
                        return _result(records, nodes, truncated, seen,
                                       found_effective, stop=True)
                if nodes >= budget:
                    truncated["budget"] = True
                    return _result(records, nodes, truncated, seen,
                                   found_effective, stop=False)
                stack.append((s2, tr, d + 1))
    return _result(records, nodes, truncated, seen, found_effective,
                   stop=False)


def _result(records, nodes, truncated, seen, found, stop):
    return {
        "records": records,
        "nodes": nodes,
        "states": len(seen),
        "truncated": truncated,
        "budget_exhausted": truncated.get("budget", False),
        "depth_exhausted": truncated.get("depth", False),
        "effective": found,
        "stopped_early": stop,
        "metrics": records[-1]["metrics"] if records else {},
    }


def trace_evidence(rec, names=None):
    out = []
    for a in rec.get("trace") or ():
        cid = a.get("cid")
        nm = names.get(cid) if names and cid is not None else None
        item = dict(a)
        if nm:
            item["name"] = nm
        out.append(item)
    return out
