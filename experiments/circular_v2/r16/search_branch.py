"""OR/AND branching over live ocgcore sessions."""
from ..native_protocol import UnsupportedMessage
from ..replay import make_entry, prompt_hash
from .policy import is_pass_choice, interference_cost
from .state_hash import state_digest, public_snapshot
from .lethal_order import order_choices, order_attacker_choices
from .search_core import (FOUND, FAIL, BUDGET, UNSUPPORTED, ERROR,
                          lite_entry, _do, _deterministic)
from .search_branch_arena import branch_checkpoint
from ..r17.optimizations import fast_state_digest


def _explore(runner, ctx, prefix, path_sigs, depth, opp_budget, owned=True):
    try:
        if runner.last_retry:
            return FAIL, None
        path = set(path_sigs)
        while True:
            if getattr(ctx, "deadline", None) is not None and ctx.timed_out():
                ctx.time_exhausted = True
                return BUDGET, None
            win = runner.win_info()
            if win:
                if win["winner"] == ctx.attacker:
                    return FOUND, list(prefix)
                ctx.note_fail({"win_for_other": win})
                return FAIL, None
            if runner.ev["kind"] == "end":
                ctx.note_fail({"end": "engine_end"})
                return FAIL, None
            if (ctx.start_turn is not None
                    and (runner.state["turn_count"] != ctx.start_turn
                         or runner.state["turn_player"] != ctx.start_player)):
                ctx.note_fail({"end": "turn_changed"})
                return FAIL, None
            if len(prefix) > ctx.max_prompts or depth > ctx.max_depth:
                ctx.limit_hit = True
                return BUDGET, None
            ctx.steps += 1
            p = runner.prompt()
            if getattr(ctx, "algo", "baseline") == "opt":
                if (ctx.information_mode != "public_info"
                        and hasattr(runner, "digest")):
                    snap = (runner.snapshot2()
                            if (p["name"] == "SELECT_IDLECMD"
                                and p.get("player") == ctx.attacker) else None)
                    obs = snap
                    sig = (p["name"], prompt_hash(p), runner.digest())
                else:
                    snap = runner.snapshot2()
                    obs = (public_snapshot(snap, ctx.attacker)
                           if ctx.information_mode == "public_info" else snap)
                    sig = (p["name"], prompt_hash(p), fast_state_digest(obs))
            else:
                snap = runner.snapshot2()
                obs = (public_snapshot(snap, ctx.attacker)
                       if ctx.information_mode == "public_info" else snap)
                sig = (p["name"], prompt_hash(p), state_digest(obs))
            if sig in path:
                ctx.note_fail({"cycle": p["name"]})
                return FAIL, None
            path.add(sig)
            legal, meta = runner.legal(p)
            if meta.get("blocked"):
                ctx.unsupported = {"prompt": p["name"], "reason": meta["blocked"]}
                return UNSUPPORTED, None
            if not legal:
                ctx.dead += 1
                ctx.note_fail({"dead": p["name"]})
                return FAIL, None
            is_attacker = (p.get("player") == ctx.attacker)
            if is_attacker and len(legal) == 1:
                entry, retry = _do(runner, legal[0], p)
                if retry:
                    ctx.note_fail({"retry": p["name"]})
                    return FAIL, None
                prefix = prefix + [entry]
                depth += 1
                continue
            if not is_attacker and ctx.opponent_mode == "policy":
                entry = _deterministic(runner, p, legal, ctx.opp_policy)
                if entry is None:
                    ctx.note_fail({"opp_no_choice": p["name"]})
                    return FAIL, None
                prefix = prefix + [entry]
                depth += 1
                continue
            if is_attacker:
                ordered = order_choices(p, legal, obs, ctx.attacker,
                                        ctx.order_context)
                options = [(c, 0) for c in ordered]
            else:
                pass_present = any(is_pass_choice(c) for c in legal)
                ordered = order_attacker_choices(p, legal, obs, ctx.attacker)
                options = []
                for c in ordered:
                    cost = (interference_cost(p, c) if pass_present else 0)
                    if opp_budget is not None and cost > opp_budget:
                        continue
                    options.append((c, cost))
                if not options:
                    ctx.note_fail({"opp_no_allowed": p["name"]})
                    return FAIL, None
            if len(options) > 1:
                if ctx.budget <= 0:
                    ctx.budget_exhausted = True
                    return BUDGET, None
                ctx.budget -= 1
                ctx.expansions += 1
            ctx.nodes += 1
            if (getattr(ctx, "backend", "replay") == "arena"
                    and getattr(runner, "supports_checkpoints", False)):
                return branch_checkpoint(runner, ctx, p, options, is_attacker,
                                         prefix, path, depth, opp_budget,
                                         _explore)
            live = runner
            runner = None
            results = []
            found_route = None
            for idx, (c, cost) in enumerate(options):
                if idx > 0 and (ctx.budget <= 0 or (ctx.deadline is not None and ctx.timed_out())):
                    if ctx.deadline is not None and ctx.timed_out():
                        ctx.time_exhausted = True
                    else:
                        ctx.budget_exhausted = True
                    results.append(BUDGET)
                    break
                if idx == 0:
                    entry, retry = _do(live, c, p)
                    child, live = live, None
                    if retry:
                        child.close()
                        ctx.note_fail({"retry": p["name"], "choice": c["label"]})
                        results.append(FAIL)
                        if not is_attacker:
                            return FAIL, None
                        continue
                else:
                    entry = lite_entry(make_entry(c, p))
                    entry["player"] = p.get("player")
                    child_prefix = prefix + [entry]
                    try:
                        child = ctx.make(child_prefix)
                    except UnsupportedMessage as exc:
                        ctx.unsupported = {"prompt": p["name"],
                                           "reason": str(exc)}
                        results.append(UNSUPPORTED)
                        continue
                    except Exception as exc:
                        ctx.error = f"{type(exc).__name__}: {exc}"
                        results.append(ERROR)
                        continue
                res, route = _explore(
                    child, ctx, prefix + [entry], path, depth + 1,
                    None if opp_budget is None else max(0, opp_budget - cost))
                results.append(res)
                if is_attacker:
                    if res == FOUND:
                        return FOUND, route
                else:
                    if res == FAIL:
                        return FAIL, None
                    if res == FOUND and found_route is None:
                        found_route = route
                        if len(ctx.branch_samples) < 32:
                            ctx.branch_samples.append(
                                {"opp_choice": c["label"],
                                 "route_len": len(route)})
                if res == UNSUPPORTED and not ctx.unsupported:
                    ctx.unsupported = {"prompt": p["name"]}
                if res == ERROR and not ctx.error:
                    ctx.error = "child_engine_error"
            if live is not None:
                live.close()
            if not is_attacker:
                if ERROR in results:
                    return ERROR, None
                if UNSUPPORTED in results:
                    return UNSUPPORTED, None
                if BUDGET in results or ctx.budget_exhausted:
                    return BUDGET, None
                if results and all(r == FOUND for r in results):
                    return FOUND, found_route
                return FAIL, None
            if ERROR in results:
                return ERROR, None
            if UNSUPPORTED in results:
                return UNSUPPORTED, None
            if BUDGET in results or ctx.budget_exhausted:
                return BUDGET, None
            return FAIL, None
    finally:
        if owned and runner is not None:
            runner.close()
