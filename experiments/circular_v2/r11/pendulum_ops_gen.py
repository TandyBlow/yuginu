"""Pendulum placement, pendulum summon and operator generation."""
import itertools
from collections import Counter

from ..r8 import state as st8
from ..r8.core import TYPE_PENDULUM, decode_level
from . import pendulum as P
from .pendulum_ops_eff import _redirect_pendulum, effect_ops_r11

BASE_GENERATE_OPS = None


def _codes(step):
    out = set()
    for k in ("actor", "target", "cost", "tuner"):
        if step.get(k) is not None:
            out.add(int(step[k]))
    for k in ("materials", "tribute_codes", "cost_detach", "non_tuner",
              "targets", "extra_faceup_moved"):
        for x in step.get(k) or ():
            out.add(int(x))
    return out

def _emit(state, facts, ns, step, constraints, forbidden, seen, source=None):
    forb = set(int(x) for x in (forbidden or ()))
    if forb and (_codes(step) & forb):
        return None
    if constraints is not None and not constraints.allows(step):
        return None
    ns["events"] = st8.events_after(facts, state, step)
    key = (st8.state_key(ns), step.get("op"), step.get("actor"),
           step.get("target"), step.get("effect_id"),
           tuple(step.get("materials") or ()),
           tuple(step.get("targets") or ()))
    if key in seen:
        return None
    seen.add(key)
    return ns, step

def _place_pzone_ops(state, facts, code, forbidden):
    if code in forbidden:
        return
    if not P.is_pendulum(facts, code):
        return
    for slot in (0, 4):
        if slot in state["szone"] or slot in (state.get("pzone") or {}):
            continue
        ns = st8.clone(state)
        ns["hand"][code] -= 1
        if ns["hand"][code] == 0:
            del ns["hand"][code]
        ns["pzone"][slot] = code
        yield ns, {"op": "place_pzone", "actor": code, "target": code,
                   "slot": slot, "zone": slot, "from": "hand"}

def _subsets(cands, maxk):
    if len(cands) <= 3:
        for k in range(1, min(maxk, len(cands)) + 1):
            yield from itertools.combinations(cands, k)
        return
    for c in cands[:6]:
        yield (c,)
    yield tuple(cands[:maxk])
    for pair in itertools.combinations(cands[:5], 2):
        yield pair

def _pendulum_summon_ops(state, facts, forbidden):
    if (-1, "pendulum_summon") in (state.get("used") or ()):
        return
    pz = state.get("pzone") or {}
    if 0 not in pz or 4 not in pz:
        return
    s_l = P.scale_of(facts, pz[0], 0)
    s_r = P.scale_of(facts, pz[4], 1)
    if s_l is None or s_r is None:
        return
    lo, hi = min(s_l, s_r), max(s_l, s_r)
    if hi - lo < 2:
        return
    cands = []
    for code, n in sorted(state["hand"].items()):
        if n <= 0 or code in forbidden:
            continue
        db = ((facts.get(code) or {}).get("db")) or {}
        if not (int(db.get("type", 0)) & 0x1):
            continue
        lv = decode_level(db)
        if lo < lv < hi:
            cands.append(("hand", int(code), lv))
    for code, n in sorted((state.get("extra_faceup") or {}).items()):
        if n <= 0 or code in forbidden:
            continue
        db = ((facts.get(code) or {}).get("db")) or {}
        if not (int(db.get("type", 0)) & TYPE_PENDULUM):
            continue
        lv = decode_level(db)
        if lo < lv < hi:
            cands.append(("extra_faceup", int(code), lv))
    free = [s for s in range(5) if s not in state["field"]]
    if not cands or not free:
        return
    maxk = min(len(cands), len(free))
    for subset in _subsets(cands, maxk):
        ns = st8.clone(state)
        targets, zones, ok = [], [], True
        for loc, code, lv in subset:
            if loc == "hand":
                if ns["hand"].get(code, 0) <= 0:
                    ok = False
                    break
                ns["hand"][code] -= 1
                if ns["hand"][code] == 0:
                    del ns["hand"][code]
            else:
                if ns["extra_faceup"].get(code, 0) <= 0:
                    ok = False
                    break
                ns["extra_faceup"][code] -= 1
                if ns["extra_faceup"][code] == 0:
                    del ns["extra_faceup"][code]
            seq = next((s for s in range(5) if s not in ns["field"]), None)
            if seq is None:
                ok = False
                break
            ns["field"][seq] = {
                "code": code, "level": int(lv), "position": 1,
                "materials": (), "normal_summoned": False, "has_level": True}
            targets.append(code)
            zones.append(seq)
        if not ok:
            continue
        ns["used"] = ns["used"] | {(-1, "pendulum_summon")}
        yield ns, {"op": "pendulum_summon", "actor": targets[0],
                   "targets": targets, "zones": zones}

def generate_ops_r11(state, facts, constraints=None, forbidden=frozenset()):
    seen = set()
    for ns, step in BASE_GENERATE_OPS(
            state, facts, constraints=constraints, forbidden=forbidden):
        _redirect_pendulum(state, ns, step, facts)
        item = _emit(state, facts, ns, step, constraints, forbidden, seen)
        if item:
            yield item
    for code in sorted(c for c, n in state["hand"].items() if n > 0):
        for ns, step in _place_pzone_ops(state, facts, code, forbidden):
            item = _emit(state, facts, ns, step, constraints, forbidden, seen)
            if item:
                yield item
    for ns, step in _pendulum_summon_ops(state, facts, forbidden):
        item = _emit(state, facts, ns, step, constraints, forbidden, seen)
        if item:
            yield item
    extra_codes = set(state["extra"]) | set(state.get("extra_faceup") or ())
    pz_codes = set((state.get("pzone") or {}).values())
    done = set()
    for code in sorted(extra_codes) + sorted(pz_codes):
        if code in done:
            continue
        done.add(code)
        fact = facts.get(int(code)) or {}
        for e in fact.get("effects", ()):
            if not (("proc_summon" in (e.get("actions") or ())) or
                    e.get("pzone_effect") or e.get("trigger_extra_faceup")):
                continue
            for ns, step in effect_ops_r11(state, facts, int(code), e,
                                           forbidden):
                item = _emit(state, facts, ns, step, constraints, forbidden,
                             seen)
                if item:
                    yield item
