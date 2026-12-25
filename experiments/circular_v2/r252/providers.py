"""Backward demand expansion over real R25.2 schemas."""
from experiments.circular_v2.r251 import cards as C

from .provider_effects import (_hand_initial, _self_special,
                               _revive_providers, _search_providers)
from .provider_state import (SUM_OK, clone_state, goal_key, _event_match,
                             _pending_on_field)

def expand(goal, st, cfg):
    """Return list of expanded states for one goal; goal is at stack top."""
    rest = list(st["goals"])
    k = goal.get("k")
    decisions = []
    if k == "on_field":
        cid = goal["card"]
        reuse = bool(goal.get("reuse"))
        if reuse:
            if cfg["field_all"].get(cid, 0) or st["planned_field"].get(cid, 0):
                return [st]
        else:
            if st["initial_field"].get(cid, 0):
                ns = clone_state(st)
                ns["initial_field"][cid] -= 1
                ns["trace"].append({"goal": goal, "action": "initial_field", "card": cid})
                return [ns]
            if st["planned_field"].get(cid, 0) > st["planned_claimed"].get(cid, 0):
                ns = clone_state(st)
                ns["planned_claimed"][cid] += 1
                ns["trace"].append({"goal": goal, "action": "claim_planned", "card": cid})
                return [ns]
        nrm = {"op": "normal_summon", "card": cid}
        if C.is_monster(cid) and not C.is_extra(cid) and C.level(cid) <= 4:
            ns = clone_state(st)
            ns["planned_field"][cid] += 1
            if not reuse:
                ns["planned_claimed"][cid] += 1
            ns["planned_events"].append(("EVENT_SUMMON_SUCCESS", cid))
            ns["steps"].append(nrm)
            ns["goals"] = list(rest) + [{"k": "hand", "card": cid}]
            ns["trace"].append({"goal": goal, "action": "normal_summon", "card": cid})
            decisions.append(ns)
        base_planned = st["planned_field"][cid]
        for ch in _self_special(cid, st, cfg, rest, {"goal": goal}):
            if not reuse and ch["planned_field"][cid] > base_planned:
                ch["planned_claimed"][cid] += 1
            decisions.append(ch)
        for ch in _revive_providers(cid, st, cfg, rest, {"goal": goal}):
            if not reuse and ch["planned_field"][cid] > base_planned:
                ch["planned_claimed"][cid] += 1
            decisions.append(ch)
        return decisions
    if k == "hand":
        cid = goal["card"]
        decisions += _hand_initial(cid, st, cfg, {"goal": goal})
        decisions += _search_providers(cid, st, cfg, rest, {"goal": goal})
        return decisions
    if k == "grave":
        cid = goal["card"]
        if st["initial_grave"].get(cid, 0):
            ns = clone_state(st)
            ns["initial_grave"][cid] -= 1
            ns["trace"].append({"goal": goal, "action": "initial_grave", "card": cid})
            return [ns]
        if st["grave_produced"].get(cid, 0):
            ns = clone_state(st)
            ns["grave_produced"][cid] -= 1
            ns["trace"].append({"goal": goal, "action": "planned_grave", "card": cid})
            return [ns]
        if not goal.get("deferred"):
            g2 = dict(goal, deferred=True)
            ns = clone_state(st)
            ns["goals"] = [g2] + rest
            ns["trace"].append({"goal": goal, "action": "defer_grave"})
            return [ns]
        return []
    if k == "event_self" or k == "event_other":
        if _event_match(st, goal):
            ns = clone_state(st)
            ns["trace"].append({"goal": goal, "action": "event_matched"})
            return [ns]
        if not goal.get("deferred") and _pending_on_field(st, goal.get("source")):
            g2 = dict(goal, deferred=True)
            ns = clone_state(st)
            ns["goals"] = [g2] + rest
            ns["trace"].append({"goal": goal, "action": "defer_event"})
            return [ns]
        return []
    if k == "field_any":
        if (sum(cfg["field_all"].values()) or
                sum(st["planned_field"].values()) or
                any(g.get("k") == "on_field" for g in st["goals"])):
            ns = clone_state(st)
            ns["trace"].append({"goal": goal, "action": "field_any_ok"})
            return [ns]
        return []
    return []
