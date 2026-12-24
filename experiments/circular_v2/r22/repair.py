"""Failure-feedback planner repair with non-destructive tactic trust."""
import time

from ..r17.backend import shared_corpus_instance
from . import executor as EX
from . import graph as G
from . import planner as PL
from . import plan_state as PS
from .trace import make_root


def classify_failure(fail):
    if not fail:
        return "win"
    typ = fail.get("type")
    if typ in ("time_limit", "node_budget", "step_limit", "retry",
               "attack_limit"):
        return "time_or_engine_limit"
    if typ == "goal_not_met":
        return "goal_resource_shortfall"
    if typ in ("op_not_available", "prompt_mismatch"):
        ot = fail.get("op_type")
        if ot in ("activate", "chain", "yes", "option"):
            return "missing_activation_condition"
        if ot in ("spsummon", "summon", "mset", "select", "select_sum"):
            return "material_target_or_zone"
        if ot in ("place", "position", "reposition"):
            return "fixed_order_or_zone"
        return "unmodeled_prompt_effect"
    if typ in ("no_legal", "stuck"):
        return "goal_resource_shortfall"
    return "unclassified"


def update_trust(trust, steps, failures=None, succeeded=False):
    trust = trust if trust is not None else {}
    for s in steps:
        tid = s.get("tactic_id")
        if not tid:
            continue
        d = trust.setdefault(tid, {"failures": 0, "successes": 0,
                                   "status": "unverified",
                                   "last_reason": None})
        if failures:
            d["failures"] += 1
            d["last_reason"] = failures
            d["status"] = "suspect" if d["successes"] == 0 else "verified"
        if succeeded:
            d["successes"] += 1
            d["status"] = "verified"
    return trust


def repair_plan(deck_path, opp_path, seed, db, graph=None, goal=None,
                attack_profile=None, viewer=1, opp_lp=8000,
                max_attempts=20, planner_kwargs=None, executor_kwargs=None,
                return_route=True, trust=None):
    t0 = time.perf_counter()
    goal = goal or {"kind": "lethal", "opp_lp": opp_lp}
    graph = graph or G.build_resource_graph(db.get("tactics") or [],
                                            deck_tag="tmp")
    prof = attack_profile if attack_profile is not None else \
        db.get("attack_profile") or {}
    spec, root, corpus = make_root(str(deck_path), str(opp_path), seed,
                                   viewer=viewer, opp_lp=opp_lp,
                                   corpus=shared_corpus_instance())
    st = PS.initial_state(spec, opp_lp=opp_lp, viewer=viewer)
    pkw = {"max_depth": 12, "max_nodes": 5000, "time_limit": 6.0,
           "attack_profile": prof}
    pkw.update(planner_kwargs or {})
    ekw = {"finish": True, "goal": goal, "corpus": corpus,
           "return_route": return_route, "attack_profile": prof,
           "time_limit": 8.0}
    ekw.update(executor_kwargs or {})
    avoid, attempts = set(), []
    trust = trust if trust is not None else {}
    base = {
        "deck": str(deck_path), "opp": str(opp_path), "seed": seed,
        "goal": goal, "ok": False, "win": False, "verified": None,
        "attempts": attempts, "trust": trust,
    }
    for attempt in range(1, int(max_attempts) + 1):
        plan = PL.plan_to_goal(st, goal, graph, avoid_tactic_ids=avoid,
                               **pkw)
        if not plan.get("ok"):
            attempts.append({"attempt": attempt, "stage": "planner",
                             "failure": plan.get("failure"),
                             "nodes": plan.get("nodes_explored"),
                             "avoided": sorted(avoid)})
            base.update({"failure": "planner_%s" % plan.get("failure"),
                         "elapsed": round(time.perf_counter() - t0, 4)})
            return base
        ids = [s["tactic_id"] for s in plan["steps"]]
        res = EX.execute_plan(spec, root, plan, viewer=viewer, **ekw)
        fail = res.get("failure")
        category = None if res.get("win") else classify_failure(fail)
        rec = {
            "attempt": attempt, "stage": "execute", "plan_ids": ids,
            "planner_nodes": plan.get("nodes_explored"),
            "planner_elapsed": plan.get("elapsed"),
            "status": res.get("status"), "win": res.get("win"),
            "verified": res.get("verified"),
            "ops_done": res.get("ops_done"),
            "ops_total": res.get("ops_total"),
            "failure": fail, "failure_category": category,
            "avoided": sorted(avoid),
        }
        attempts.append(rec)
        if res.get("win") and res.get("verified"):
            update_trust(trust, plan["steps"], succeeded=True)
            base.update({
                "ok": True, "win": True, "verified": True,
                "plan": plan,
                "steps": [dict(s) for s in plan["steps"]],
                "provenance": plan.get("provenance"),
                "predicted_state": plan.get("predicted_state"),
                "execution": {k: res.get(k) for k in
                              ("status", "win", "verified", "ops_done",
                               "ops_total", "ops_skipped", "engine_steps",
                               "elapsed", "final_state")},
                "route": res.get("route") if return_route else None,
                "elapsed": round(time.perf_counter() - t0, 4),
                "repair_success_attempt": attempt,
            })
            return base
        ps = (fail or {}).get("plan_step")
        bad = ids[ps] if ps is not None and ps < len(ids) else ids[-1]
        update_trust(trust, [s for s in plan["steps"]
                             if s.get("tactic_id") == bad],
                     failures=category or "execution_failure")
        avoid.add(bad)
        rec["marked_suspect"] = bad
        rec["trust_after"] = dict(trust.get(bad) or {})
    base.update({"failure": "max_attempts",
                 "elapsed": round(time.perf_counter() - t0, 4)})
    return base
