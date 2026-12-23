"""Pendulum trigger/cost/event and goal-check predicates."""
from collections import Counter

from ..r8 import core
from ..r8.filters import card_matches_filter
from .pendulum_orig import ORIG
from .pendulum_state import _loc_names, is_pendulum


def trigger_ready(state, code, e, facts=None):
    kind = e.get("kind")
    event = e.get("event")
    codes = e.get("codes") or ()
    evs = state.get("events") or ()
    if any(str(c).startswith("PHASE_") for c in codes):
        return False
    if event == "EVENT_CHAINING":
        return False
    if e.get("trigger_extra_faceup"):
        if (state.get("extra_faceup") or {}).get(int(code), 0) <= 0:
            return False
        return any(ev[0] == "EVENT_TO_DECK" and int(ev[1]) == int(code)
                   for ev in evs if len(ev) > 1)
    if kind in ("trigger_optional", "trigger_forced"):
        if event in ("EVENT_SUMMON_SUCCESS", "EVENT_SPSUMMON_SUCCESS",
                     "EVENT_FLIP_SUMMON_SUCCESS", "EVENT_MSET"):
            cands = [int(ev[1]) for ev in evs if ev[0] == event]
            if e.get("trigger_exclude_self"):
                cands = [c for c in cands if c != int(code)]
            elif e.get("trigger_self_only"):
                cands = [c for c in cands if c == int(code)]
            if "EFFECT_TYPE_SINGLE" in (e.get("types") or ()):
                cands = [c for c in cands if c == int(code)]
            flt = e.get("trigger_event_filter")
            if flt:
                fx = facts or {}
                cands = [c for c in cands if card_matches_filter(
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
    if e.get("requires_emz_empty") and any(
            int(seq) >= 5 for seq in state["field"]):
        return False
    if e.get("lp_gate"):
        return False
    kind = e.get("kind")
    actions = e.get("actions") or ()
    if kind == "activate":
        for _seq, v in state["szone"].items():
            if v.get("code") == code and v.get("faceup", True) and actions:
                return True
        return False
    for loc in _loc_names(e.get("source_locations")):
        if loc == "hand" and state["hand"].get(code, 0) > 0:
            return True
        if loc in ("field", "mzone"):
            for seq, v in state["field"].items():
                if v["code"] == code:
                    if e.get("condition_requires_center") and seq != 2:
                        continue
                    return True
        if loc == "szone":
            if any(v["code"] == code and v.get("faceup", True)
                   for v in state["szone"].values()):
                return True
        if loc == "pzone":
            if code in (state.get("pzone") or {}).values():
                return True
        if loc == "extra_faceup":
            if (state.get("extra_faceup") or {}).get(code, 0) > 0:
                return True
        if loc == "grave" and state["grave"].get(code, 0) > 0:
            return True
        if loc == "removed" and state["removed"].get(code, 0) > 0:
            return True
        if loc == "onfield":
            if any(v["code"] == code for v in state["field"].values()) or \
               any(v["code"] == code for v in state["szone"].values()) or \
               code in (state.get("pzone") or {}).values():
                return True
    return False

def events_after(facts, prev_state, step):
    out = set(ORIG["events_after"](facts, prev_state, step) or ())
    op = step.get("op")
    if op == "pendulum_summon":
        for t in step.get("targets") or ():
            out.add(("EVENT_SPSUMMON_SUCCESS", int(t)))
    if op in ("proc_summon",) and step.get("target"):
        out.add(("EVENT_SPSUMMON_SUCCESS", int(step["target"])))
    for c in step.get("extra_faceup_moved") or ():
        out.add(("EVENT_TO_DECK", int(c)))
    if op in ("pzone_destroy_draw", "pzone_destroy"):
        out.add(("EVENT_TO_DECK", int(step.get("actor") or 0)))
    return frozenset(out)

def state_goal_missing_r11(state, goal):
    left = ORIG["goal_missing"](state, goal)
    if not left:
        return left
    from ..r8.core import normalize_goal
    g = normalize_goal(goal)
    req = Counter(g["faceup_szone"])
    sz = Counter(v["code"] for v in state["szone"].values()
                 if v.get("faceup", True))
    pz = Counter(int(c) for c in (state.get("pzone") or {}).values())
    cover = {code: min(max(0, need - sz[code]), pz[code])
             for code, need in req.items()}
    out = []
    for item in left:
        if item[0] == "faceup_szone" and cover.get(item[1], 0) > 0:
            cover[item[1]] -= 1
            continue
        out.append(item)
    return out

def state_goal_holds_r11(state, goal):
    g = ORIG["normalize_goal"](goal)
    if not (g["field"] or g["faceup_szone"] or g["set_szone"] or g["hand"]):
        return False
    return not state_goal_missing_r11(state, g)
