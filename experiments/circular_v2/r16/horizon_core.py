"""Bounded finite-horizon max/min evaluation over real ocgcore sessions."""
from ..native_protocol import UnsupportedMessage
from ..replay import make_entry, prompt_hash
from .policy import policy_greedy
from .state_hash import state_digest, public_snapshot
from .lethal_order import order_choices, order_attacker_choices
from .search_core import lite_entry, _do
from .horizon_math import leaf, unknown, combine_decision


def _eval(runner, ctx, prefix, path_sigs, depth):
    try:
        if runner.last_retry:
            return unknown()
        path = set(path_sigs)
        while True:
            win = runner.win_info()
            if win:
                ctx.terminals += 1
                if win["winner"] == ctx.player:
                    return leaf("win")
                if win["winner"] == ctx.player ^ 1:
                    return leaf("loss")
                return leaf("draw")
            if runner.ev["kind"] == "end":
                ctx.terminals += 1
                return leaf("continue")
            if runner.state["turn_count"] > ctx.cutoff_turn:
                ctx.terminals += 1
                return leaf("continue")
            if len(prefix) > ctx.max_prompts or depth > ctx.max_depth:
                ctx.unknowns += 1
                return unknown()
            ctx.steps += 1
            p = runner.prompt()
            snap = runner.snapshot2()
            obs = (public_snapshot(snap, ctx.player)
                   if ctx.information_mode == "public_info" else snap)
            sig = (p["name"], prompt_hash(p), state_digest(obs),
                   runner.state["turn_count"], p.get("player"))
            if sig in path:
                ctx.unknowns += 1
                return unknown()
            path.add(sig)
            cache_key = (sig,)
            cached = ctx.memo.get(cache_key)
            if cached is not None:
                ctx.memo_hits += 1
                return cached
            legal, meta = runner.legal(p)
            if meta.get("blocked"):
                ctx.unsupported = {"prompt": p["name"], "reason": meta["blocked"]}
                ctx.unknowns += 1
                return unknown()
            if not legal:
                ctx.unknowns += 1
                return unknown()
            actor = p.get("player")
            rule = ctx.self_rule if actor == ctx.player else ctx.opp_rule
            if len(legal) == 1:
                entry, retry = _do(runner, legal[0], p)
                if retry:
                    ctx.unknowns += 1
                    return unknown()
                prefix = prefix + [entry]
                depth += 1
                continue
            if rule == "greedy":
                choice = policy_greedy(runner, p, legal)
                if choice is None:
                    ctx.unknowns += 1
                    return unknown()
                entry, retry = _do(runner, choice, p)
                if retry:
                    ctx.unknowns += 1
                    return unknown()
                prefix = prefix + [entry]
                depth += 1
                continue
            if ctx.budget[0] <= 0:
                ctx.unknowns += 1
                return unknown()
            ctx.budget[0] -= 1
            ctx.expansions += 1
            if actor == ctx.player:
                options = order_choices(p, legal, obs, ctx.player, None)
            else:
                options = order_attacker_choices(p, legal, obs, ctx.player)
            live, runner = runner, None
            results = []
            for idx, c in enumerate(options):
                if idx > 0 and ctx.budget[0] <= 0:
                    ctx.unknowns += 1
                    results.append(unknown())
                    break
                if idx == 0:
                    entry, retry = _do(live, c, p)
                    child, live = live, None
                    if retry:
                        child.close()
                        results.append(unknown())
                        continue
                else:
                    entry = lite_entry(make_entry(c, p))
                    entry["player"] = p.get("player")
                    try:
                        child = ctx.make(prefix + [entry])
                    except UnsupportedMessage as exc:
                        ctx.unsupported = {"prompt": p["name"], "reason": str(exc)}
                        results.append(unknown())
                        continue
                    except Exception as exc:
                        ctx.error = f"{type(exc).__name__}: {exc}"
                        results.append(unknown())
                        continue
                result = _eval(child, ctx, prefix + [entry], path, depth + 1)
                results.append(result)
                if (rule == "max" and result["complete"]
                        and result["dist"] is not None
                        and result["dist"]["win"] >= 1.0 - 1e-12):
                    if live is not None:
                        live.close()
                    return result
            if live is not None:
                live.close()
            combined = combine_decision(results, rule)
            if (combined["complete"] and combined["unknown_U"] == 0
                    and combined["dist"] is not None):
                ctx.memo[cache_key] = combined
            return combined
    finally:
        if runner is not None:
            runner.close()
