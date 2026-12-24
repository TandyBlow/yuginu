"""Replay-based prefix expander on the real arena engine."""
from ..r16.lethal_order import order_choices as r16_order
from ..r16.search_core import _do
from ..r17.arena import ArenaRunner, DEFAULT_RESERVE
from . import info as I
from . import macro as M
from . import ordering as O
from . import planner
from .engine_lookahead import (_apply_auto, _child_record, _obs, _score, _sig)


def expand_prefix(ctx, prefix, depth=0, path_sigs=frozenset(), first=None):
    """Replay prefix and either return terminal state or decision children."""
    try:
        runner = ArenaRunner(ctx.spec, mode="v2", corpus=ctx.corpus,
                             extended=True, prefix=prefix, arena_dll=None,
                             reserve_bytes=DEFAULT_RESERVE, stop_gc=True)
    except Exception as exc:
        ctx.error = f"replay: {type(exc).__name__}: {exc}"
        return {"kind": "ERROR", "reason": ctx.error}
    working, path = list(prefix), set(path_sigs)
    try:
        while True:
            if ctx.timed_out():
                ctx.time_exhausted = True
                return {"kind": "BUDGET", "reason": "time"}
            win = runner.win_info()
            if win:
                kind = "win" if win["winner"] == ctx.player else "win_other"
                ctx.note_leaf(kind, first)
                if kind == "win":
                    return {"kind": "WIN", "route": working}
                return {"kind": "FAIL", "reason": "win_other"}
            if runner.ev["kind"] == "end":
                ctx.note_leaf("engine_end", first)
                return {"kind": "FAIL", "reason": "engine_end"}
            if (ctx.start_turn is not None and
                    (runner.state["turn_count"] != ctx.start_turn or
                     runner.state["turn_player"] != ctx.start_player)):
                ctx.note_leaf("turn_changed", first)
                return {"kind": "FAIL", "reason": "turn_changed"}
            if len(working) > ctx.max_prompts or depth > ctx.max_depth:
                ctx.limit_hit = True
                return {"kind": "BUDGET", "reason": "limit"}
            ctx.steps += 1
            p = runner.prompt()
            snap = runner.snapshot2()
            obs = (I.public_observation(snap, ctx.player)
                   if ctx.information_mode == "public_info" else snap)
            sig, okey = _sig(ctx, p, obs)
            if sig in path:
                ctx.cycles += 1
                ctx.note_leaf("cycle_" + p["name"], first, p["name"])
                return {"kind": "FAIL", "reason": "cycle"}
            path.add(sig)
            if ctx.dedup_enabled and ctx.visited.check(sig):
                ctx.dedup_pruned += 1
                return {"kind": "FAIL", "reason": "dedup"}
            legal, meta = runner.legal(p)
            if meta.get("blocked"):
                ctx.unsupported = {"prompt": p["name"], "reason": meta["blocked"]}
                return {"kind": "UNSUPPORTED", "reason": "blocked"}
            if not legal:
                ctx.note_leaf("no_legal", first, p["name"])
                return {"kind": "FAIL", "reason": "no_legal"}
            is_att = (p.get("player") == ctx.player)
            if not is_att or len(legal) == 1:
                entry, bad = _apply_auto(ctx, runner, p, legal, working, depth)
                if bad or entry is None:
                    ctx.note_leaf("auto_retry" if is_att else "opp_no_choice",
                                  first, p["name"])
                    return {"kind": "FAIL", "reason": "auto_retry"}
                working.append(entry)
                depth += 1
                ctx.auto_steps += 1
                continue
            pick, why = M.macro_decision(p, legal, obs, ctx.player, ctx)
            if pick is not None:
                entry, retry = _do(runner, pick, p)
                if retry:
                    return {"kind": "FAIL", "reason": "macro_retry"}
                working.append(entry)
                depth += 1
                ctx.macro_steps += 1
                ctx.by_action[pick["label"].split(":", 1)[0]] += 1
                continue
            if ctx.budget <= 0:
                ctx.budget_exhausted = True
                return {"kind": "BUDGET", "reason": "budget"}
            ctx.budget -= 1
            ctx.expansions += 1
            ctx.nodes += 1
            ctx.max_depth_seen = max(ctx.max_depth_seen, depth)
            ctx.by_prompt[p["name"]] += 1
            ctx.legal_counts[len(legal)] += 1
            ctx.depth_hist[depth] += 1
            ctx.by_first_action[str(first)] += 1
            if ctx.ordering == "raw_engine":
                options = list(legal)
            elif ctx.ordering == "r16":
                options = r16_order(p, legal, obs, ctx.player, None)
            elif ctx.ordering == "naive":
                options = list(legal)
            else:
                options = O.order_choices(p, legal, obs, ctx.player, ctx)
            if ctx.avoid_labels:
                options = [c for _, c in sorted(
                    enumerate(options),
                    key=lambda x: (x[1]["label"] in ctx.avoid_labels, x[0]))]
            plan_bonus, plan_why, plan = None, None, None
            if ctx.use_v2 and (ctx.algo in ("H5", "H6") or
                               ctx.macro_level == "plan_guided"):
                plan_bonus, plan_why, plan = planner.plan_choice_bonus(
                    p, options, obs, ctx.player, ctx)
                if any(b for b in plan_bonus):
                    pairs = list(zip(options, plan_bonus, plan_why))
                    pairs.sort(key=lambda x: -x[1])
                    options = [x[0] for x in pairs]
                    plan_bonus = [x[1] for x in pairs]
                    plan_why = [x[2] for x in pairs]
            if len(ctx.decision_samples) < 60:
                ctx.decision_samples.append({
                    "prompt": p["name"], "first": first, "depth": depth,
                    "ordered": [c["label"] for c in options][:12],
                    "legal_count": len(legal),
                    "utility": _score(ctx, obs, depth)["utility"],
                })
            cp = runner.save()
            children = []
            for idx, c in enumerate(options):
                if idx > 0:
                    runner.restore(cp)
                child = _child_record(ctx, runner, p, c, idx, working, depth,
                                      path, first, plan_bonus, plan_why)
                if child is None:
                    continue
                if child.get("win"):
                    runner.pop(cp)
                    return {"kind": "WIN", "route": child["route"]}
                if ctx.por_enabled and ctx.information_mode != "public_info":
                    dup = next((x for x in children
                                if x["obs_key"] == child["obs_key"]), None)
                    if dup is not None:
                        ctx.por_pruned += 1
                        continue
                children.append(child)
            runner.pop(cp)
            if not children:
                return {"kind": "FAIL", "reason": "all_children_terminal"}
            return {"kind": "DECISION", "prompt": p, "obs": obs,
                    "children": children, "ordered": [c["label"] for c in options],
                    "plan": plan}
    except Exception as exc:
        ctx.error = f"{type(exc).__name__}: {exc}"
        return {"kind": "ERROR", "reason": ctx.error}
    finally:
        try:
            runner.close()
        except Exception:
            pass
