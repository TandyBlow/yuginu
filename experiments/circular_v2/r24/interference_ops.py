"""Generic interference operations: negation, banish, tribute, analyze."""
import copy

from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches

from . import solver as SV
from . import transition as TR


def _summary(res):
    recs = [r for r in res.get("records") or ()
            if not r.get("path_stochastic")]
    eff = [r for r in recs if r["capability"]["effective"]]
    best = SV.best_record(res)
    st = best["state"] if best else None
    field = [x for x in (st.mzone + st.emz)
             if not x.get("token") and x["cid"] > 0] if st else []
    return {
        "effective": bool(eff),
        "cap_count": max((r["capability"]["cap_count"] for r in eff),
                         default=0),
        "terminal": bool(best and best["capability"]["terminal"]),
        "field_count": len(field),
        "field": [ID.name(x["cid"]) for x in field],
        "remaining_hand": [ID.name(x["cid"]) for x in st.hand] if st else [],
        "usable_hand_count": len(st.hand) if st else 0,
        "effective_paths": len(eff), "nodes": res.get("nodes"),
        "truncated": res.get("truncated"),
    }


def _neg_sem(cid, only_eid=None, all_effects=False):
    cs = copy.deepcopy(patches._semantics(int(cid)))
    for e in cs.get("effects") or ():
        if all_effects or e.get("eid") == only_eid:
            e["supplies"] = []
            e["locks"] = []
            e["trigger_like"] = False
    return cs


def negate_step(state, act, cap=2):
    """Apply an activation/trigger with all of its supplies removed."""
    cid = int(act.get("cid") or 0)
    eff = act.get("eff") or {}
    eid = eff.get("eid") or act.get("eid")
    if cid <= 0 or not eid:
        return []
    patches.install()
    prev = patches._VIRTUAL_SEMANTICS.get(cid)
    patches._VIRTUAL_SEMANTICS[cid] = _neg_sem(cid, only_eid=eid)
    try:
        return TR.step(state, act, cap=cap)
    finally:
        if prev is None:
            patches._VIRTUAL_SEMANTICS.pop(cid, None)
        else:
            patches._VIRTUAL_SEMANTICS[cid] = prev


def _explore(sv, state, depth, budget=80, negate_cid=None):
    patches.install()
    prev = None
    if negate_cid is not None:
        prev = patches._VIRTUAL_SEMANTICS.get(int(negate_cid))
        patches._VIRTUAL_SEMANTICS[int(negate_cid)] = _neg_sem(
            int(negate_cid), all_effects=True)
    try:
        res = sv.dfs(state, depth=max(1, depth), budget=budget)
    finally:
        if negate_cid is not None:
            if prev is None:
                patches._VIRTUAL_SEMANTICS.pop(int(negate_cid), None)
            else:
                patches._VIRTUAL_SEMANTICS[int(negate_cid)] = prev
    return res


def _field_monsters(st):
    return [x for x in st.mzone + st.emz
            if not x.get("token") and x["cid"] > 0]


def _first_step(trace, pred):
    for i, step in enumerate(trace or ()):
        if pred(i, step):
            return i, step
    return None, None


def analyze_state(st, depth=3, budget=100, choice_cap=2, solver=None):
    sv = solver or SV.Solver(choice_cap=choice_cap)
    base_res = _explore(sv, st, depth, budget)
    base = _summary(base_res)
    best = SV.best_record(base_res)
    recs = [r for r in base_res.get("records") or ()
            if r.get("trace") and not r.get("path_stochastic")]
    best_act = max(recs, key=lambda r: (r["capability"]["cap_count"],
                                        -r["depth"])) if recs else None
    out = {"none": base, "scenarios": {}}
    if best_act is None:
        return out
    trace = best_act.get("trace") or []

    i, step = _first_step(trace, lambda i, s: (s.get("act") or {}).get(
        "type") in ("activate", "trigger"))
    if step is not None:
        s0 = step.get("state_before")
        acts = [o for o in negate_step(s0, step["act"], cap=choice_cap)]
        if not acts:
            out["scenarios"]["negate_first_activation"] = {
                "effective": False, "note": "negated activation has no "
                "successor state"}
        else:
            res = _explore(sv, acts[0]["state"], depth - i - 1, budget)
            out["scenarios"]["negate_first_activation"] = _summary(res)

    j, jstep = _first_step(trace, lambda i, s: bool(
        _field_monsters((s.get("state") or st)) and
        len(_field_monsters(s["state"])) > len(_field_monsters(
            s.get("state_before") or st))))
    if jstep is not None:
        stj = jstep["state"]
        monsters = _field_monsters(stj)
        if monsters:
            res = _explore(sv, stj, depth - j - 1, budget,
                           negate_cid=monsters[-1]["cid"])
            out["scenarios"]["negate_first_monster_effect"] = _summary(res)

    k, kstep = _first_step(trace, lambda i, s: any(
        x.get("cid", 0) > 0 for x in (s.get("state").grave
                                      if s.get("state") else ())))
    if kstep is not None:
        s2 = kstep["state"].clone()
        grave_real = [x for x in s2.grave if x.get("cid", 0) > 0]
        if grave_real:
            card = grave_real[0]
            s2.grave = [x for x in s2.grave if x["uid"] != card["uid"]]
            s2.removed.append(card)
            res = _explore(sv, s2, depth - k - 1, budget)
            out["scenarios"]["banish_grave_card"] = _summary(res)

    m, mstep = _first_step(trace, lambda i, s: len(
        _field_monsters(s.get("state"))) >= 2)
    if mstep is None:
        m, mstep = _first_step(trace, lambda i, s: len(
            _field_monsters(s.get("state"))) >= 1)
    if mstep is not None:
        s3 = mstep["state"].clone()
        gone = _field_monsters(s3)
        for x in gone:
            for z in ("mzone", "emz"):
                setattr(s3, z, [y for y in getattr(s3, z)
                                if y["uid"] != x["uid"]])
            s3.grave.append(x)
        res = _explore(sv, s3, depth - m - 1, budget)
        out["scenarios"]["nibiru_tribute_field"] = _summary(res)
        out["scenarios"]["nibiru_tribute_field"]["tributed"] = [
            ID.name(x["cid"]) for x in gone]

    if len(trace) >= 2:
        sec = trace[1]
        s4 = sec.get("state_before")
        if s4 is not None:
            outs = negate_step(s4, sec["act"], cap=choice_cap)
            if outs:
                res = _explore(sv, outs[0]["state"], depth - 1 - 1, budget)
                out["scenarios"]["negate_second_action"] = _summary(res)
    for k2, v in out["scenarios"].items():
        v["delta_cap_vs_none"] = v.get("cap_count", 0) - base["cap_count"]
        v["continued"] = bool(v.get("effective"))
    return out
