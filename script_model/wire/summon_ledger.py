"""Protocol source-site partitions, not runtime summon/event totals."""
import collections


def protocol_ledger(atoms, groups, invoke_stats=None):
    records = [a for a in atoms if a.get("summon_phase")]
    phases = collections.Counter(a["summon_phase"] for a in records)
    linked = collections.Counter(a["summon_phase"] for a in records
                                 if a.get("protocol_group") is not None)
    unresolved = [{"path": a["path"], "function": a["function"], "site": a["site"],
                   "phase": a["summon_phase"], "reason": a["protocol_reason"]}
                  for a in records if a["protocol_status"] == "unresolved"]
    reasons = collections.Counter(r["reason"] for r in unresolved)
    ledger = {"scope": "same_function_structural_source_candidates",
              "mapped_api_sites": {phase: phases[phase] for phase in ("direct", "step", "complete")},
              "source_groups": len(groups),
              "step_sites_in_groups": linked["step"], "complete_sites_in_groups": linked["complete"],
              "unresolved_step_sites": phases["step"] - linked["step"],
              "unresolved_complete_sites": phases["complete"] - linked["complete"],
              "conditional_groups": sum(g["conditional"] for g in groups),
              "looped_groups": sum(g["looped"] for g in groups),
              "unresolved_reasons": dict(sorted(reasons.items())), "unresolved": unresolved,
              "actual_summon_count": None, "groups": groups,
              "limits": ["source order does not prove runtime execution or success",
                         "step sites are not cards, iterations, or successful summons",
                         "Complete is a protocol event, not another summon action",
                         "opaque calls, function boundaries and control transfers remain unresolved"]}
    if invoke_stats is not None:
        ledger["invoke_receiver"] = {k: invoke_stats[k] for k in
                                     ("passed_native", "blocked_unprovable",
                                      "blocked_user_value")}
        ledger["invoke_barriers_released"] = invoke_stats["invoke_barriers_released"]
    return ledger
