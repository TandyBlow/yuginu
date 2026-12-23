"""Turn verified tactic records into route constraints for probability."""
from collections import Counter

from ..card_data import FILLERS
from ..r8.filters import card_matches_filter
from ..r8.goalcheck import normalize_goal

FILLER_SET = set(int(x) for x in FILLERS)


def _pool_codes(spec):
    """Main-deck card pool: only these can appear in an opening hand."""
    codes = set(int(x) for x in spec.get("deck", ()))
    codes.update(int(x) for x in spec.get("hand", ()))
    return sorted(c for c in codes if c not in FILLER_SET)


def _effect(facts, actor, effect_id):
    fact = facts.get(int(actor or 0)) or {}
    return next((e for e in fact.get("effects", ())
                 if e.get("id") == effect_id), None)


def _eligible_for_cost(spec, facts, step, cost_entry, pool_codes):
    actor = int(step.get("actor") or 0)
    e = _effect(facts, actor, step.get("effect_id"))
    filt = (e or {}).get("cost", {}).get("filter") if e else None
    if not filt:
        filt = (cost_entry or {}).get("filter")
    if not filt:
        return None, []
    sel = (e or {}).get("selection") or {}
    target = step.get("target")
    attr_diff = bool((sel.get("filter") or {}).get("attribute_diff"))
    target_attr = None
    if attr_diff and target is not None:
        tdb = (facts.get(int(target)) or {}).get("db") or {}
        target_attr = int(tdb.get("attribute", 0))
    out = []
    for code in pool_codes:
        if code in FILLER_SET:
            continue
        if step.get("op") == "self_summon" and actor == int(step.get("target", 0) or 0) \
                and code == actor:
            continue
        db = (facts.get(code) or {}).get("db")
        if not db:
            continue
        if not card_matches_filter(db, filt, exclude_code=actor):
            continue
        if attr_diff and target_attr is not None and \
                int(db.get("attribute", 0)) == target_attr:
            continue
        out.append(code)
    return filt, sorted(set(out))


def route_from_tactic(tactic, spec, facts):
    """Return probability route dict, plus diagnostic detail."""
    events = tactic.get("resource_flow_events") or []
    plan = tactic.get("symbolic_actions") or []
    pool = _pool_codes(spec)
    cost_entries = {int(x["step"]): x for x in
                    (tactic.get("generic_hand_costs") or [])}
    generic = []
    generic_steps = set()
    for ev in events:
        if ev.get("role") != "cost" or ev.get("from") != "hand":
            continue
        if ev.get("origin") != "hand":
            continue
        i = int(ev.get("step", -1))
        if i < 0 or i >= len(plan):
            continue
        step = plan[i]
        filt, elig = _eligible_for_cost(spec, facts, step, cost_entries.get(i),
                                        pool)
        if filt is None or not elig:
            continue
        generic.append({
            "step": i, "actor": step.get("actor"),
            "effect_id": step.get("effect_id"),
            "target": step.get("target"),
            "filter": filt, "eligible": elig,
            "actual_code": int(ev["code"]),
            "need": 1,
        })
        generic_steps.add(i)
    # Non-generic hand requirements (generic costs are checked separately).
    hand_min = Counter()
    cons = Counter()
    ret = Counter()
    for ev in events:
        c = int(ev.get("code", 0) or 0)
        if c in FILLER_SET:
            continue
        if ev.get("from") == "hand":
            i = int(ev.get("step", -1))
            if ev.get("role") == "cost" and i in generic_steps:
                continue
            cons[c] += 1
            hand_min[c] = max(hand_min[c], cons[c] - ret[c])
        if ev.get("to") == "hand":
            ret[c] += 1
    deck_min = {int(k): int(v) for k, v in
                (tactic.get("deck_requirements", {}).get("min_copies") or {}).items()
                if int(v) > 0}
    extra_min = {int(k): int(v) for k, v in
                 (tactic.get("extra_requirements", {}).get("min_copies") or {}).items()
                 if int(v) > 0}
    runtime = list(tactic.get("runtime_required") or ())
    if tactic.get("filler_cost_placeholders"):
        runtime.append({"kind": "unmodeled_filler_cost",
                        "detail": tactic["filler_cost_placeholders"]})
    impossible = False
    # A filter that cannot be paid from the card pool is impossible for this pool.
    for ev in events:
        if ev.get("role") == "cost" and ev.get("from") == "hand" and \
                int(ev.get("step", -1)) not in generic_steps and \
                int(ev.get("code", 0)) in FILLER_SET:
            impossible = True
    route = {
        "route_id": tactic.get("tactic_id"),
        "goal": tactic.get("goal"),
        "hand_min": {c: int(n) for c, n in sorted(hand_min.items()) if int(n) > 0},
        "deck_min": dict(sorted(deck_min.items())),
        "extra_min": dict(sorted(extra_min.items())),
        "generic": generic,
        "normal": bool((tactic.get("normal_summon_requirements") or {}).get(
            "required")),
        "runtime": runtime,
        "unknown": bool(runtime) and not generic and False,
        "impossible": impossible,
        "source": tactic.get("source"),
    }
    return route


def route_from_tactic_exact(tactic, spec, facts):
    """Route plus diagnostics about generic cost extraction."""
    route = route_from_tactic(tactic, spec, facts)
    return route


def routes_from_tactics(tactics, spec_by_tactic, facts_by_tactic):
    out = []
    for t in tactics:
        key = t.get("source", {}).get("spec_key")
        spec = spec_by_tactic[key]
        facts = facts_by_tactic[key]
        out.append(route_from_tactic(t, spec, facts))
    return out


def goal_conditions(goal):
    return normalize_goal(goal)
