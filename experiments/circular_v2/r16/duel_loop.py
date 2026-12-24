"""Policy-driven duel rollout loop built on the Runner."""
import time

from ..native_protocol import UnsupportedMessage
from .duel import make_runner
from .policy import resolve_policy
from .snapshot import summary


def run_policy(spec, self_policy="greedy", opp_policy="decline", mode="v2",
               corpus=None, max_prompts=800, max_turns=None, prefix=(),
               extended=False, script_source=None, stop_on_win=True):
    pol_self = resolve_policy(self_policy)
    pol_opp = resolve_policy(opp_policy)
    t0 = time.perf_counter()
    runner = None
    try:
        runner = make_runner(spec, mode=mode, corpus=corpus, extended=extended,
                             prefix=prefix, script_source=script_source)
        sp = runner.self_player
        prompts = 0
        while True:
            win = runner.win_info()
            if win is not None:
                return _finish(runner, win["status"], win, prompts, t0, stop_on_win)
            if runner.ev["kind"] == "end":
                return _finish(runner, "ENDED", None, prompts, t0, stop_on_win)
            if max_turns is not None and runner.state["turn_count"] > max_turns:
                return _finish(runner, "TURN_LIMIT", None, prompts, t0, stop_on_win)
            if prompts >= max_prompts:
                return _finish(runner, "PROMPT_LIMIT", None, prompts, t0, stop_on_win)
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked"):
                return _finish(runner, "UNSUPPORTED", None, prompts, t0,
                               stop_on_win, reason=meta["blocked"])
            if not legal:
                return _finish(runner, "NO_LEGAL", None, prompts, t0,
                               stop_on_win, reason=meta)
            policy = pol_self if p.get("player") == sp else pol_opp
            choice = policy(runner, p, legal)
            if choice is None:
                return _finish(runner, "NO_LEGAL", None, prompts, t0,
                               stop_on_win, reason={"policy_no_choice": p["name"]})
            runner.respond(choice)
            prompts += 1
    except UnsupportedMessage as exc:
        return _error_result(runner, "UNSUPPORTED", str(exc), t0)
    except Exception as exc:
        return _error_result(runner, "ERROR", f"{type(exc).__name__}: {exc}", t0)


def _finish(runner, status, win, prompts, t0, stop_on_win, reason=None):
    snap = runner.snapshot() if status in (
        "WIN_SELF", "WIN_OPP", "DRAW", "TURN_LIMIT", "ENDED") else None
    out = {
        "status": status, "winner": win["winner"] if win else None,
        "win_reason": win["reason"] if win else None,
        "prompts": prompts, "decision_nodes": runner.decision_count,
        "actions": runner.actions, "events": list(runner.session.events),
        "state": dict(runner.state), "snapshot": snap,
        "snapshot_summary": summary(snap),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
        "init_sec": round(runner.init_sec, 4),
        "replay_sec": round(runner.replay_sec, 4),
        "core_errors": list(runner.session.core.errors),
        "fallback_scripts": sorted(runner.session.fallback_scripts),
    }
    if reason is not None:
        out["reason"] = reason
    if not stop_on_win:
        out["live"] = runner
    else:
        runner.close()
    return out


def _error_result(runner, status, reason, t0):
    out = {"status": status, "reason": reason,
           "actions": list(runner.actions) if runner else [],
           "events": list(runner.session.events) if runner else [],
           "elapsed_sec": round(time.perf_counter() - t0, 4)}
    if runner:
        out["core_errors"] = list(runner.session.core.errors)
        runner.close()
    return out
