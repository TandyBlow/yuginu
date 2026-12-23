"""Structured Tactic records with entity/resource-flow provenance."""
import hashlib
import json
from collections import Counter, defaultdict

from ..r8.tactics import extract_tactic
from . import resource_flow


def canonical_goal(goal):
    g = goal or {}
    out = {}
    for k in ("field", "faceup_szone", "set_szone", "hand"):
        out[k] = sorted(int(x) for x in (g.get(k) or ()))
    out["normal_used"] = g.get("normal_used")
    return out


def goal_key(goal):
    return json.dumps(canonical_goal(goal), sort_keys=True, ensure_ascii=True)


def _cost_filters(facts, plan):
    out = []
    for i, s in enumerate(plan or ()):
        if s.get("cost") is None:
            continue
        actor = int(s.get("actor") or 0)
        fact = facts.get(actor) or {}
        e = next((x for x in fact.get("effects", ())
                  if x.get("id") == s.get("effect_id")), None)
        out.append({"step": i, "actor": actor, "effect_id": s.get("effect_id"),
                    "cost": int(s["cost"]),
                    "cost_from": s.get("cost_from"),
                    "filter": (e or {}).get("cost") if e else None})
    return out


def _tactic_id(goal, plan, source):
    text = json.dumps({"goal": goal, "plan": plan, "source": source},
                      sort_keys=True, ensure_ascii=True, default=str)
    return "tac_" + hashlib.sha256(text.encode()).hexdigest()[:16]


def extract(row, spec, facts, source_meta=None):
    p = row.get("plan")
    plan = p.get("steps") if isinstance(p, dict) else p
    if isinstance(plan, dict):
        plan = plan.get("steps") or []
    plan = plan or []
    goal = row.get("goal") or {}
    final = row.get("final_summary") or (row.get("exec") or {}).get("final") or {}
    ledger = resource_flow.simulate(spec, plan, facts)
    flow = resource_flow.summarize(ledger)
    old = extract_tactic(goal, spec, plan, {"final": final}, facts)
    source_meta = dict(source_meta or {})
    source_meta.setdefault("starter", (spec.get("hand") or [None])[0]
                           if spec.get("hand") else None)
    source_meta.setdefault("deck_hash", row.get("deck_hash"))
    source_meta.setdefault("config_hash", row.get("config_hash"))
    source_meta.setdefault("seed", spec.get("seed"))
    source_meta.setdefault("script_source", row.get("script_source", "lua"))
    initial_hand_codes = [int(c) for c in spec.get("hand", ())]
    used_initial = sorted({e["code"] for e in flow["events"]
                           if e.get("origin") == "hand"})
    starter_candidates = [c for c in used_initial if c in initial_hand_codes]
    runtime = []
    if flow["flow_errors"]:
        runtime.append({"kind": "resource_flow_errors",
                        "detail": flow["flow_errors"]})
    if flow["filler_cost_placeholders"]:
        runtime.append({"kind": "filler_cost_requires_real_card",
                        "detail": flow["filler_cost_placeholders"]})
    runtime.extend(old.get("unknown", []))
    tac = {
        "tactic_id": _tactic_id(goal, plan, source_meta),
        "goal": canonical_goal(goal),
        "goal_key": goal_key(goal),
        "source": source_meta,
        "starter_requirements": {
            "hand_required": flow["hand_requirements"],
            "starter_candidates_used_from_hand": starter_candidates,
            "initial_hand": sorted(initial_hand_codes),
            "initial_hand_used_codes": used_initial,
        },
        "concrete_hand_costs": [
            {k: e.get(k) for k in ("step", "op", "code", "from", "instance_id",
                                   "origin")}
            for e in flow["events"] if e.get("role") == "cost"
            and e.get("from") == "hand"
            and int(e.get("code", 0)) not in resource_flow.FILLER_SET],
        "concrete_costs": [
            {k: e.get(k) for k in ("step", "op", "code", "from", "instance_id",
                                   "origin")}
            for e in flow["events"] if e.get("role") == "cost"
            and int(e.get("code", 0)) not in resource_flow.FILLER_SET],
        "generic_hand_costs": _cost_filters(facts, plan),
        "filler_cost_placeholders": flow["filler_cost_placeholders"],
        "deck_requirements": {
            "min_copies": flow["deck_requirements"],
            "details": [e for e in flow["events"] if e.get("from") == "deck"],
        },
        "extra_requirements": {
            "min_copies": flow["extra_requirements"],
            "details": [e for e in flow["events"] if e.get("from") == "extra"],
        },
        "grave_requirements": {
            "empty_start": not any(
                e.get("from") == "grave" and e.get("step") == 0
                for e in flow["events"]),
        },
        "zone_requirements": old.get("zone_requirements") or [],
        "normal_summon_requirements": {
            "rights": flow["normal_summon_rights"],
            "required": flow["normal_summon_rights"] > 0,
        },
        "restrictions": old.get("restrictions") or [],
        "activation_count_limits": old.get("activation_count_limits") or [],
        "symbolic_actions": plan,
        "resource_flow_events": flow["events"],
        "resource_flow_errors": flow["flow_errors"],
        "achieved_board": final,
        "remaining_resources": {
            "field": final.get("field_codes"),
            "faceup_szone": final.get("faceup_szone"),
            "set_szone": final.get("set_szone"),
            "hand": final.get("hand_codes"),
            "grave": final.get("grave"),
            "removed": final.get("removed"),
            "deck_counts": final.get("deck_counts"),
        },
        "available_effects": old.get("available_effects") or [],
        "verification_evidence": {
            "engine_verified": bool(row.get("engine_verified",
                                            row.get("outcome") == "engine_verified")),
            "steps_done": (row.get("exec") or {}).get("steps_done"),
            "plan_length": len(plan),
            "witness_entries": row.get("witness_entries") or [],
            "witness_trace": row.get("witness_trace") or [],
            "timings": row.get("timings"),
            "goal_missing": row.get("goal_missing"),
            "snapshot_check": row.get("snapshot_check"),
            "declared_hand": row.get("declared_hand"),
            "engine_initial_hand": row.get("engine_initial_hand"),
        },
        "initial_state": {
            "hand": {str(k): int(v) for k, v in
                     sorted(Counter(initial_hand_codes).items())},
            "deck": {str(k): int(v) for k, v in
                     sorted(Counter(int(x) for x in spec.get("deck", ())).items())},
            "extra": {str(k): int(v) for k, v in
                      sorted(Counter(int(x) for x in spec.get("extra", ())).items())},
        },
        "applicable_conditions": {
            "hand_min": flow["hand_requirements"],
            "deck_min": flow["deck_requirements"],
            "extra_min": flow["extra_requirements"],
            "normal_used": flow["normal_summon_rights"] > 0,
            "concrete_example": True,
        },
        "verified_alternatives": [],
        "runtime_required": runtime,
    }
    return tac


def group_by_goal(tactics):
    groups = defaultdict(list)
    for t in tactics:
        groups[t["goal_key"]].append(t)
    out = {}
    for key, items in groups.items():
        ids = [t["tactic_id"] for t in items]
        for t in items:
            t["verified_alternatives"] = [x for x in ids if x != t["tactic_id"]]
        out[key] = {"goal": items[0]["goal"], "route_count": len(items),
                    "tactic_ids": ids,
                    "distinct_deck_requirements": sorted({
                        json.dumps(t["deck_requirements"]["min_copies"],
                                   sort_keys=True)
                        for t in items})}
    return out


def build_library(rows, specs_by_key, facts_by_key, source_meta=None):
    tactics = []
    for row in rows:
        if not (row.get("engine_verified") or
                row.get("outcome") == "engine_verified"):
            continue
        spec = specs_by_key[row["spec_key"]]
        facts = facts_by_key[row["spec_key"]]
        meta = dict(source_meta or {})
        meta.update(row.get("source_meta") or {})
        tactics.append(extract(row, spec, facts, meta))
    groups = group_by_goal(tactics)
    return {"schema": "r9_tactic_library_v1", "tactic_count": len(tactics),
            "goal_groups": groups, "tactics": tactics}
