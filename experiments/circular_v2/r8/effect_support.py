"""Support helpers for abstract activated-effect operators."""
from .filters import LOCATION_BITS
from .state import (add_grave, add_locks, add_removed, clone, effect_key,
                    field_entries_for, mark_used, select_candidates,
                    szone_entries_for, take)


def short_locs(locs):
    return [LOCATION_BITS.get(x, x) for x in (locs or ())]


def trigger_ready(state, code, e):
    kind = e.get("kind")
    event = e.get("event")
    codes = e.get("codes") or ()
    if any(str(c).startswith("PHASE_") for c in codes):
        return False
    if event == "EVENT_CHAINING":
        return False
    evs = state.get("events") or ()
    if kind in ("trigger_optional", "trigger_forced"):
        if event in ("EVENT_SUMMON_SUCCESS", "EVENT_SPSUMMON_SUCCESS",
                     "EVENT_FLIP_SUMMON_SUCCESS", "EVENT_MSET"):
            return any(ev == event for ev, _c in evs)
        if event == "EVENT_BE_MATERIAL":
            if code not in state.get("be_material", ()):
                return False
            return any(ev == "EVENT_BE_MATERIAL" for ev, _c in evs)
    return True


def can_use_effect(state, facts, code, e):
    if not trigger_ready(state, code, e):
        return False
    kind = e.get("kind")
    actions = e.get("actions") or ()
    if kind == "activate":
        for _seq, v in szone_entries_for(state, code):
            if v.get("faceup", True) and actions:
                return True
        return False
    srcs = short_locs(e.get("source_locations"))
    for loc in srcs:
        if loc == "hand" and state["hand"][code] > 0:
            return True
        if loc in ("field", "mzone"):
            for seq, _v in field_entries_for(state, code):
                if e.get("condition_requires_center") and seq != 2:
                    continue
                return True
        if loc == "szone":
            for _seq, v in szone_entries_for(state, code):
                if v.get("faceup", True):
                    return True
        if loc == "grave" and state["grave"][code] > 0:
            return True
        if loc == "removed" and state["removed"][code] > 0:
            return True
        if loc == "onfield":
            if field_entries_for(state, code) or szone_entries_for(state, code):
                return True
    return False


def cost_states(state, facts, code, e):
    sel = e.get("cost")
    if not sel:
        yield state, None
        return
    for cost in select_candidates(state, facts, sel, actor=code):
        if cost == code:
            continue
        ns = clone(state)
        moved = None
        for loc in sel.get("locations") or ():
            if take(ns, loc, cost):
                moved = loc
                break
        if moved is None:
            continue
        if "cost_banish" in (e.get("actions") or ()):
            add_removed(ns, cost)
        else:
            add_grave(ns, cost)
        yield ns, {"cost": cost, "cost_from": moved}


def effect_used(state, code, e):
    if e.get("count_limit") is None:
        return False
    return effect_key(code, e) in state["used"]


def finish_effect(ns, e, step):
    mark_used(ns, step.get("actor"), e)
    add_locks(ns, e.get("applies_locks"))
    return ns, step
