"""Unified R25.6 tactic records built from r253 and r255 plans."""
import copy
import hashlib
import json

from experiments.circular_v2.r253 import tactic as T


def _cid_of(slot):
    return slot.get("source_cid") if slot.get("source_cid") is not None \
        else slot.get("cid")


def _counts(slots):
    out = {}
    for s in slots:
        c = _cid_of(s)
        if c is None:
            continue
        out[int(c)] = out.get(int(c), 0) + 1
    return out


def category(slots):
    H = slots
    named = 0
    cost = 0
    for s in H:
        if s.get("role") == "generic_cost" or \
                (s.get("k") == "match" and not (s.get("filters") or [])):
            cost += 1
        else:
            named += 1
    n = len(H)
    if named == 1 and cost == 0:
        return "one_card"
    if named == 1 and cost >= 1:
        return "pseudo_one"
    if n == 1:
        return "one_card"
    if n == 2:
        return "two_card"
    if n == 3:
        return "three_card"
    return "multi_card"


def _tag_ops(ops, slots):
    tags = []
    for op in ops:
        t = {"search": "search", "send_to_grave": "grave_setup",
             "revive": "revive", "summon_self": "self_summon",
             "summon_deck": "deck_summon",
             "summon_from_hand": "hand_summon",
             "destroy": "removal", "draw": "draw",
             "set_szone": "set_szone", "normal_summon": "normal_summon",
             "discard_effect": "discard_cost", "discard": "discard_cost",
             "xyz_summon": "xyz_summon", "special_summon": "self_summon"}.get(op)
        if t and t not in tags:
            tags.append(t)
    return tags


def _finish(rec):
    rec["category"] = category(rec["H"])
    rec["h_len"] = len(rec["H"])
    rec["h_named"] = sum(1 for s in rec["H"] if s.get("role") !=
                         "generic_cost" and (s.get("k") == "named" or
                                             (s.get("filters") or [])))
    rec["h_generic_cost"] = sum(1 for s in rec["H"] if
                                 s.get("role") == "generic_cost" or
                                 (s.get("k") == "match" and
                                  not (s.get("filters") or [])))
    if not rec.get("id"):
        key = json.dumps({"H": [T.slot_key(s) for s in rec["H"]],
                          "D": [T.slot_key(s) for s in rec["D"]],
                          "E": [T.slot_key(s) for s in rec["E"]],
                          "steps": rec.get("steps")},
                         sort_keys=True, ensure_ascii=False, default=str)
        rec["id"] = "r256-" + hashlib.sha256(key.encode()).hexdigest()[:12]
    return rec


def from_r253(t, goal, verification=None):
    slots = {z: list(copy.deepcopy(t.get(z) or ())) for z in ("H", "D", "E")}
    for z in ("H", "D", "E"):
        for s in slots[z]:
            if not s.get("role"):
                s["role"] = {"H": "opening", "D": "deck_required",
                             "E": "extra_required"}[z]
    steps = copy.deepcopy(t.get("A", {}).get("steps") or ())
    orig = t.get("A", {}).get("original_steps") or ()
    ops = []
    for s in orig:
        for k in ("op",):
            if s.get(k):
                ops.append(s[k])
        if s.get("search"):
            ops.append("search")
        if s.get("targets") and s.get("op") == "activate":
            ops.append("revive")
        if s.get("targets") and s.get("op") == "trigger":
            ops.append("revive")
    tags = _tag_ops(ops, slots["H"])
    tgt = t.get("A", {}).get("target") or goal.get("target")
    if goal.get("goal_level") == "G3" or goal.get("granted_by"):
        for x in ("granted_negate", "negate"):
            if x not in tags:
                tags.append(x)
    if "xyz_summon" not in tags and tgt is not None:
        tags.append("xyz_summon")
    normal = sum(1 for s in orig if s.get("op") == "normal_summon")
    normal_cids = [int(s["card"]) for s in orig
                   if s.get("op") == "normal_summon" and s.get("card")]
    rec = {
        "id": t.get("id"), "source": "r253", "goal": dict(goal),
        "H": slots["H"], "D": slots["D"], "E": slots["E"],
        "required_main": _counts(slots["H"] + slots["D"]),
        "required_extra": _counts(slots["E"]),
        "template": steps, "steps": copy.deepcopy(orig), "target": tgt,
        "tags": tags, "normal_summons": normal,
        "normal_summon_cids": normal_cids,
        "orig": t, "verification": verification or {},
        "engine_verified": bool((verification or {}).get("ok")),
        "engine_level": (verification or {}).get("level"),
    }
    return _finish(rec)


def from_r255(plan, slots_info, verification=None):
    H, D, E = slots_info["H"], slots_info["D"], slots_info["E"]
    ops = []
    for s in plan.get("steps") or ():
        if s.get("op"):
            ops.append(s["op"])
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            if mv.get("op"):
                ops.append(mv["op"])
    tags = _tag_ops(ops, H)
    for p in plan.get("payoffs") or ():
        if p not in tags:
            tags.append(str(p))
    normal_cids = [int(s["card"]) for s in plan.get("steps") or ()
                   if s.get("op") == "normal_summon" and s.get("card")]
    rec = {
        "id": None, "source": "r255", "goal": None,
        "H": H, "D": D, "E": E,
        "required_main": dict(slots_info["required_main"]),
        "required_extra": dict(slots_info["required_extra"]),
        "template": copy.deepcopy(plan.get("steps") or ()),
        "steps": copy.deepcopy(plan.get("steps") or ()), "target": None,
        "tags": tags, "normal_summons": len(normal_cids),
        "normal_summon_cids": normal_cids,
        "generic_cost": slots_info.get("generic_cost") or [],
        "generic_deck_cost": slots_info.get("generic_deck_cost") or [],
        "orig": None, "plan": plan, "verification": verification or {},
        "engine_verified": bool((verification or {}).get("ok")),
        "engine_level": (verification or {}).get("level"),
    }
    return _finish(rec)


def bind(tactic, assignment):
    if tactic["source"] == "r253":
        mini = {"H": tactic["H"], "D": tactic["D"], "E": tactic["E"],
                "A": {"steps": tactic["template"],
                      "target": tactic.get("target")},
                "goal": tactic.get("goal") or {}}
        return T.bind_plan(mini, assignment)
    steps = copy.deepcopy(tactic["template"])
    maps = {"HAND": {}, "DECK": {}}
    for z, zone in (("H", "HAND"), ("D", "DECK")):
        for s in tactic.get(z) or ():
            if s.get("slot") in assignment and                     s.get("source_cid") is not None and                     str(s.get("role") or "").startswith("generic"):
                maps[zone][int(s["source_cid"])] = int(assignment[s["slot"]])
    for step in steps:
        for c in step.get("costs") or ():
            z = str(c.get("zone") or "").upper()
            if z in maps and int(c.get("cid") or 0) in maps[z]:
                c["cid"] = maps[z][int(c["cid"])]
    return {"steps": steps, "target": tactic.get("target"),
            "hand_req": {}}


def feasible(tactic, deck_c, hand_c, extra_c=None, state=None):
    """Deck/hand counts -> r253-style feasibility (uses slot matching)."""
    mini = {"H": tactic["H"], "D": tactic["D"], "E": tactic["E"],
            "S": {}, "R": {}, "id": tactic["id"]}
    return T.feasible(mini, deck_c, hand_c, state=state, extra=extra_c)
