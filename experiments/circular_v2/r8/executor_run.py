"""Main loop for strict real-engine execution of an abstract plan."""
import time

from ..choice_filter import p0_legal_choices, prompt_choices
from ..native_duel import DuelSession
from ..r6.card_overlay import make_overlay_corpus
from ..r6.continuation_util import _pref_choice
from ..replay import make_entry
from .core import goal_holds, goal_missing, snapshot_summary


def run_plan(ex, max_prompts=600, stop_on_goal=True):
    t0 = time.perf_counter()
    corpus = ex.corpus or make_overlay_corpus(root=ex.root)
    ex.owns_corpus = ex.corpus is None
    session = None
    failure = None
    goal_hit = None
    end_status = None
    prompts = 0
    try:
        session = DuelSession(
            ex.spec, mode="conservative", corpus=corpus, root=ex.root,
            extended=True, script_source=ex.script_source,
            strict_scripts=False, allow_missing_scripts=True)
        ev = session.advance()
        while prompts < max_prompts:
            snap = None
            try:
                snap = session.snapshot2()
            except Exception:
                snap = None
            if snap is not None and goal_holds(snap, ex.goal, ex.self_player):
                if not session.chain_active:
                    goal_hit = snap
                    ex.goal_snapshot = snap
                    ex.goal_hit_step = len(ex.entries)
                    if stop_on_goal:
                        end_status = "goal"
                        break
            if ev["kind"] == "end":
                end_status = "end"
                break
            p = ev["prompt"]
            if session.turn_count() > ex.spec.get("turn_limit", 2):
                failure = {"reason": "turn_limit", "position": ex.cursor,
                           "prompt": p["name"], "available": []}
                break
            raw, err = prompt_choices(p)
            if err:
                failure = {"reason": "protocol_decode_error",
                           "position": ex.cursor, "prompt": p["name"],
                           "available": [], "detail": err}
                break
            if not raw:
                failure = {"reason": "empty_choices", "position": ex.cursor,
                           "prompt": p["name"], "available": []}
                break
            if p.get("player") != ex.self_player:
                choice = _pref_choice(raw) or raw[0]
                note = "opponent"
            elif len(raw) == 1:
                choice = raw[0]
                note = "auto"
                mismatch = ex._absorb_auto(p, choice)
                if mismatch:
                    failure = {"reason": "auto_action_mismatch",
                               "position": ex.cursor, "prompt": p["name"],
                               "available": [raw[0]["label"]],
                               "detail": mismatch}
                    break
            else:
                legal, meta = p0_legal_choices(p, ex.spec)
                if meta.get("blocked"):
                    failure = {"reason": "prompt_blocked",
                               "position": ex.cursor, "prompt": p["name"],
                               "available": [], "detail": meta["blocked"]}
                    break
                if not legal:
                    failure = {"reason": "no_legal_choice",
                               "position": ex.cursor, "prompt": p["name"],
                               "available": []}
                    break
                choice, note, err, st = ex._choose(p, legal, raw)
                if choice is None:
                    failure = {"reason": err, "position": ex.cursor,
                               "prompt": p["name"],
                               "available": [c["label"] for c in legal],
                               "expected_step": st}
                    break
            ex.entries.append(make_entry(choice, p))
            if len(ex.trace) < 800:
                ex.trace.append({
                    "i": prompts, "prompt": p["name"],
                    "label": choice["label"], "note": note,
                    "cursor": ex.cursor,
                    "pending": (ex.pending or {}).get("step_index"),
                })
            session.respond(choice)
            ev = session.advance()
            prompts += 1
        if end_status is None and failure is None:
            failure = {"reason": "max_prompts", "position": ex.cursor,
                       "prompt": ev.get("prompt", {}).get("name")
                       if ev.get("kind") == "prompt" else ev.get("kind"),
                       "available": []}
        final_snap = None
        if session is not None:
            try:
                final_snap = session.snapshot2()
            except Exception:
                final_snap = None
        remaining = ex._remaining_steps()
        out = {
            "solved": goal_hit is not None,
            "end_status": end_status,
            "plan_executed": not remaining,
            "steps_done": len(ex.plan) - len(remaining),
            "plan_length": len(ex.plan),
            "prompts": len(ex.entries),
            "elapsed_sec": round(time.perf_counter() - t0, 4),
            "failure": failure,
            "notes": ex.notes,
            "entries": ex.entries,
            "trace": ex.trace,
            "goal_hit_step": ex.goal_hit_step,
            "goal_missing": (goal_missing(goal_hit or final_snap, ex.goal,
                                          ex.self_player)
                             if (goal_hit or final_snap) is not None else None),
            "final": snapshot_summary(goal_hit or final_snap, ex.self_player)
            if (goal_hit or final_snap) is not None else None,
            "core_errors": list(session.core.errors) if session else [],
        }
        return out
    finally:
        if session is not None:
            session.close()
        if ex.owns_corpus:
            corpus.close()
