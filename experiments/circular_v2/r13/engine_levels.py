"""Evaluate L0-L6 verification levels from an engine run record."""
from .engine_effect_check import _ops_check, _fallback_change

LEVEL_NAMES = [
    "L0_static_candidate", "L1_abstract_satisfiable",
    "L2_engine_preconditions_legal", "L3_target_activation_opportunity",
    "L4_target_resolves", "L5_target_effect_resource_change",
    "L6_full_route_replay",
]


def _init_counts(spec):
    return {
        "0": {"hand": len(spec.get("hand") or ()),
              "mzone": len(spec.get("mzone") or ()),
              "szone": len(spec.get("szone") or ()),
              "grave": 0, "removed": 0, "fzone": 0, "extra": 0},
        "1": {"hand": len(spec.get("opp_hand") or ()),
              "mzone": len(spec.get("opp_mzone") or ()),
              "szone": len(spec.get("opp_szone") or ()),
              "grave": 0, "removed": 0, "fzone": 0, "extra": 0},
    }


def _final_counts(final):
    z = (final or {}).get("zones") or {}
    out = {}
    for side in ("0", "1"):
        out[side] = {loc: len(z.get(side, {}).get(loc) or ())
                     for loc in ("hand", "mzone", "szone", "grave",
                                 "removed", "fzone", "extra")}
    return out


def _target_step(plan, target):
    for i, s in enumerate(plan.get("schedule") or ()):
        if s.get("card") == target and \
                (s.get("prov") or {}).get("rule") == "v2:activate":
            return i, s
    return None, None


def _target_events(ev, target):
    acts = [i for i, e in enumerate(ev)
            if e.get("kind") == "chain_activate" and e.get("code") == target]
    if not acts:
        return None, {"activated": False}
    a = acts[-1]
    end = next((j for j in range(a + 1, len(ev))
                if ev[j].get("kind") == "chain_end"), len(ev))
    seg = ev[a:end]
    kinds = [e.get("kind") for e in seg]
    negated = "chain_negated" in kinds
    solved = "chain_solved" in kinds
    return a, {"activated": True, "negated": negated, "solved": solved,
               "chain_activate_i": a, "segment_end": end}


def _prefix_ok(plan, target_idx, rec):
    steps = plan.get("schedule") or ()
    used = set((rec.get("policy") or {}).get("used_steps") or ())
    ev = rec.get("events_full") or []
    acts = {e.get("code") for e in ev if e.get("kind") == "chain_activate"}
    for j in range(target_idx if target_idx is not None else len(steps)):
        s = steps[j]
        if j in used:
            continue
        op, cid = s.get("op"), s.get("card")
        if op in ("trigger_effect", "chain_activate", "activate_card",
                  "activate_spell") and cid in acts:
            continue
        if op == "summon" and any(
                e.get("kind") == "move" and e.get("code") == cid and
                (e.get("to") or {}).get("location") == 4 for e in ev):
            continue
        if op in ("set_trap", "mset") and any(
                e.get("kind") == "move" and e.get("code") == cid and
                (e.get("to") or {}).get("location") == 8 for e in ev):
            continue
        return False, {"step": s.get("sid"), "op": op, "card": cid}
    return True, None


def evaluate_levels(plan, rec, replay_ok=None, replay_diff=None):
    target = int(plan["target_card"])
    spec = rec.get("spec") or {}
    final = rec.get("final") or {}
    ev = rec.get("events_full") or []
    pol = rec.get("policy") or {}
    init = _init_counts(spec)
    fin = _final_counts(final)
    lp0, lp1 = (final.get("lp") or [8000, 8000])
    t_idx, t_step = _target_step(plan, target)
    act_i, tev = _target_events(ev, target)
    offered = bool(pol.get("offered"))
    prefix_ok, prefix_bad = _prefix_ok(plan, t_idx, rec)
    failures = pol.get("failures") or []
    prompt_err = bool(rec.get("st") and rec["st"].get("prompt_error"))
    l0 = bool(plan.get("satisfiable", True))
    l1 = bool(plan.get("satisfiable")) and not (plan.get("open_conditions") or ())
    l2 = bool(prefix_ok and not failures and not prompt_err and
              (offered or tev.get("activated")))
    l3 = offered or bool(tev.get("activated"))
    l4 = bool(tev.get("activated") and tev.get("solved") and
              not tev.get("negated"))
    outcomes = (t_step or {}).get("outcomes") or []
    if tev.get("activated"):
        ops_detail = _ops_check(outcomes, target, ev, act_i, init, fin,
                                lp0, lp1)
        known = [d for d in ops_detail if d.get("checked", True) is not False]
        if known:
            l5 = any(d.get("ok") for d in known)
            l5_rule = {"ops": ops_detail}
        else:
            ok, rule = _fallback_change(init, fin, lp0, lp1, target, ev, act_i)
            l5 = ok
            l5_rule = {"fallback": rule}
    else:
        l5 = False
        l5_rule = {"not_activated": True}
    l6 = bool(replay_ok) and l5
    levels = {"L0": l0, "L1": l1, "L2": l2, "L3": l3, "L4": l4,
              "L5": l5, "L6": l6}
    verified = "L0"
    for i, key in enumerate(("L0", "L1", "L2", "L3", "L4", "L5", "L6")):
        if not levels[key]:
            break
        verified = LEVEL_NAMES[i]
    reason = None
    if not l1:
        reason = "open_conditions_or_unsatisfiable"
    elif not l2:
        if prompt_err:
            reason = "protocol_unsupported"
        elif failures:
            reason = failures[0].get("kind")
        elif not prefix_ok:
            reason = "precondition_step_not_executed"
        else:
            reason = "preconditions_unverified"
    elif not l4:
        if not tev.get("activated"):
            reason = "target_activation_not_observed"
        elif tev.get("negated"):
            reason = "target_activation_negated"
        else:
            reason = "target_not_resolved"
    elif not l5:
        reason = "no_expected_resource_change"
    elif not l6:
        reason = "replay_mismatch" if replay_ok is not None else None
        if replay_ok is None:
            reason = "replay_not_run"
    return {
        "levels": levels, "verified_level": verified, "level_ok": l6,
        "failure_reason": reason, "target_activated": tev.get("activated"),
        "target_negated": tev.get("negated"),
        "target_offered": offered, "offered_count": len(pol.get("offered") or ()),
        "prefix_ok": prefix_ok, "prefix_bad": prefix_bad,
        "init_counts": init, "final_counts": fin,
        "lp": [lp0, lp1], "resource_check": l5_rule, "replay_diff": replay_diff,
        "event_kinds": _event_kinds(ev),
    }


def _event_kinds(ev):
    out = {}
    for e in ev:
        k = e.get("kind")
        if k:
            out[k] = out.get(k, 0) + 1
    return out
