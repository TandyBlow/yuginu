"""Build the R9 independent structured tactic database from verified rows."""
import csv
import json
import time
from collections import defaultdict
from pathlib import Path

from ..r8 import core
from . import constraints, library, tactics_db

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "tactics"


def _classify(route):
    used = sorted(set(int(k) for k in route.get("hand_min", ())) |
                  set(int(g.get("actual_code", 0))
                      for g in route.get("generic", ())))
    deps = sorted(set(int(k) for k in route.get("deck_min", ())) |
                  set(int(k) for k in route.get("extra_min", ())))
    subs = sorted({int(x) for g in route.get("generic", ())
                   for x in g.get("eligible", ())})
    return used, deps, subs


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    matrix = json.loads(
        (Path(__file__).resolve().parent.parent / "r9_results" /
         "r9_starters" / "matrix.json").read_text(encoding="utf-8"))
    base = Path(__file__).resolve().parent.parent / "r9_results"
    rb, spec, facts = library.routes_from_matrix()
    records = {}
    for row in matrix["rows"] + matrix["natural_rows"]:
        if row.get("status") != "engine_verified":
            continue
        tac = row.get("tactic") or {}
        tid = tac.get("tactic_id")
        if not tid or tid in records:
            continue
        route = constraints.route_from_tactic(tac, spec, facts)
        used, deps, subs = _classify(route)
        src = dict(tac.get("source") or {})
        src.setdefault("starter", row.get("config_starter"))
        for k in ("deck_hash", "config_hash", "seed", "script_source"):
            if src.get(k) is None:
                src[k] = row.get(k)
        records[tid] = {
            "tactic_id": tid, "goal_name": row.get("goal_name"),
            "goal": tac.get("goal"), "goal_key": tac.get("goal_key"),
            "source": src, "config": row.get("config"),
            "starter": row.get("config_starter"),
            "plan_steps": len(tac.get("symbolic_actions") or ()),
            "used_cards": used, "depends_cards": deps,
            "substitute_codes": subs,
            "route": {k: route.get(k) for k in
                      ("hand_min", "deck_min", "extra_min", "generic",
                       "normal", "runtime", "impossible")},
            "concrete_hand_costs": tac.get("concrete_hand_costs"),
            "concrete_costs": tac.get("concrete_costs"),
            "resource_flow_events": tac.get("resource_flow_events"),
            "resource_flow_errors": tac.get("resource_flow_errors"),
            "zone_requirements": tac.get("zone_requirements"),
            "activation_count_limits": tac.get("activation_count_limits"),
            "restrictions": tac.get("restrictions"),
            "initial_state": tac.get("initial_state"),
            "achieved_board": tac.get("achieved_board"),
            "available_effects": tac.get("available_effects"),
            "applicable_conditions": tac.get("applicable_conditions"),
            "verified_alternatives": tac.get("verified_alternatives"),
            "runtime_required": tac.get("runtime_required"),
            "verification": "engine_verified",
            "trace": {"witness_trace": row.get("witness_trace"),
                      "snapshot_check": row.get("snapshot_check")},
        }
    dep_path = base / "validation" / "new_dependency.json"
    if dep_path.exists():
        dep = json.loads(dep_path.read_text(encoding="utf-8"))
        tid = dep["tactic"]["tactic_id"]
        if tid not in records:
            route = dep["route"]
            used, deps, subs = _classify(route)
            records[tid] = {
                "tactic_id": tid, "goal_name": "full",
                "goal": dep["goal"], "goal_key": tactics_db.goal_key(dep["goal"]),
                "source": dep["tactic"].get("source"), "config": "targeted_replan",
                "starter": None, "plan_steps": len(dep["plan"]),
                "used_cards": used, "depends_cards": deps,
                "substitute_codes": subs, "route": route,
                "verification": "engine_verified_via_validation_replan",
                "trace": {"plan": dep["plan"]},
            }
    goals = defaultdict(list)
    for rec in records.values():
        goals[rec["goal_key"]].append(rec["tactic_id"])
    # Equivalence within a goal: same normalized constraints = equivalent route.
    classes = {}
    for gk, tids in goals.items():
        for tid in tids:
            r = records[tid]["route"]
            sig = json.dumps({k: r[k] for k in
                              ("hand_min", "deck_min", "extra_min")},
                             sort_keys=True, default=str)
            classes[tid] = f"{gk[:20]}:{sig}"
    out = {
        "schema": "r9_tactic_db_v1",
        "goal_groups": len(goals), "tactic_count": len(records),
        "goals": {gk: sorted(tids) for gk, tids in sorted(goals.items())},
        "records": list(records.values()),
        "equivalence_classes": classes,
        "distinct_goal_key_count": len(goals),
    }
    path = out_dir / "tactic_db.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    with open(out_dir / "tactic_db.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tactic_id", "goal_name", "goal_key", "verification",
                    "starter", "used_cards", "depends_cards",
                    "substitute_codes", "plan_steps"])
        for rec in records.values():
            w.writerow([rec["tactic_id"], rec["goal_name"],
                        rec["goal_key"], rec["verification"],
                        rec["starter"], rec["used_cards"],
                        rec["depends_cards"], rec["substitute_codes"],
                        rec["plan_steps"]])
    return out, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p), "goals": res["goal_groups"],
                      "tactics": res["tactic_count"]}))
