"""Opponent next-turn lethal threat analysis on the real engine."""
from .lethal import (find_lethal, search_spec, _extract,
                     STATUS_FOUND, STATUS_NONE)
from .interference import _finalize, _summarize, single_interference_replan
from .turns import prefix_to_next_turn


def advance_to_opponent_turn(duel_state, defender=None, mode="v2", corpus=None,
                             max_prompts=300, script_source=None):
    spec, defender, prefix = _extract(duel_state, defender, None)
    adv = prefix_to_next_turn(spec, defender=defender, mode=mode,
                              corpus=corpus, max_prompts=max_prompts,
                              script_source=script_source)
    return spec, defender, prefix, adv


def analyze_next_turn_threat(duel_state, defender=None, budgets=(1, 2),
                             fixed_policies=("activate", "greedy"),
                             search_budget=200, mode="v2", corpus=None,
                             max_prompts=600, max_depth=300,
                             script_source=None, replan_budget=100,
                             information_mode="perfect_info"):
    spec, defender, base_prefix, adv = advance_to_opponent_turn(
        duel_state, defender=defender, mode=mode, corpus=corpus,
        max_prompts=max_prompts, script_source=script_source)
    attacker = 1 - defender
    out = {
        "status": "OK", "defender": defender, "attacker": attacker,
        "advance_status": adv.get("status"),
        "advanced": {
            "prompts": adv.get("prompts"),
            "win": adv.get("win"),
            "state": adv.get("state"),
            "snapshot": adv.get("snapshot"),
            "prefix_len": len(adv.get("prefix", [])),
            "prefix": adv.get("prefix", []),
        },
        "modes": {},
    }
    if adv.get("status") == "ENDED":
        out["status"] = "DUEL_ENDED_BEFORE_TURN"
        out["modes"]["result"] = {"status": adv.get("win")}
        return out
    if adv.get("status") not in ("OK",):
        out["status"] = "ADVANCE_FAILED"
        out["advance_reason"] = adv.get("reason")
        return out
    next_prefix = list(adv.get("prefix", []))
    att_spec, _, _ = _extract(spec, attacker, [])
    no_def = find_lethal(
        spec, player=attacker, search_budget=search_budget,
        opponent_policy="decline", information_mode=information_mode,
        mode=mode, corpus=corpus, max_prompts=max_prompts,
        max_depth=max_depth, prefix=next_prefix,
        script_source=script_source)
    out["modes"]["no_defense"] = _summarize(no_def)
    if no_def["status"] == STATUS_FOUND and no_def.get("route"):
        out["single_stopping_interference"] = single_interference_replan(
            att_spec, next_prefix, no_def["route"], attacker,
            budget=replan_budget, mode=mode, corpus=corpus,
            script_source=script_source, max_prompts=max_prompts)
    else:
        out["single_stopping_interference"] = {
            "cases": [], "all_replannable": False, "case_count": 0,
            "found_count": 0}
    for pol in fixed_policies:
        raw = find_lethal(
            spec, player=attacker, search_budget=search_budget,
            opponent_policy=pol, information_mode=information_mode,
            mode=mode, corpus=corpus, max_prompts=max_prompts,
            max_depth=max_depth, prefix=next_prefix,
            script_source=script_source)
        out["modes"][f"defender_policy_{pol}"] = _summarize(raw)
    for k in budgets:
        raw = search_spec(
            att_spec, prefix=next_prefix, player=attacker,
            search_budget=search_budget, opponent_mode="universal",
            interference_budget=k, information_mode=information_mode,
            mode=mode, corpus=corpus, max_prompts=max_prompts,
            max_depth=max_depth, script_source=script_source)
        raw = _finalize(raw, att_spec, attacker, mode, corpus, script_source)
        out["modes"][f"defender_interference_{k}"] = _summarize(raw)
    out["answers"] = {
        "opponent_has_lethal_if_ignored": no_def["status"] == STATUS_FOUND,
        "opponent_lethal_vs_fixed_defense": any(
            v["status"] == STATUS_FOUND for k, v in out["modes"].items()
            if k.startswith("defender_policy_")),
        "opponent_lethal_through_up_to_k": {
            k: out["modes"].get(f"defender_interference_{k}", {}).get(
                "status") == STATUS_FOUND for k in budgets},
        "stopping_interferences": [
            c for c in out.get("single_stopping_interference", {}).get(
                "cases", []) if c.get("status") == STATUS_NONE],
    }
    return out
