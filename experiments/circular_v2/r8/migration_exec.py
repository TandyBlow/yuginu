"""Template replay and continuation execution helpers for migration."""
import time
from collections import Counter

from ..choice_filter import p0_legal_choices, prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..r6.continuation_util import _pref_choice
from ..r7.template_exec import execute_template
from .core import decode_level, goal_holds, snapshot_summary
from .executor import PlanExecutor
from .planner import plan_search
from .state import init_state


def enrich_facts(facts):
    out = {}
    for c, f in facts.items():
        g = dict(f)
        dm = {}
        for e in f.get("effects", ()):
            if e.get("desc_idx") is not None:
                dm[e["desc_idx"]] = e
        g["desc_map"] = dm
        g["self_locks"] = list((f.get("locks") or {}).get("all", ()))
        out[c] = g
    return out


def _session(spec, source):
    work = resolve_spec(spec, "conservative", False)
    return DuelSession(work, mode="conservative", corpus=source.corpus,
                       root=source.root, extended=True, script_source="lua",
                       strict_scripts=False, allow_missing_scripts=True)


def replay_abstract_plan(spec, plan, goal, facts, source):
    t0 = time.perf_counter()
    ex = PlanExecutor(spec, plan, goal, facts, corpus=source.corpus,
                      script_source="lua")
    res = ex.run()
    return {"method": "full_route_replay", "solved": bool(res.get("solved")),
            "steps_done": res.get("steps_done"),
            "plan_length": res.get("plan_length"),
            "failure": res.get("failure"),
            "elapsed_sec": round(time.perf_counter() - t0, 4)}


def run_template_replay(template, spec, goal, source, max_prefix=800):
    t0 = time.perf_counter()
    session = _session(spec, source)
    try:
        ev = session.advance()
        res = execute_template(template, session, ev, spec)
        snap = session.snapshot2()
        ok = goal_holds(snap, goal, int(spec.get("self_player", 0)))
        return {"method": "local_template_reuse",
                "solved": bool(ok),
                "template_status": res.get("status"),
                "entries_applied": res.get("entries_applied"),
                "entries_total": res.get("entries_total"),
                "failure": res.get("failure"),
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "snapshot": snapshot_summary(
                    snap, int(spec.get("self_player", 0))),
                "session": session, "ev": res.get("ev")}
    except Exception as exc:
        session.close()
        return {"method": "local_template_reuse", "solved": False,
                "failure": {"reason": "template_exception",
                            "detail": str(exc)},
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
