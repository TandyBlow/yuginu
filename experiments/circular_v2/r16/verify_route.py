"""Replay a route from scratch on the real engine and confirm the win event."""
from .duel import make_runner
from .state_hash import summary2, state_digest


def verify_route(spec, route, player, mode="v2", corpus=None,
                 script_source=None):
    try:
        runner = make_runner(spec, mode=mode, corpus=corpus, extended=True,
                             prefix=route, script_source=script_source)
    except Exception as exc:
        return {"ok": False, "reason": f"replay_start: {type(exc).__name__}: {exc}"}
    try:
        win = runner.win_info()
        if win is None:
            return {"ok": False, "reason": "replay_no_win",
                    "final": summary2(runner.snapshot2())}
        ok = win["winner"] == player
        return {"ok": ok, "win": win, "reason": None if ok else "wrong_winner",
                "final": summary2(runner.snapshot2()),
                "final_digest": state_digest(runner.snapshot2()),
                "events": [e for e in runner.session.events
                           if e["kind"] in ("attack", "battle", "damage",
                                            "recover", "pay_lp", "win",
                                            "draw", "summoning",
                                            "spsummoning", "move")][-80:]}
    except Exception as exc:
        return {"ok": False, "reason": f"replay_error: {type(exc).__name__}: {exc}"}
    finally:
        runner.close()
