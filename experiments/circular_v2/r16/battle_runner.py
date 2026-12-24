"""Directed scenario policies and replay-checked runner."""
import time

from .battle_cases import _first
from .duel import make_runner
from .policy import pass_choice, policy_decline
from .state_hash import state_digest, summary2


def policy_basic(runner, prompt, legal, attack=True, chain_codes=(),
                 activate_any=False, yes=False, target_player="opp",
                 cancel_first=False):
    name = prompt["name"]
    if name == "SELECT_IDLECMD":
        if activate_any:
            hit = _first(legal, ("activate:",))
            if hit:
                return hit
        if attack:
            hit = _first(legal, ("to_bp",))
            if hit:
                return hit
        return pass_choice(legal) or legal[0]
    if name == "SELECT_BATTLECMD":
        if attack:
            hit = _first(legal, ("attack:",))
            if hit:
                return hit
        return pass_choice(legal) or legal[0]
    if name == "SELECT_CARD":
        if cancel_first:
            hit = _first(legal, ("cancel", "select:none"))
            if hit:
                return hit
        want = (runner.self_player if target_player == "self"
                else 1 - runner.self_player)
        for c in legal:
            cards = c.get("cards") or []
            if "cancel" in c["label"] or c["label"].startswith("select:none"):
                continue
            if cards and all(x.get("player") == want for x in cards):
                return c
        for c in legal:
            if "cancel" not in c["label"] and not c["label"].startswith("select:none"):
                return c
        return legal[0]
    if name == "SELECT_CHAIN":
        chains = [c for c in legal if c["label"].startswith("chain:")]
        if chain_codes:
            for c in chains:
                if any(f"c{code}" in c["label"] for code in chain_codes):
                    return c
        if activate_any and chains:
            return chains[0]
        return pass_choice(legal) or legal[0]
    if name in ("SELECT_YESNO", "SELECT_EFFECTYN"):
        if yes:
            hit = _first(legal, ("yes",))
            if hit:
                return hit
        return policy_decline(runner, prompt, legal)
    if name == "SELECT_PLACE":
        return _first(legal, ("place:",)) or legal[0]
    if name == "SELECT_POSITION":
        for bit in (1, 4, 2, 8):
            hit = _first(legal, (f"position:{bit}",))
            if hit:
                return hit
    return legal[0]


def run_directed(spec, policy, opp_policy=None, prefix=(), name="",
                 stop_fn=None, max_prompts=300, mode="v2", corpus=None,
                 script_source=None, strict_scripts=False, max_turns=None):
    t0 = time.perf_counter()
    runner = make_runner(spec, mode=mode, corpus=corpus, extended=True,
                         prefix=prefix, script_source=script_source,
                         strict_scripts=strict_scripts)
    root_snap = runner.snapshot2()
    prompts = []
    status = "STOPPED"
    try:
        for step in range(max_prompts):
            win = runner.win_info()
            if win:
                status = win["status"]
                break
            if max_turns is not None and runner.state["turn_count"] > max_turns:
                status = "TURN_LIMIT"
                break
            if not runner.at_prompt():
                status = "ENDED"
                break
            p = runner.prompt()
            legal, meta = runner.legal(p)
            rec = {"index": step, "name": p["name"], "player": p.get("player"),
                   "desc": p.get("desc"),
                   "legal": [c["label"] for c in legal]}
            if stop_fn and stop_fn(runner, runner.actions):
                prompts.append(rec)
                status = "STOPPED"
                break
            if meta.get("blocked") or not legal:
                rec["blocked"] = meta
                prompts.append(rec)
                status = "UNSUPPORTED" if meta.get("blocked") else "NO_LEGAL"
                break
            policy_fn = policy
            if opp_policy is not None and p.get("player") != runner.self_player:
                policy_fn = opp_policy
            choice = policy_fn(runner, p, legal)
            if choice is None:
                rec["no_choice"] = True
                prompts.append(rec)
                status = "NO_CHOICE"
                break
            rec["chosen"] = choice["label"]
            prompts.append(rec)
            runner.respond(choice)
        else:
            status = "PROMPT_LIMIT"
        win = runner.win_info()
        events = list(runner.session.events)
        final_snap = runner.snapshot2()
        final_state = dict(runner.state)
        full_actions = list(runner.actions)
        raw_types = [m["type"] for m in runner.session.messages]
        raw_batches = len(runner.session.raw_batches)
        fallback = sorted(runner.session.fallback_scripts)
        end_p = runner.prompt() if runner.at_prompt() else None
        expected = {"win": win, "digest": state_digest(final_snap),
                    "prompt": (end_p["name"], end_p.get("raw_payload_hex"))
                    if end_p else None}
    finally:
        runner.close()
    replay = _replay_check(spec, full_actions, mode, corpus, script_source,
                           expected)
    return {
        "name": name, "status": status, "mode": mode,
        "script_source": script_source or mode,
        "initial_state": summary2(root_snap),
        "spec": {k: v for k, v in spec.items() if k not in ("forbidden",)},
        "prefix": list(prefix),
        "prompts": prompts,
        "legal_action_sets": {str(p["index"]): p["legal"] for p in prompts},
        "actions": full_actions,
        "events": events,
        "raw_message_types": raw_types,
        "raw_batch_count": raw_batches,
        "lp_changes": [e for e in events if e["kind"] in (
            "damage", "recover", "lpupdate", "pay_lp")],
        "zone_changes": [e for e in events if e["kind"] in (
            "move", "summoning", "spsummoning", "set", "pos_change")],
        "attacks": [e for e in events if e["kind"] == "attack"],
        "battles": [e for e in events if e["kind"] == "battle"],
        "win_event": next((e for e in reversed(events) if e["kind"] == "win"),
                          None),
        "final_state": final_state,
        "final_summary": summary2(final_snap),
        "final_digest": expected["digest"],
        "replay_consistency": replay,
        "fallback_scripts": fallback,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def _replay_check(spec, full_actions, mode, corpus, script_source, expected):
    try:
        r = make_runner(spec, mode=mode, corpus=corpus, extended=True,
                        prefix=full_actions, script_source=script_source)
        try:
            win = r.win_info()
            prompt = r.prompt() if r.at_prompt() else None
            snap = r.snapshot2()
            got_prompt = ((prompt["name"], prompt.get("raw_payload_hex"))
                          if prompt else None)
            res = {
                "same_win": win == expected["win"],
                "same_digest": state_digest(snap) == expected["digest"],
                "same_prompt": got_prompt == expected["prompt"],
            }
            res["ok"] = all(res.values())
            return res
        finally:
            r.close()
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "ok": False}
