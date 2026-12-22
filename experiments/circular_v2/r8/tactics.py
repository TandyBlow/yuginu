"""Extract structured Tactic records from engine-verified abstract plans."""
from collections import Counter

from .core import semantic_scope


def _step_effect(facts, step):
    fact = facts.get(int(step.get("actor", 0) or 0)) or {}
    for e in fact.get("effects", ()):
        if e.get("id") == step.get("effect_id"):
            return e
    return None


def _locks_for_step(facts, step):
    fact = facts.get(int(step.get("actor", 0) or 0)) or {}
    out = list((fact.get("locks") or {}).get("static", ()))
    e = _step_effect(facts, step)
    if e:
        out.extend(e.get("applies_locks") or ())
    return out


def _lock_summary(lock):
    return {k: lock.get(k) for k in (
        "required_race", "required_type", "required_attribute",
        "required_code", "extra_only", "duration", "unknown")
        if lock.get(k) not in (None, False, [], ())}


def extract_tactic(goal, spec, plan, exec_res, facts):
    hand0 = [int(c) for c in spec.get("hand", ())]
    forbidden = {int(c) for c in spec.get("forbidden", ())}
    deck_used = []
    extra_used = []
    costs = []
    opening = []
    normal_rights = 0
    ss_count = 0
    zones = []
    locks = []
    limits = []
    hands_consumed = set()
    for idx, step in enumerate(plan or ()):
        op = step.get("op")
        actor = step.get("actor")
        target = step.get("target")
        e = _step_effect(facts, step)
        if op == "normal_summon":
            normal_rights += 1
        if op in ("self_special", "special_summon", "synchro", "xyz", "link"):
            ss_count += 1
        if op in ("special_summon", "self_summon") and step.get("from") == "hand":
            if target is not None and int(target) not in forbidden:
                hands_consumed.add(int(target))
        if op == "normal_summon" and actor is not None and \
                int(actor) in hand0 and int(actor) not in forbidden:
            hands_consumed.add(int(actor))
        if step.get("from") == "hand" and target is not None and \
                int(target) not in forbidden:
            hands_consumed.add(int(target))
        if step.get("cost") is not None:
            costs.append({"step": idx, "op": op, "actor": actor,
                          "cost_code": int(step["cost"]),
                          "cost_from": step.get("cost_from"),
                          "effect_id": step.get("effect_id")})
            if step.get("cost_from") == "LOCATION_DECK":
                deck_used.append({"code": int(step["cost"]), "role": "cost",
                                  "step": idx, "actor": actor})
        if step.get("cost_detach"):
            costs.append({"step": idx, "op": op, "actor": actor,
                          "detached": list(step["cost_detach"]),
                          "effect_id": step.get("effect_id")})
        for t in step.get("tributes") or ():
            pass
        for t in step.get("tribute_codes") or ():
            costs.append({"step": idx, "op": op, "actor": actor,
                          "tribute": int(t)})
        if op == "search":
            if target is not None:
                deck_used.append({"code": int(target), "role": "search",
                                  "step": idx, "actor": actor})
        if op in ("synchro", "xyz", "link") and target is not None:
            extra_used.append({"code": int(target), "op": op, "step": idx,
                               "materials": list(step.get("materials") or ())})
        if step.get("zone") is not None:
            zones.append({"step": idx, "zone": "mzone",
                          "seq": int(step["zone"]), "op": op,
                          "actor": actor, "target": target})
        if step.get("szone_seq") is not None:
            zones.append({"step": idx, "zone": "szone",
                          "seq": int(step["szone_seq"]), "op": op,
                          "actor": actor, "target": target})
        if op == "self_special" and step.get("center_only"):
            zones.append({"step": idx, "zone": "mzone_center", "seq": 2})
        for lock in _locks_for_step(facts, step):
            locks.append({"step": idx, **_lock_summary(lock)})
        if e and e.get("count_limit") is not None:
            limits.append({"step": idx, "actor": int(actor or 0),
                           "effect_id": e.get("id"),
                           "count_limit": e.get("count_limit"),
                           "group": e.get("count_limit_group")})
    for c in sorted(hands_consumed):
        opening.append({"code": c, "location": "hand",
                        "initial_copies": hand0.count(c)})
    for c in sorted({x["code"] for x in deck_used}):
        opening.append({"code": c, "location": "deck",
                        "copies_used": sum(1 for x in deck_used
                                           if x["code"] == c)})
    extra_req = []
    for c in sorted({x["code"] for x in extra_used}):
        extra_req.append({"code": c,
                          "copies_needed": sum(1 for x in extra_used
                                               if x["code"] == c),
                          "methods": sorted({x["op"] for x in extra_used
                                             if x["code"] == c})})
    copies = Counter()
    for x in deck_used:
        copies[x["code"]] += 1
    for x in opening:
        if x["location"] == "hand":
            copies[x["code"]] += 1
    final = (exec_res or {}).get("final") or {}
    used_effects = [(int(s.get("actor") or 0), s.get("effect_id"))
                    for s in (plan or ()) if s.get("effect_id") is not None]
    avail = []
    for code in sorted(set(final.get("field_codes") or ()) |
                       set(final.get("hand_codes") or ()) |
                       set(final.get("grave") or ())):
        fact = facts.get(int(code)) or {}
        if fact.get("missing_source") or fact.get("unknown"):
            continue
        for e in fact.get("effects", ()):
            if (int(code), e.get("id")) in used_effects:
                continue
            if e.get("kind") in ("ignition", "quick", "trigger_optional",
                                 "trigger_forced", "activate") and \
                    (e.get("actions") or e.get("level_change")):
                avail.append({"code": int(code), "effect_id": e.get("id"),
                              "kind": e.get("kind"), "event": e.get("event"),
                              "actions": list(e.get("actions") or ())})
    return {
        "goal": dict(goal or {}),
        "opening_requirements": {
            "required_hand_or_deck": opening,
            "starter_candidates": [x["code"] for x in opening
                                   if x["location"] == "hand"],
        },
        "generic_costs": costs,
        "deck_requirements": {"cards": deck_used,
                              "copies_needed": {str(k): int(v)
                                                for k, v in sorted(copies.items())}},
        "extra_requirements": extra_req,
        "normal_summon_rights": normal_rights,
        "special_summon_count": ss_count,
        "zone_requirements": zones,
        "activation_count_limits": limits,
        "restrictions": locks,
        "action_sequence": list(plan or ()),
        "resulting_state": final,
        "available_effects": avail,
    }
