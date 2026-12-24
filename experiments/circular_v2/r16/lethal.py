"""Generic single-turn lethal solver on the real ocgcore engine."""
import time

from ..native_protocol import UnsupportedMessage
from .search_core import Context, FOUND, FAIL, BUDGET, UNSUPPORTED, ERROR
from .search_branch import _explore
from .state_hash import summary2
from .format import route_zh
from .lethal_input import _flip_spec, _extract
from .verify_route import verify_route

STATUS_FOUND = "FOUND_LETHAL"
STATUS_NONE = "PROVEN_NO_LETHAL"
STATUS_BUDGET = "BUDGET_EXHAUSTED"
STATUS_UNSUP = "PROTOCOL_UNSUPPORTED"
STATUS_ERR = "ENGINE_ERROR"
STATUS_MISMATCH = "REPLAY_MISMATCH"


def search_spec(spec, prefix=(), player=None, search_budget=200,
                opponent_mode="policy", opponent_policy="decline",
                interference_budget=None, information_mode="perfect_info",
                mode="v2", corpus=None, max_prompts=600, max_depth=300,
                strict_scripts=False, script_source=None, order_context=None,
                require_turn_player=True, backend="replay", arena_dll=None,
                reserve_bytes=None, stop_gc=True, algo="baseline",
                time_limit=None):
    t0 = time.perf_counter()
    spec, player, prefix = _extract({"spec": spec, "prefix": prefix},
                                    player, list(prefix))
    prefix = [dict(e) for e in prefix]
    ctx = Context(spec, player, budget=search_budget, mode=mode, corpus=corpus,
                  opponent_mode=opponent_mode, opponent_policy=opponent_policy,
                  interference_budget=interference_budget,
                  max_prompts=max_prompts, max_depth=max_depth,
                  extended=True, script_source=script_source,
                  strict_scripts=strict_scripts, order_context=order_context,
                  information_mode=information_mode, backend=backend,
                  arena_dll=arena_dll, reserve_bytes=reserve_bytes,
                  stop_gc=stop_gc, algo=algo, time_limit=time_limit)
    runner = None
    try:
        runner = ctx.make(prefix)
    except UnsupportedMessage as exc:
        return _wrap(STATUS_UNSUP, False, spec, player, ctx, prefix, t0, [],
                     {"reason": str(exc), "msg_id": exc.msg_id})
    except Exception as exc:
        return _wrap(STATUS_ERR, None, spec, player, ctx, prefix, t0, [],
                     {"reason": f"{type(exc).__name__}: {exc}"})
    root_snap = runner.snapshot2()
    win = runner.win_info()
    if win is not None:
        runner.close()
        ok = win["winner"] == player
        return _wrap(STATUS_FOUND if ok else STATUS_NONE, ok, spec, player, ctx,
                     prefix, t0, [], {"already_ended": win,
                                      "root_snapshot": summary2(root_snap)})
    if require_turn_player:
        if runner.state["turn_player"] != player:
            info = {"turn_player": runner.state["turn_player"],
                    "turn_count": runner.state["turn_count"],
                    "root_snapshot": summary2(root_snap)}
            runner.close()
            return _wrap("NOT_SELF_TURN", None, spec, player, ctx, prefix, t0,
                         [], info)
    ctx.start_turn = runner.state["turn_count"]
    ctx.start_player = runner.state["turn_player"]
    opp_budget = (interference_budget if opponent_mode == "universal"
                  else None)
    try:
        res, route = _explore(runner, ctx, prefix, set(), 0, opp_budget)
        runner = None
    except Exception as exc:
        ctx.error = f"{type(exc).__name__}: {exc}"
        res, route = ERROR, None
    finally:
        if runner is not None:
            runner.close()
    info = {"root_snapshot": summary2(root_snap),
            "opponent_mode": opponent_mode,
            "opponent_policy": (opponent_policy if opponent_mode == "policy"
                                else None),
            "interference_budget": interference_budget,
            "time_limit": ctx.time_limit,
            "time_exhausted": ctx.time_exhausted,
            "information_mode": information_mode,
            "start_turn": ctx.start_turn, "start_turn_player": ctx.start_player,
            "unsupported": ctx.unsupported,
            "error": ctx.error,
            "branch_samples": list(ctx.branch_samples),
            "fail_reason_sample": ctx.fail_reasons[:20]}
    if res == FOUND:
        route = route or prefix
        return _wrap("RAW_FOUND", True, spec, player, ctx, prefix, t0, route, info)
    if res == UNSUPPORTED:
        return _wrap(STATUS_UNSUP, None, spec, player, ctx, prefix, t0, [], info)
    if res == ERROR:
        return _wrap(STATUS_ERR, None, spec, player, ctx, prefix, t0, [], info)
    if res == BUDGET or ctx.budget_exhausted or ctx.limit_hit or ctx.time_exhausted:
        info["budget_exhausted"] = ctx.budget_exhausted
        info["time_exhausted"] = ctx.time_exhausted
        info["limit_hit"] = ctx.limit_hit
        return _wrap(STATUS_BUDGET, None, spec, player, ctx, prefix, t0, [], info)
    info["exhaustive"] = True
    info["completeness_basis"] = (
        "all engine-reported legal choices explored at every reached decision "
        "node; no value-based pruning; only same-path state cycles pruned")
    if ctx.unsupported:
        return _wrap(STATUS_UNSUP, None, spec, player, ctx, prefix, t0, [], info)
    if ctx.error:
        return _wrap(STATUS_ERR, None, spec, player, ctx, prefix, t0, [], info)
    return _wrap(STATUS_NONE, False, spec, player, ctx, prefix, t0, [], info)


def _wrap(status, lethal, spec, player, ctx, prefix, t0, route, info):
    return {
        "status": status, "lethal": lethal, "player": player,
        "route": route, "route_zh": route_zh(route, player),
        "search": {
            "budget_initial": ctx.budget + ctx.expansions,
            "budget_remaining": ctx.budget,
            "decision_expansions": ctx.expansions,
            "prompt_nodes": ctx.nodes,
            "engine_steps": ctx.steps,
            "dead_ends": ctx.dead,
            "elapsed_sec": round(time.perf_counter() - t0, 4),
        },
        "conditions": info,
    }


def find_lethal(duel_state, player=None, search_budget=200,
                opponent_policy="decline", information_mode="perfect_info",
                mode="v2", corpus=None, max_prompts=600, max_depth=300,
                prefix=None, strict_scripts=False, script_source=None,
                order_context=None, backend="replay", arena_dll=None,
                reserve_bytes=None, stop_gc=True, algo="baseline",
                time_limit=None):
    spec, player, prefix = _extract(duel_state, player, prefix)
    raw = search_spec(spec, prefix=prefix, player=player,
                      search_budget=search_budget, opponent_mode="policy",
                      opponent_policy=opponent_policy,
                      information_mode=information_mode, mode=mode,
                      corpus=corpus, max_prompts=max_prompts,
                      max_depth=max_depth, strict_scripts=strict_scripts,
                      script_source=script_source, order_context=order_context,
                      backend=backend, arena_dll=arena_dll,
                      reserve_bytes=reserve_bytes, stop_gc=stop_gc,
                      algo=algo, time_limit=time_limit)
    if raw["status"] != "RAW_FOUND":
        raw["status"] = raw["status"] if raw["status"] != STATUS_NONE else STATUS_NONE
        return raw
    route = raw["route"]
    check = verify_route(spec, route, player, mode=mode, corpus=corpus,
                         script_source=script_source)
    if not check["ok"]:
        raw.update(status=STATUS_MISMATCH, lethal=None, replay_check=check)
        return raw
    raw.update(status=STATUS_FOUND, lethal=True, replay_check=check)
    return raw
