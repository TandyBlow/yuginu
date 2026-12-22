"""Continuation and replanning helpers for migration templates."""
from collections import Counter

from ..choice_filter import p0_legal_choices, prompt_choices
from ..r6.continuation_util import _pref_choice
from .core import decode_level, goal_holds
from .executor import PlanExecutor
from .migration_exec import run_template_replay
from .planner import plan_search
from .state import init_state


def abstract_from_snapshot(spec, snap, facts, self_player=0):
    state = init_state(spec)
    for k in ("hand", "deck", "extra", "grave", "removed"):
        state[k] = Counter()
    z = (snap or {}).get("zones", {}).get(str(int(self_player)), {})
    for x in z.get("hand", ()):
        state["hand"][int(x["code"])] += 1
    for x in z.get("grave", ()):
        state["grave"][int(x["code"])] += 1
    for x in z.get("removed", ()):
        state["removed"][int(x["code"])] += 1
    for x in z.get("extra", ()):
        state["extra"][int(x["code"])] += 1
    decks = (snap or {}).get("deck_order")
    if isinstance(decks, dict):
        deck_rows = decks.get(str(int(self_player)), ())
    elif isinstance(decks, list) and decks:
        deck_rows = decks[int(self_player)] if int(self_player) < len(decks) else ()
    else:
        deck_rows = ()
    for row in deck_rows:
        code = int(row["code"] if isinstance(row, dict) else row)
        state["deck"][code] += 1
    for x in z.get("mzone", ()):
        db = (facts.get(int(x["code"])) or {}).get("db") or {}
        typ = int(db.get("type", 0))
        state["field"][int(x.get("sequence", 0))] = {
            "code": int(x["code"]), "level": decode_level(db),
            "position": int(x.get("position", 1)),
            "materials": tuple(int(o["code"]) for o in x.get("overlays", ())),
            "normal_summoned": bool(x.get("summoned")),
            "has_level": not bool(typ & (0x800000 | 0x4000000)),
        }
    for x in z.get("szone", ()):
        state["szone"][int(x.get("sequence", 0))] = {
            "code": int(x["code"]),
            "faceup": int(x.get("position", 0)) & 8 == 0}
    nact = (snap or {}).get("normal_summon_activity") or [0, 0]
    state["normal_used"] = bool(int(nact[int(self_player)]) > 0)
    return state


def continue_plan_on_session(ex, session, ev, goal, max_prompts=400):
    sp = ex.self_player
    prompts = 0
    failure = None
    while prompts < max_prompts:
        snap = session.snapshot2()
        if goal_holds(snap, goal, sp) and not session.chain_active:
            return {"solved": True, "prompts": prompts, "failure": None,
                    "steps_done": len(ex.plan) - len(ex._remaining_steps())}
        if ev["kind"] == "end":
            failure = {"reason": "end"}
            break
        p = ev["prompt"]
        if session.turn_count() > ex.spec.get("turn_limit", 2):
            failure = {"reason": "turn_limit", "position": ex.cursor}
            break
        raw, err = prompt_choices(p)
        if err or not raw:
            failure = {"reason": "protocol", "position": ex.cursor}
            break
        if p.get("player") != sp:
            choice = _pref_choice(raw) or raw[0]
        elif len(raw) == 1:
            choice = raw[0]
            mm = ex._absorb_auto(p, choice)
            if mm:
                failure = {"reason": "auto_action_mismatch",
                           "position": ex.cursor, "detail": mm}
                break
        else:
            legal, meta = p0_legal_choices(p, ex.spec)
            if not legal or meta.get("blocked"):
                failure = {"reason": "prompt_blocked",
                           "position": ex.cursor}
                break
            choice, _note, err, st = ex._choose(p, legal, raw)
            if choice is None:
                failure = {"reason": err, "position": ex.cursor,
                           "prompt": p["name"],
                           "expected_step": st}
                break
        ex.entries.append(choice)
        session.respond(choice)
        ev = session.advance()
        prompts += 1
    return {"solved": False, "prompts": prompts, "failure": failure,
            "steps_done": len(ex.plan) - len(ex._remaining_steps())}


def template_plus_replan(template, spec, goal, source, facts,
                         max_expansions=1200, time_limit=12.0,
                         script_source="lua"):
    t0 = time.perf_counter()
    tr = run_template_replay(template, spec, goal, source)
    session = tr.pop("session", None)
    ev = tr.get("ev") or {}
    if tr.get("solved"):
        if session:
            session.close()
        return {"method": "template_plus_replan", "solved": True,
                "template_phase": tr, "replan_prompts": 0,
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    if session is None:
        return {"method": "template_plus_replan", "solved": False,
                "template_phase": tr, "replan": None,
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    try:
        snap = session.snapshot2()
        init = abstract_from_snapshot(spec, snap, facts,
                                      int(spec.get("self_player", 0)))
        plan_res = plan_search(
            spec, goal, source=source, facts=facts, algorithm="greedy",
            heuristic="goal_count", max_expansions=max_expansions,
            time_limit=time_limit, initial_state=init)
        if not plan_res.get("solved"):
            return {"method": "template_plus_replan", "solved": False,
                    "template_phase": tr,
                    "replan": {"solved": False,
                               "stats": plan_res.get("stats")},
                    "elapsed_sec": round(time.perf_counter() - t0, 4)}
        ex = PlanExecutor(spec, plan_res["plan"], goal, facts,
                          corpus=source.corpus, script_source=script_source)
        ev2 = ev if ev and ev.get("kind") == "prompt" else session.advance()
        cont = continue_plan_on_session(ex, session, ev2, goal)
        return {"method": "template_plus_replan",
                "solved": bool(cont.get("solved")),
                "template_phase": tr,
                "replan": {"solved": True,
                           "plan_length": len(plan_res["plan"]),
                           "prompts": cont.get("prompts"),
                           "failure": cont.get("failure"),
                           "steps_done": cont.get("steps_done")},
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    finally:
        session.close()


def full_research(spec, goal, source, facts, max_expansions=1500,
                  time_limit=15.0, script_source="lua"):
    t0 = time.perf_counter()
    plan_res = plan_search(spec, goal, source=source, facts=facts,
                           algorithm="greedy", heuristic="goal_count",
                           max_expansions=max_expansions,
                           time_limit=time_limit)
    if not plan_res.get("solved"):
        return {"method": "full_research", "solved": False,
                "plan_solved": False, "stats": plan_res.get("stats"),
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    ex = PlanExecutor(spec, plan_res["plan"], goal, facts,
                      corpus=source.corpus, script_source=script_source)
    res = ex.run()
    return {"method": "full_research",
            "plan_solved": True, "solved": bool(res.get("solved")),
            "steps_done": res.get("steps_done"),
            "plan_length": res.get("plan_length"),
            "failure": res.get("failure"),
            "elapsed_sec": round(time.perf_counter() - t0, 4)}
