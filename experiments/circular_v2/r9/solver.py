"""R9 solve wrapper with hand/initial-state audit and provenance."""
import time

from ..native_duel import DuelSession
from ..r6.card_overlay import make_overlay_corpus
from ..r8 import core
from ..r8.executor import PlanExecutor
from ..r8.goalcheck import normalize_goal, snapshot_summary
from ..r8.planner import plan_search
from ..r8.repair import plan_with_repair
from ..r8.targets import classify_outcome, target_profile
from . import patches, specs


def engine_initial_hand(spec, root=None, corpus=None, script_source="lua"):
    """Create a real session and read the initial hand snapshot before acting."""
    root = root or core.find_root()
    owns = corpus is None
    corpus = corpus or make_overlay_corpus(root=root)
    session = None
    try:
        session = DuelSession(spec, mode="conservative", corpus=corpus,
                              root=root, extended=True,
                              script_source=script_source,
                              strict_scripts=False,
                              allow_missing_scripts=True)
        session.advance()
        snap = session.snapshot2()
        s = snapshot_summary(snap, int(spec.get("self_player", 0)))
        return {
            "hand": sorted(s["hand_codes"]),
            "hand_multiset": sorted(s["hand"]),
            "deck_counts": list(s["deck_counts"]),
            "snapshot_ok": True,
        }
    finally:
        if session is not None:
            session.close()
        if owns:
            corpus.close()


def audit_initial(spec, declared_hand, probe=False, root=None, corpus=None,
                  script_source="lua"):
    rec = specs.audit_spec(spec, declared_hand, cfg={"seed": spec.get("seed")})
    if probe:
        got = engine_initial_hand(spec, root=root, corpus=corpus,
                                  script_source=script_source)
        rec["engine_initial_hand"] = got["hand"]
        rec["engine_initial_multiset"] = got["hand_multiset"]
        if sorted(got["hand_multiset"]) != sorted(int(x) for x in declared_hand):
            raise ValueError(
                f"engine initial hand {sorted(got['hand_multiset'])} != "
                f"declared {sorted(int(x) for x in declared_hand)}")
    else:
        rec["engine_initial_hand"] = None
    return rec


def solve_goal(spec, goal, source, facts, declared_hand=None, cfg=None,
               algorithm="greedy", heuristic="goal_count",
               max_expansions=1500, time_limit=8.0, repair=False,
               max_repairs=2, script_source="lua", probe_initial=False,
               profile=None):
    patches.apply()
    if source is not None and facts:
        patches.enrich_facts(source, facts)
    if declared_hand is None:
        declared_hand = list(spec.get("hand", ()))
    cfg = dict(cfg or {})
    cfg.update({"algorithm": algorithm, "heuristic": heuristic,
                "max_expansions": max_expansions, "time_limit": time_limit,
                "repair": bool(repair), "max_repairs": max_repairs,
                "script_source": script_source, "seed": spec.get("seed")})
    audit = audit_initial(spec, declared_hand, probe=probe_initial,
                          corpus=getattr(source, "corpus", None),
                          script_source=script_source)
    audit["config_hash"] = specs.config_hash(cfg)
    goal = normalize_goal(goal)
    profile = profile or target_profile(facts, core.semantic_scope(spec),
                                        goal, spec=spec)
    t0 = time.perf_counter()
    plan_res = plan_search(spec, goal, source=source, facts=facts,
                           algorithm=algorithm, heuristic=heuristic,
                           max_expansions=int(max_expansions),
                           time_limit=float(time_limit))
    plan_sec = time.perf_counter() - t0
    exec_res = None
    repair_res = None
    t1 = time.perf_counter()
    if plan_res.get("solved"):
        if repair:
            repair_res = plan_with_repair(
                spec, goal, source=source, facts=facts,
                algorithm=algorithm, heuristic=heuristic,
                max_expansions=int(max_expansions), time_limit=float(time_limit),
                max_repairs=int(max_repairs), corpus=source.corpus,
                script_source=script_source)
            exec_res = repair_res.get("exec_res")
        else:
            ex = PlanExecutor(spec, plan_res["plan"], goal, facts,
                              corpus=source.corpus, script_source=script_source)
            exec_res = ex.run()
    exec_sec = time.perf_counter() - t1
    snap = None
    if exec_res is not None and exec_res.get("solved"):
        snap = ex.goal_snapshot if not repair else None
    if snap is None and exec_res is not None and exec_res.get("solved"):
        snap = exec_res.get("final_snapshot")
    row = {
        "goal": goal,
        "declared_hand": audit["declared_hand"],
        "actual_hand": audit["actual_hand"],
        "engine_initial_hand": audit.get("engine_initial_hand"),
        "remaining_main_deck": audit["remaining_main_deck"],
        "extra_deck": audit["extra_deck"],
        "deck_hash": audit.get("deck_hash"),
        "config_hash": audit["config_hash"],
        "seed": spec.get("seed"),
        "script_source": script_source,
        "provenance": audit,
        "config": cfg,
        "plan": {"solved": bool(plan_res.get("solved")),
                 "stats": plan_res.get("stats"),
                 "steps": plan_res.get("plan") or []},
        "exec": _compact_exec(exec_res),
        "timings": {
            "plan_sec": round(plan_sec, 6),
            "exec_sec": round(exec_sec, 6),
            "abstract_sec": round(
                float((plan_res.get("stats") or {}).get("abstract_seconds") or 0),
                6),
        },
        "engine_verified": bool(exec_res and exec_res.get("solved")),
        "solved_abstract": bool(plan_res.get("solved")),
        "goal_missing": (exec_res or {}).get("goal_missing"),
        "snapshot_check": None,
    }
    if exec_res is not None and exec_res.get("solved"):
        final = exec_res.get("final") or {}
        # R8 executor stores final snapshot summary; goal_missing is sufficient.
        row["snapshot_check"] = {"satisfied": not (exec_res.get("goal_missing") or [])}
        row["final_summary"] = final
        if not row["snapshot_check"]["satisfied"]:
            row["engine_verified"] = False
    if exec_res is not None and exec_res.get("solved"):
        row["witness_entries"] = exec_res.get("entries") or []
        row["witness_trace"] = exec_res.get("trace") or []
    if repair_res is not None:
        row["repair"] = {"repairs": repair_res.get("repairs"),
                         "attempts": repair_res.get("attempts"),
                         "constraints": repair_res.get("constraints"),
                         "diagnosis": repair_res.get("diagnosis")}
    row["status"] = _status(row, plan_res, profile)
    row["profile"] = profile
    return row


def _compact_exec(exec_res):
    if exec_res is None:
        return None
    return {k: exec_res.get(k) for k in (
        "solved", "end_status", "plan_executed", "steps_done", "plan_length",
        "prompts", "elapsed_sec", "failure", "notes", "goal_missing",
        "goal_hit_step", "core_errors", "final")}


def _status(row, plan_res, profile):
    if row["engine_verified"]:
        return "engine_verified"
    exec_res = row.get("exec") or {}
    if exec_res.get("solved"):
        return "goal_check_failed"
    if plan_res.get("solved"):
        return "abstract_only"
    st = (plan_res.get("stats") or {})
    reason = st.get("stop_reason")
    if reason in ("expansion_limit", "time_limit", "max_depth"):
        return "budget_exhausted"
    if profile.get("statically_impossible"):
        return "mathematically_impossible"
    if profile.get("semantics_unsupported"):
        return "semantics_unsupported"
    return "abstract_model_not_found"
