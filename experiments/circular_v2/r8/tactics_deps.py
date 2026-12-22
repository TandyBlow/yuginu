"""Ablation and copy-reduction dependency classification for Tactic records."""
from collections import Counter

from .executor import PlanExecutor
from .planner import plan_search


def _copy_spec(spec):
    return {k: (list(v) if isinstance(v, list) else v)
            for k, v in spec.items()}


def remove_one(spec, code, zone=None):
    code = int(code)
    out = _copy_spec(spec)
    for z in ([zone] if zone else ["hand", "deck", "extra"]):
        if z in ("hand", "deck", "extra"):
            arr = list(spec.get(z, ()))
            if code in arr:
                arr.remove(code)
                out[z] = arr
                return out, z
    return None, None


def reduce_copies(spec, code, new_count, zone="deck"):
    code = int(code)
    out = _copy_spec(spec)
    arr = [int(x) for x in spec.get(zone, ())]
    cur = arr.count(code)
    if new_count >= cur:
        return None
    kept, removed = 0, 0
    new_arr = []
    for x in arr:
        if int(x) == code:
            if kept < new_count:
                new_arr.append(int(x))
                kept += 1
            else:
                removed += 1
        else:
            new_arr.append(int(x))
    out[zone] = new_arr
    return out if removed else None


def _plan_dep_set(spec, plan, facts):
    hand0 = set(int(c) for c in spec.get("hand", ()))
    forb = set(int(c) for c in spec.get("forbidden", ()))
    hand_req, deck_req, extra_req = set(), set(), set()
    for s in plan:
        op = s.get("op")
        actor = s.get("actor")
        target = s.get("target")
        if actor in hand0 and op in ("normal_summon", "self_special") and \
                actor not in forb:
            hand_req.add(int(actor))
        if op == "search" and target is not None:
            deck_req.add(int(target))
        if s.get("cost_from") == "LOCATION_DECK" and s.get("cost") is not None:
            deck_req.add(int(s["cost"]))
        if op in ("synchro", "xyz", "link") and target is not None:
            extra_req.add(int(target))
    return {"hand": sorted(hand_req), "deck": sorted(deck_req),
            "extra": sorted(extra_req)}


def _run_variant(spec, goal, source, facts, max_expansions, time_limit,
                 script_source="lua"):
    res = plan_search(spec, goal, source=source, facts=facts,
                      algorithm="greedy", heuristic="goal_count",
                      max_expansions=max_expansions, time_limit=time_limit)
    stats = res.get("stats") or {}
    out = {"plan_solved": bool(res.get("solved")),
           "stop_reason": stats.get("stop_reason"),
           "expansions": stats.get("expansions"),
           "engine_verified": False}
    if res.get("solved"):
        out["dep_set"] = _plan_dep_set(spec, res["plan"], facts)
        ex = PlanExecutor(spec, res["plan"], goal, facts,
                          corpus=source.corpus, script_source=script_source)
        er = ex.run()
        out["engine_verified"] = bool(er.get("solved"))
        out["exec_failure"] = er.get("failure")
        out["plan_steps"] = len(res["plan"])
    return out


def _classify(v):
    if v.get("engine_verified"):
        return "alternative_discovered"
    if v.get("plan_solved"):
        return "abstract_only_alternative_engine_failed"
    if v.get("stop_reason") == "frontier_exhausted":
        return "proven_necessary_within_abstract_model"
    return "unknown_within_budget"


def analyze_dependencies(spec, goal, source, facts, tactic,
                         max_expansions=1200, time_limit=8.0,
                         script_source="lua"):
    forb = set(int(c) for c in spec.get("forbidden", ()))
    current_set = _plan_dep_set(spec, tactic.get("action_sequence") or [],
                                facts)
    cases = []
    for item in tactic.get("opening_requirements", {}).get(
            "required_hand_or_deck", ()):
        code = int(item["code"])
        if code in forb:
            continue
        if item.get("location") == "hand":
            variant, zone = remove_one(spec, code, "hand")
            if variant is None:
                continue
            v = _run_variant(variant, goal, source, facts, max_expansions,
                             time_limit, script_source)
            cases.append({
                "code": code, "change": "remove_from_hand",
                "used_in_current_route": True,
                "classification": _classify(v), **v})
        elif item.get("location") == "deck":
            deck_count = Counter(int(x) for x in spec.get("deck", ())).get(code, 0)
            for n in range(deck_count - 1, max(-1, deck_count - 4), -1):
                variant = reduce_copies(spec, code, max(0, n), "deck")
                if variant is None:
                    continue
                v = _run_variant(variant, goal, source, facts, max_expansions,
                                 time_limit, script_source)
                cases.append({
                    "code": code, "change": f"deck_copies_{deck_count}_to_{max(0, n)}",
                    "used_in_current_route": bool(
                        code in current_set["deck"] or
                        code in current_set["hand"]),
                    "classification": _classify(v), **v})
    for item in tactic.get("extra_requirements", ()):
        code = int(item["code"])
        if code in forb:
            continue
        variant, _zone = remove_one(spec, code, "extra")
        if variant is None:
            continue
        v = _run_variant(variant, goal, source, facts, max_expansions,
                         time_limit, script_source)
        cases.append({
            "code": code, "change": "remove_from_extra",
            "used_in_current_route": True,
            "classification": _classify(v), **v})
    alt_sets = []
    seen = set()
    for c in cases:
        if c.get("engine_verified") and c.get("dep_set"):
            key = tuple((k, tuple(c["dep_set"][k]))
                        for k in ("hand", "deck", "extra"))
            if key not in seen:
                seen.add(key)
                alt_sets.append(c["dep_set"])
    cur_key = tuple((k, tuple(current_set[k]))
                    for k in ("hand", "deck", "extra"))
    return {
        "goal": goal, "current_dependency_set": current_set,
        "cases": cases,
        "alternative_dependency_sets": alt_sets,
        "multiple_dependency_sets": bool(
            alt_sets and any(
                tuple((k, tuple(s[k])) for k in ("hand", "deck", "extra")) !=
                cur_key for s in alt_sets)),
    }
