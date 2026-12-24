"""Paired deck replacement sample evaluation and summary bounds."""
import time

from . import decks
from .battle_runner import run_directed
from .lethal import find_lethal, search_spec
from .interference import _finalize
from .policy import policy_greedy, resolve_policy
from .turns import prefix_to_turn, advance_turn_with_policy

KNOWN_OUTCOME = ("WIN_SELF", "WIN_OPP", "DRAW")


def compact_rollout(spec, max_turns=2, max_prompts=400, mode="v2",
                    self_policy="greedy", opp_policy="greedy"):
    t0 = time.time()
    try:
        r = run_directed(spec, resolve_policy(self_policy),
                         opp_policy=resolve_policy(opp_policy),
                         name="rollout", max_turns=max_turns,
                         max_prompts=max_prompts, mode=mode)
    except Exception as exc:
        return {"status": "ERROR", "error": f"{type(exc).__name__}: {exc}",
                "elapsed_sec": round(time.time() - t0, 3)}
    draws = [e for e in r["events"] if e["kind"] == "draw"]
    open_draws = [{"player": e["player"], "count": e["count"],
                   "codes": e["codes"]} for e in draws[:2]]
    return {
        "status": r["status"],
        "winner": r["win_event"]["player"] if r["win_event"] else None,
        "win_reason": r["win_event"]["reason"] if r["win_event"] else None,
        "turns": len([e for e in r["events"] if e["kind"] == "new_turn"]),
        "damage": [[e["player"], e["amount"]] for e in r["events"]
                   if e["kind"] == "damage"],
        "attacks": len([e for e in r["events"] if e["kind"] == "attack"]),
        "opening_draws": open_draws,
        "final_lp": r["final_summary"]["lp"],
        "prompts": len(r["prompts"]),
        "action_count": len(r["actions"]),
        "replay_ok": r["replay_consistency"].get("ok"),
        "fallback_scripts": r["fallback_scripts"],
        "elapsed_sec": round(time.time() - t0, 3),
    }


def _prefix_state(spec, player=1, mode="v2"):
    if player == 0:
        return [], {"status": "OK", "prompts": 0, "turn1_no_prefix": True}
    t = prefix_to_turn(spec, player=player, mode=mode, max_prompts=250)
    if t.get("status") != "OK":
        return None, t
    return t.get("prefix", []), {"status": "OK", "prompts": t.get("prompts")}


def _budget_search(spec, prefix, player, budget, info="public_info",
                   mode="v2", universal=False):
    t0 = time.time()
    try:
        if universal:
            raw = search_spec(
                spec, prefix=prefix, player=player, search_budget=budget,
                opponent_mode="universal", interference_budget=1,
                information_mode=info, mode=mode, max_prompts=250)
            raw = _finalize(raw, spec, player, mode, None, None)
        else:
            raw = find_lethal(
                spec, player=player, search_budget=budget,
                opponent_policy="decline", information_mode=info,
                mode=mode, max_prompts=250, prefix=prefix)
        return {
            "status": raw["status"],
            "lethal": raw.get("lethal"),
            "expansions": raw.get("search", {}).get("decision_expansions"),
            "engine_steps": raw.get("search", {}).get("engine_steps"),
            "budget": budget,
            "elapsed_sec": round(time.time() - t0, 3),
            "exhaustive": raw.get("conditions", {}).get("exhaustive"),
            "replay_ok": raw.get("replay_check", {}).get("ok")
            if raw.get("replay_check") else None,
        }
    except Exception as exc:
        return {"status": "ERROR", "error": f"{type(exc).__name__}: {exc}",
                "elapsed_sec": round(time.time() - t0, 3)}


def evaluate_variant(spec, meta, opts):
    out = {"deck": meta["self_deck"]}
    sp = opts.get("self_player", 1)
    rollout = compact_rollout(
        spec, max_turns=opts.get("max_turns", 2),
        max_prompts=opts.get("max_prompts", 400),
        mode=opts.get("mode", "v2"),
        self_policy=opts.get("self_policy", "greedy"),
        opp_policy=opts.get("opp_policy", "greedy"))
    out["rollout"] = rollout
    prefix, adv = _prefix_state(spec, player=sp, mode=opts.get("mode", "v2"))
    out["turn_prefix"] = adv
    if prefix is not None:
        out["current_lethal"] = _budget_search(
            spec, prefix, sp, opts.get("lethal_budget", 4),
            info="public_info", mode=opts.get("mode", "v2"))
        out["interference_one"] = _budget_search(
            spec, prefix, sp, opts.get("interference_budget", 3),
            info="public_info", mode=opts.get("mode", "v2"), universal=True)
        if opts.get("check_threat", True):
            t0 = time.time()
            adv2 = advance_turn_with_policy(
                spec, player=sp, policy=opts.get("self_policy", "greedy"),
                prefix=prefix, mode=opts.get("mode", "v2"),
                max_prompts=opts.get("max_prompts", 400))
            if adv2.get("status") == "ENDED":
                out["next_turn_threat"] = {
                    "status": "SELF_TURN_ENDED",
                    "win": adv2.get("win"),
                    "elapsed_sec": round(time.time() - t0, 3)}
            elif adv2.get("status") == "OK":
                out["next_turn_threat"] = _budget_search(
                    spec, adv2["actions"], 1 - sp,
                    opts.get("threat_budget", 3), info="public_info",
                    mode=opts.get("mode", "v2"))
                out["next_turn_threat"]["turn"] = adv2.get("state", {}).get(
                    "turn_count")
            else:
                out["next_turn_threat"] = {
                    "status": adv2.get("status"), "prompt": adv2.get("prompt"),
                    "elapsed_sec": round(time.time() - t0, 3)}
    else:
        out["current_lethal"] = {"status": "PREFIX_" + str(adv.get("status"))}
        out["interference_one"] = {"status": "PREFIX_" + str(adv.get("status"))}
        out["next_turn_threat"] = {"status": "PREFIX_" + str(adv.get("status"))}
    return out


def evaluate_sample(pair, seed, opts):
    sp = opts.get("self_player", 1)
    base_spec, base_meta = decks.build_initial_state(
        pair["base_deck"], pair["opp_deck"], seed=seed, self_player=sp)
    mod_spec, mod_meta = decks.build_initial_state(
        pair["mod_deck"], pair["opp_deck"], seed=seed, self_player=sp)
    return {
        "pair": pair["name"], "seed": seed,
        "base_deck": pair["base_deck"], "mod_deck": pair["mod_deck"],
        "opp_deck": pair["opp_deck"],
        "base_meta": {k: base_meta[k] for k in (
            "expected_self_opening", "expected_opp_opening",
            "expected_next_draw_self", "expected_next_draw_opp", "seed")},
        "mod_meta": {k: mod_meta[k] for k in (
            "expected_self_opening", "expected_opp_opening",
            "expected_next_draw_self", "expected_next_draw_opp", "seed")},
        "base": evaluate_variant(base_spec, base_meta, opts),
        "mod": evaluate_variant(mod_spec, mod_meta, opts),
    }
