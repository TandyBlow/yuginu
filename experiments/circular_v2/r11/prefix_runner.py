"""Drive real duels with recorded action prefixes and replayable choices."""
import time

from ..choice_filter import p0_legal_choices, prompt_choices
from ..goaless_options import resolve_spec
from ..native_duel import DuelSession
from ..r6.continuation_util import _pref_choice
from ..r6.card_overlay import make_overlay_corpus
from ..r8.executor import PlanExecutor
from ..r8.goalcheck import goal_holds
from .prefix_util import _choose_active, _pick_pass, choice_obj, choice_plain


def run_plan_session(session, ev, spec, plan, goal, facts, active_player=0,
                     other_policy=None, stop_on_goal=False,
                     stop_at_opponent_main=False, auto_pass=False,
                     max_prompts=700, record=None, corpus=None,
                     script_source="lua"):
    ex = PlanExecutor(spec, plan, goal, facts, corpus=corpus,
                      script_source=script_source)
    ex.self_player = int(active_player)
    actions = [] if record is None else record
    prompts = 0
    failure = None
    end_status = None
    goal_hit = None
    pass_mode = False
    stop_prompt = None
    t0 = time.perf_counter()
    while prompts < max_prompts:
        snap = session.snapshot2()
        if goal_holds(snap, goal, active_player) and not session.chain_active:
            goal_hit = snap
            if stop_on_goal:
                end_status = "goal"
                break
            if auto_pass:
                pass_mode = True
        if ev["kind"] == "end":
            end_status = "end"
            break
        p = ev["prompt"]
        if stop_at_opponent_main and p.get("player") == 1 and \
                p["name"] == "SELECT_IDLECMD" and \
                int(snap.get("turn_player", -1)) == 1:
            end_status = "opponent_main"
            sraw, _ = prompt_choices(p)
            stop_prompt = {"name": p["name"], "player": p.get("player"),
                           "choices": [c.get("label") for c in sraw]}
            break
        raw, err = prompt_choices(p)
        if err:
            failure = {"reason": "protocol_decode_error", "prompt": p["name"],
                       "detail": err}
            break
        if not raw:
            failure = {"reason": "empty_choices", "prompt": p["name"]}
            break
        note = None
        if p.get("player") == active_player:
            if auto_pass and not pass_mode and not ex._remaining_steps():
                pass_mode = True
            choice, note, err = _choose_active(ex, p, raw, pass_mode)
            if choice is None:
                failure = {"reason": err or "choice_failed",
                           "prompt": p["name"], "note": note,
                           "available": [c.get("label") for c in raw][:12]}
                choice = _pref_choice(raw) or raw[0]
                # record failing choice so replay reaches same state
                actions.append({"i": prompts, "prompt": p["name"],
                                "player": p.get("player"),
                                "label": choice.get("label"),
                                "choice": choice_plain(choice), "note": "fail"})
                session.respond(choice)
                ev = session.advance()
                prompts += 1
                break
        else:
            choice = None
            if other_policy is not None:
                choice = other_policy(p, raw, snap, session, ev)
            if choice is None:
                choice = _pref_choice(raw) or raw[0]
                note = "other_pref"
        actions.append({"i": prompts, "prompt": p["name"],
                        "player": p.get("player"),
                        "label": choice.get("label"),
                        "choice": choice_plain(choice), "note": note})
        if len(ex.trace) < 900:
            ex.trace.append({"i": prompts, "prompt": p["name"],
                             "player": p.get("player"),
                             "label": choice.get("label"), "note": note,
                             "cursor": ex.cursor})
        ex.entries.append({"prompt": p["name"], "label": choice.get("label")})
        session.respond(choice)
        ev = session.advance()
        prompts += 1
    if end_status is None and failure is None:
        end_status = "max_prompts"
    snap = session.snapshot2()
    if goal_hit is None and goal_holds(snap, goal, active_player) and \
            not session.chain_active:
        goal_hit = snap
    return {"actions": actions, "prompts": prompts, "failure": failure,
            "end_status": end_status, "goal_hit": goal_hit,
            "solved": goal_hit is not None, "snap": snap,
            "steps_done": len(ex.plan) - len(ex._remaining_steps()),
            "plan_length": len(ex.plan), "trace": ex.trace,
            "notes": ex.notes, "stop_prompt": stop_prompt,
            "elapsed_sec": round(time.perf_counter() - t0, 4)}


def new_session(spec, corpus=None, script_source="lua", root=None):
    resolved = resolve_spec(spec, "conservative", False)
    owns = corpus is None
    corpus = corpus or make_overlay_corpus(root=root)
    session = DuelSession(resolved, mode="conservative", corpus=corpus,
                          root=root, extended=True,
                          script_source=script_source, strict_scripts=False,
                          allow_missing_scripts=True)
    ev = session.advance()
    return session, ev, resolved, corpus, owns


def build_opening_turn(spec, plan, goal, facts, corpus=None,
                       script_source="lua", max_prompts=700):
    session, ev, resolved, cor, own = new_session(
        spec, corpus, script_source)
    try:
        res = run_plan_session(
            session, ev, resolved, plan, goal, facts, active_player=0,
            stop_at_opponent_main=True, auto_pass=True,
            max_prompts=max_prompts, corpus=cor, script_source=script_source)
        res["initial_hand"] = sorted(int(x) for x in resolved.get("hand", ()))
        res["spec"] = resolved
        return res
    finally:
        session.close()
        if own and hasattr(cor, "close"):
            cor.close()


def replay_prefix(spec, actions, corpus=None, script_source="lua", root=None):
    session, ev, resolved, cor, own = new_session(
        spec, corpus, script_source, root)
    try:
        for idx, act in enumerate(actions):
            if ev["kind"] != "prompt":
                return {"ok": False, "at": idx, "reason": "duel_ended",
                        "session": session, "ev": ev, "corpus": cor,
                        "owns_corpus": own}
            p = ev["prompt"]
            if p["name"] != act["prompt"]:
                return {"ok": False, "at": idx, "reason": "prompt_mismatch",
                        "expected": act["prompt"], "got": p["name"],
                        "session": session, "ev": ev, "corpus": cor,
                        "owns_corpus": own}
            session.respond(choice_obj(act["choice"]))
            ev = session.advance()
        return {"ok": True, "session": session, "ev": ev,
                "snap": session.snapshot2(), "spec": resolved,
                "corpus": cor, "owns_corpus": own}
    except Exception as exc:
        try:
            session.close()
        finally:
            if own and hasattr(cor, "close"):
                cor.close()
        return {"ok": False, "reason": f"replay_exception:{exc}",
                "session": None, "ev": None}
