"""Goal-regression search over real-card provider schemas."""
import time
from collections import Counter

from . import order as ORD
from . import providers as PV
from .backward_setup import (_target_proc, _material_sets, _plan_hash,
                             _summary, _metrics, _mk_cfg)

def solve(deck, goal, hand=None, field=(), grave=(), szone=(),
          normal_used=False, max_hand=None, budget=200000, max_order_nodes=30000,
          max_solutions=24, max_material_sets=2000, opp_field=None):
    t0 = time.time()
    target = int(goal["target"])
    spec = _target_proc(target)
    if spec is None:
        return {"ok": False, "error": "not_xyz_procedure", "solutions": []}
    material_card = goal.get("material_card") or goal.get("granted_by")
    material_filter = goal.get("material_filter")
    cfg = _mk_cfg(deck, hand, field, grave, szone, normal_used, max_hand,
                  goal, material_card, material_filter, opp_field)
    if cfg["extra_total"].get(target, 0) <= 0:
        return {"ok": False, "error": "target_not_in_extra", "solutions": []}
    sets, cand_count = _material_sets(target, spec, cfg,
                                      goal.get("granted_by"), material_card)
    if len(sets) > max_material_sets:
        sets = sets[:max_material_sets]
        truncated_sets = True
    else:
        truncated_sets = False
    stats = {"material_candidates": cand_count, "material_sets": len(sets),
             "material_sets_truncated": truncated_sets, "nodes": 0,
             "budget": int(budget), "order_nodes": 0,
             "order_truncated": 0, "solutions": 0,
             "nodes_by_depth": {}, "provider_candidates": 0,
             "expansions": 0, "leaves": 0, "memo_hits": 0,
             "memo_states": 0, "order_wall_s": 0.0,
             "first_solution_node": None}
    failures = []
    solutions = []
    seen_plans = set()
    t_end = time.time() + 120.0

    for ms in sets:
        if stats["nodes"] >= budget or time.time() > t_end:
            break
        st = {
            "goals": [{"k": "on_field", "card": c} for c in ms],
            "steps": [{"op": "xyz_summon", "target": target,
                       "materials": list(ms)}],
            "hand_req": Counter(), "deck_used": Counter() if cfg["infer"]
            else Counter(), "initial_field": cfg["field_all"].copy(),
            "initial_grave": Counter(cfg["grave_specs"]),
            "planned_field": Counter(), "planned_claimed": Counter(),
            "grave_produced": Counter(),
            "planned_events": [], "used_groups": Counter(),
            "extra_used": Counter({target: 1}), "trace": [],
        }
        seen = set()

        def dfs(state):
            if stats["nodes"] >= budget or time.time() > t_end:
                return
            stats["nodes"] += 1
            dep = str(len(state["steps"]))
            stats["nodes_by_depth"][dep] = stats["nodes_by_depth"].get(dep, 0) + 1
            if not state["goals"]:
                stats["leaves"] += 1
                w0 = ORD.initial_world(cfg, state["hand_req"])
                ow0 = time.time()
                ores = ORD.order_steps(state["steps"], w0, goal,
                                       max_nodes=max_order_nodes)
                stats["order_wall_s"] += time.time() - ow0
                stats["order_nodes"] += ores["order_nodes"]
                if ores["truncated"]:
                    stats["order_truncated"] += 1
                if not ores["ok"]:
                    if len(failures) < 200:
                        failures.append({"kind": "order_failed",
                                         "hand": dict(state["hand_req"]),
                                         "steps": state["steps"],
                                         "errors": ores["errors"][:4]})
                    return
                final = ores["world"]
                ph = _plan_hash(ores["steps"])
                hand_sig = tuple(sorted(state["hand_req"].items()))
                if (hand_sig, ph) in seen_plans:
                    return
                seen_plans.add((hand_sig, ph))
                steps = ores["steps"]
                trace = list(state["trace"]) + [
                    {"action": "order_ok", "order_nodes": ores["order_nodes"]}]
                if stats["first_solution_node"] is None:
                    stats["first_solution_node"] = stats["nodes"]
                solutions.append({
                    "plan_hash": ph, "steps": steps,
                    "hand_req": dict(state["hand_req"]),
                    "hand_size": sum(state["hand_req"].values()),
                    "deck_used": dict(state["deck_used"]),
                    "extra_used": dict(state["extra_used"]),
                    "final": _summary(final),
                    "metrics": _metrics(steps, final, state["hand_req"],
                                        state["deck_used"], state["extra_used"]),
                    "trace": trace,
                    "order_nodes": ores["order_nodes"],
                })
                return
            goal0 = state["goals"][-1]
            st2 = PV.clone_state(state)
            st2["goals"] = state["goals"][:-1]
            key = (PV.goal_key(goal0),
                   tuple(sorted(PV.goal_key(g) for g in st2["goals"])),
                   tuple(sorted(st2["hand_req"].items())),
                   tuple(sorted(st2["deck_used"].items())),
                   tuple(sorted(st2["initial_field"].items())),
                   tuple(sorted(st2["initial_grave"].items())),
                   tuple(sorted(st2["planned_field"].items())),
                   tuple(sorted(st2["planned_claimed"].items())),
                   tuple(sorted(st2["grave_produced"].items())),
                   tuple(sorted(st2["planned_events"])),
                   tuple(sorted(st2["used_groups"].items())),
                   len(st2["steps"]))
            if key in seen:
                stats["memo_hits"] += 1
                return
            seen.add(key)
            stats["expansions"] += 1
            children = PV.expand(goal0, st2, cfg)
            stats["provider_candidates"] += len(children)
            if not children and len(failures) < 200:
                failures.append({"kind": "no_provider", "goal": goal0,
                                 "hand": dict(st2["hand_req"]),
                                 "planned_field": dict(st2["planned_field"]),
                                 "planned_events": list(st2["planned_events"]),
                                 "steps": st2["steps"]})
            for ch in children:
                if len(solutions) >= max_solutions:
                    return
                ch["trace"][-1]["unmet_after"] = [
                    PV.goal_key(g) for g in ch["goals"]]
                ch["trace"][-1]["hand_req"] = dict(ch["hand_req"])
                ch["trace"][-1]["depth"] = len(ch["steps"])
                dfs(ch)

        dfs(st)
        stats["memo_states"] += len(seen)
    stats["solutions"] = len(solutions)
    stats["budget_exhausted"] = stats["nodes"] >= budget
    stats["elapsed_s"] = round(time.time() - t0, 3)
    stats["order_wall_s"] = round(stats["order_wall_s"], 3)
    stats["search_wall_s"] = round(max(0.0, stats["elapsed_s"] -
                                       stats["order_wall_s"]), 3)
    return {"ok": bool(solutions), "solutions": solutions, "stats": stats,
            "failures": failures, "goal": goal,
            "proc": {"kind": spec.get("kind"), "level": spec.get("level"),
                     "count": spec.get("count")},
            "hand_mode": "infer" if cfg["infer"] else "fixed",
            "hand_limit": cfg["hand_limit"]}
