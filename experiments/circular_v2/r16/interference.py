"""Finite opponent interference analysis (modes A-F) on the real engine."""
from ..replay import make_entry, entry_to_choice
from .duel import make_runner
from .lethal import (search_spec, find_lethal, verify_route, _extract,
                     STATUS_FOUND, STATUS_NONE, STATUS_BUDGET, STATUS_UNSUP,
                     STATUS_ERR, STATUS_MISMATCH)
from .policy import is_pass_choice, interference_cost, resolve_policy
from .search_core import lite_entry

INTERFERENCE_DEF = (
    "One interference = one optional non-pass action at an opponent prompt "
    "that also offers a pass/decline choice, at SELECT_CHAIN, SELECT_EFFECTYN, "
    "SELECT_YESNO, SELECT_OPTION, SELECT_IDLECMD or SELECT_BATTLECMD. "
    "Forced actions and target/cost selections for an already activated "
    "effect cost 0.")


def _finalize(raw, spec, player, mode, corpus, script_source):
    status = raw["status"]
    if status == "RAW_FOUND":
        check = verify_route(spec, raw["route"], player, mode=mode,
                             corpus=corpus, script_source=script_source)
        if check["ok"]:
            raw.update(status=STATUS_FOUND, lethal=True, replay_check=check)
        else:
            raw.update(status=STATUS_MISMATCH, lethal=None,
                       replay_check=check)
    return raw


def _summarize(raw):
    out = {
        "status": raw["status"], "lethal": raw.get("lethal"),
        "search": raw.get("search"),
        "opponent_mode": raw.get("conditions", {}).get("opponent_mode"),
        "opponent_policy": raw.get("conditions", {}).get("opponent_policy"),
        "interference_budget": raw.get("conditions", {}).get(
            "interference_budget"),
        "exhaustive": raw.get("conditions", {}).get("exhaustive"),
        "completeness_basis": raw.get("conditions", {}).get(
            "completeness_basis"),
        "branch_samples": raw.get("conditions", {}).get("branch_samples"),
    }
    if raw.get("route") is not None:
        out["route"] = raw["route"]
        out["route_zh"] = raw.get("route_zh")
    if raw.get("replay_check"):
        out["replay_ok"] = raw["replay_check"].get("ok")
    return out


def _universal(spec, prefix, player, k, budget, information_mode, mode,
               corpus, script_source, max_prompts, max_depth, order_context):
    raw = search_spec(
        spec, prefix=prefix, player=player, search_budget=budget,
        opponent_mode="universal", interference_budget=k,
        information_mode=information_mode, mode=mode, corpus=corpus,
        max_prompts=max_prompts, max_depth=max_depth,
        script_source=script_source, order_context=order_context)
    return _finalize(raw, spec, player, mode, corpus, script_source)


def single_interference_replan(spec, prefix, route, player, budget=100,
                               mode="v2", corpus=None, script_source=None,
                               max_cases=32, max_prompts=400):
    """From a no-interference route, try replanning after each single block."""
    cases = []
    runner = None
    try:
        runner = make_runner(spec, mode=mode, corpus=corpus, extended=True,
                             prefix=prefix, script_source=script_source)
        start = len(prefix)
        for idx in range(start, len(route)):
            if not runner.at_prompt():
                break
            p = runner.prompt()
            ent = route[idx]
            legal, meta = runner.legal(p)
            if meta.get("blocked"):
                cases.append({"at": idx, "status": STATUS_UNSUP,
                              "reason": meta["blocked"]})
                break
            if p.get("player") != player:
                pass_present = any(is_pass_choice(c) for c in legal)
                if pass_present and len(legal) > 1:
                    for c in legal:
                        if len(cases) >= max_cases:
                            break
                        if interference_cost(p, c) == 0:
                            continue
                        blk = lite_entry(make_entry(c, p))
                        blk["player"] = p.get("player")
                        child_prefix = route[:idx] + [blk]
                        raw = search_spec(
                            spec, prefix=child_prefix, player=player,
                            search_budget=budget, opponent_mode="policy",
                            opponent_policy="decline", mode=mode,
                            corpus=corpus, max_prompts=max_prompts,
                            script_source=script_source,
                            require_turn_player=False)
                        raw = _finalize(raw, spec, player, mode, corpus,
                                        script_source)
                        cases.append({
                            "at": idx, "prompt": p.get("name"),
                            "interference": c["label"],
                            "status": raw["status"],
                            "expansions": raw.get("search", {}).get(
                                "decision_expansions"),
                            "route": raw.get("route"),
                        })
            runner.respond(entry_to_choice(ent), record=False)
    except Exception as exc:
        return {"cases": cases, "error": f"{type(exc).__name__}: {exc}",
                "all_replannable": False}
    finally:
        if runner is not None:
            runner.close()
    ok = bool(cases) and all(c.get("status") == STATUS_FOUND for c in cases)
    return {"cases": cases, "all_replannable": ok,
            "case_count": len(cases),
            "found_count": sum(1 for c in cases
                               if c.get("status") == STATUS_FOUND)}


def analyze_interference(duel_state, player=None, budgets=(1, 2, 3),
                         fixed_policies=("activate",), information_mode=
                         "perfect_info", search_budget=200, mode="v2",
                         corpus=None, max_prompts=600, max_depth=300,
                         script_source=None, order_context=None,
                         enumerate_all=False, replan_budget=100):
    spec, player, prefix = _extract(duel_state, player, None)
    spec = dict(spec)
    prefix = [dict(e) for e in prefix]
    out = {
        "status": "OK", "player": player, "interference_definition":
        INTERFERENCE_DEF,
        "information_mode": information_mode,
        "modes": {},
    }
    a_raw = find_lethal(spec, player=player, search_budget=search_budget,
                        opponent_policy="decline",
                        information_mode=information_mode, mode=mode,
                        corpus=corpus, max_prompts=max_prompts,
                        max_depth=max_depth, prefix=prefix,
                        script_source=script_source,
                        order_context=order_context)
    out["modes"]["A_decline"] = _summarize(a_raw)
    if a_raw["status"] == STATUS_FOUND and a_raw.get("route"):
        out["replan_single"] = single_interference_replan(
            spec, prefix, a_raw["route"], player, budget=replan_budget,
            mode=mode, corpus=corpus, script_source=script_source,
            max_prompts=max_prompts)
    else:
        out["replan_single"] = {"cases": [], "all_replannable": False,
                                "case_count": 0, "found_count": 0}
    names = {1: "B_one", 2: "C_two", 3: "D_three"}
    for k in budgets:
        raw = _universal(spec, prefix, player, k, search_budget,
                         information_mode, mode, corpus, script_source,
                         max_prompts, max_depth, order_context)
        out["modes"][names.get(k, f"K{k}")] = _summarize(raw)
    for pol in fixed_policies:
        e_raw = find_lethal(spec, player=player, search_budget=search_budget,
                            opponent_policy=pol,
                            information_mode=information_mode, mode=mode,
                            corpus=corpus, max_prompts=max_prompts,
                            max_depth=max_depth, prefix=prefix,
                            script_source=script_source,
                            order_context=order_context)
        out["modes"][f"E_policy_{pol}"] = _summarize(e_raw)
    if enumerate_all:
        f_raw = _universal(spec, prefix, player, None, search_budget,
                           information_mode, mode, corpus, script_source,
                           max_prompts, max_depth, order_context)
        out["modes"]["F_enumerate_all"] = _summarize(f_raw)
    out["distinctions"] = {
        "exists_route": a_raw["status"] == STATUS_FOUND,
        "no_interference_win": a_raw["status"] == STATUS_FOUND,
        "replan_after_any_single_interference": bool(
            out["replan_single"].get("all_replannable")),
        "robust_strategy_one_interference": (
            out["modes"].get("B_one", {}).get("status") == STATUS_FOUND),
        "visible_info_robust_one_interference": (
            out["modes"].get("B_one", {}).get("status") == STATUS_FOUND
            if information_mode == "public_info" else None),
    }
    return out
