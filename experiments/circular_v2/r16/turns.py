"""Advance real engine prefixes to turn boundaries for search roots."""
from .duel import make_runner, normalize_spec
from .policy import pass_choice, resolve_policy
from .search_core import lite_entry
from .state_hash import summary2


def _decline(runner, prompt, legal):
    return pass_choice(legal)


def _advance_until(spec, stop_fn, policy_fn, mode="v2", corpus=None,
                   max_prompts=300, extended=True, script_source=None):
    runner = make_runner(spec, mode=mode, corpus=corpus, extended=extended,
                         script_source=script_source)
    prompts = 0
    try:
        while runner.at_prompt():
            if stop_fn(runner):
                break
            if prompts >= max_prompts:
                return {"status": "PROMPT_LIMIT",
                        "prefix_full": [lite_entry(a) for a in runner.actions],
                        "snapshot": summary2(runner.snapshot2()),
                        "state": dict(runner.state), "prompts": prompts}
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked") or not legal:
                return {"status": "BLOCKED" if meta.get("blocked") else "NO_LEGAL",
                        "prefix_full": [lite_entry(a) for a in runner.actions],
                        "prompt": p.get("name"), "reason": meta,
                        "state": dict(runner.state)}
            choice = policy_fn(runner, p, legal) or pass_choice(legal) or legal[0]
            runner.respond(choice)
            prompts += 1
            if runner.win_info():
                return {"status": "ENDED",
                        "prefix_full": [lite_entry(a) for a in runner.actions],
                        "win": runner.win_info(),
                        "snapshot": summary2(runner.snapshot2()),
                        "state": dict(runner.state), "prompts": prompts}
        return {"status": "OK",
                "prefix": [lite_entry(a) for a in runner.actions],
                "prefix_full": [lite_entry(a) for a in runner.actions],
                "snapshot": summary2(runner.snapshot2()),
                "state": dict(runner.state), "prompts": prompts}
    finally:
        runner.close()


def prefix_to_turn(spec, player=None, mode="v2", corpus=None, **kw):
    spec = normalize_spec(spec)
    player = int(spec.get("self_player", 0)) if player is None else int(player)
    spec = dict(spec)
    spec["self_player"] = player
    return _advance_until(
        spec,
        lambda r: r.state["turn_player"] == player and r.state["turn_count"] >= 1,
        _decline, mode=mode, corpus=corpus, **kw)


def prefix_to_next_turn(spec, defender=None, mode="v2", corpus=None, **kw):
    spec = normalize_spec(spec)
    defender = int(spec.get("self_player", 0)) if defender is None else int(defender)
    spec = dict(spec)
    spec["self_player"] = defender
    return _advance_until(
        spec, lambda r: r.state["turn_count"] >= 1 and r.state["turn_player"] != defender,
        _decline, mode=mode, corpus=corpus, **kw)


def advance_turn_with_policy(spec, player, policy="greedy", prefix=(),
                             mode="v2", corpus=None, max_prompts=250,
                             script_source=None):
    """Play the current turn with a policy and stop at win or turn change."""
    pol = resolve_policy(policy)
    runner = make_runner(spec, mode=mode, corpus=corpus, extended=True,
                         prefix=prefix, script_source=script_source)
    try:
        start_turn = runner.state["turn_count"]
        prompts = 0
        while runner.at_prompt():
            win = runner.win_info()
            if win:
                return {"status": "ENDED", "win": win, "prompts": prompts,
                        "actions": list(runner.actions),
                        "state": dict(runner.state),
                        "snapshot": summary2(runner.snapshot2())}
            if (runner.state["turn_count"] != start_turn
                    or runner.state["turn_player"] != player):
                return {"status": "OK", "prompts": prompts,
                        "actions": list(runner.actions),
                        "state": dict(runner.state),
                        "snapshot": summary2(runner.snapshot2())}
            if prompts >= max_prompts:
                return {"status": "PROMPT_LIMIT", "prompts": prompts,
                        "actions": list(runner.actions),
                        "state": dict(runner.state)}
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked") or not legal:
                return {"status": "UNSUPPORTED" if meta.get("blocked")
                        else "NO_LEGAL", "prompt": p.get("name"),
                        "reason": meta, "prompts": prompts,
                        "actions": list(runner.actions)}
            choice = pol(runner, p, legal)
            if choice is None:
                return {"status": "NO_CHOICE", "prompt": p.get("name"),
                        "prompts": prompts, "actions": list(runner.actions)}
            runner.respond(choice)
            prompts += 1
        return {"status": "ENDED", "win": runner.win_info(),
                "prompts": prompts, "actions": list(runner.actions),
                "state": dict(runner.state)}
    finally:
        runner.close()
