"""Support helpers for abstract activated-effect operators."""
from .filters import LOCATION_BITS, card_matches_filter
from .state import (add_grave, add_locks, add_removed, clone, effect_key,
                    field_entries_for, mark_used, select_candidates,
                    szone_entries_for, take)


def short_locs(locs):
    return [LOCATION_BITS.get(x, x) for x in (locs or ())]


def trigger_ready(state, code, e, facts=None):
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
            cands = [ev[1] for ev in evs if ev[0] == event]
            if e.get("trigger_exclude_self"):
                cands = [c for c in cands if int(c) != int(code)]
            elif e.get("trigger_self_only"):
                cands = [c for c in cands if int(c) == int(code)]
            if "EFFECT_TYPE_SINGLE" in (e.get("types") or ()):
                cands = [c for c in cands if int(c) == int(code)]
            flt = e.get("trigger_event_filter")
            if flt:
                fx = facts or {}
                cands = [c for c in cands
                         if card_matches_filter(
                             (fx.get(int(c)) or {}).get("db"), flt)]
            return bool(cands)
        if event == "EVENT_BE_MATERIAL":
            flt = e.get("trigger_event_filter")
            fx = facts or {}
            self_single = ("EFFECT_TYPE_SINGLE" in (e.get("types") or ()) or
                           bool(e.get("trigger_self_only")))
            for ev in evs:
                if ev[0] != "EVENT_BE_MATERIAL":
                    continue
                mat = int(ev[1])
                res = int(ev[2]) if len(ev) > 2 else 0
                if e.get("trigger_exclude_self") and mat == int(code):
                    continue
                if self_single and mat != int(code):
                    continue
                if flt and not card_matches_filter(
                        (fx.get(res) or {}).get("db"), flt):
                    continue
                return True
            return False
    return True


def can_use_effect(state, facts, code, e):
    if not trigger_ready(state, code, e, facts):
        return False
    if e.get("requires_emz_empty"):
        if any(int(seq) >= 5 for seq in state["field"]):
            return False
    if e.get("lp_gate"):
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
    bases = []
    det = e.get("cost_detach")
    if det:
        for seq, v in field_entries_for(state, code):
            mats = list(v.get("materials") or ())
            if len(mats) < int(det):
                continue
            ns0 = clone(state)
            removed = mats[:int(det)]
            ns0["field"][seq]["materials"] = tuple(mats[int(det):])
            for m in removed:
                add_grave(ns0, m)
            bases.append((ns0, {"cost_detach": removed}))
        if not bases:
            return
    else:
        bases = [(state, None)]
    sel = e.get("cost")
    if not sel:
        yield from bases
        return
    locs = set(sel.get("locations") or ())
    deck_only = bool(locs) and locs <= {"LOCATION_DECK", "LOCATION_EXTRA"}
    allow_self = deck_only or "ReleaseGroup" in (sel.get("call") or "")
    for base, cinfo in bases:
        for cost in select_candidates(base, facts, sel, actor=code):
            if cost == code and not allow_self:
                continue
            ns = clone(base)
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
            ci = dict(cinfo or {})
            ci.update({"cost": cost, "cost_from": moved})
            yield ns, ci


def effect_used(state, code, e):
    if e.get("count_limit") is None:
        return False
    return effect_key(code, e) in state["used"]


def finish_effect(ns, e, step):
    mark_used(ns, step.get("actor"), e)
    add_locks(ns, e.get("applies_locks"))
    return ns, step
