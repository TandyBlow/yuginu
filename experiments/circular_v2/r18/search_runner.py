"""Search dispatch, result wrapping, original-engine route verification."""
import time
from collections import Counter

from ..r16.verify_route import verify_route
from . import v2_features as VF
from .algo_beam import run_beam
from .algo_best import run_best_first
from .algo_dfs import run_dfs
from .algo_mcts import run_mcts
from .engine import R18Context, prepare_root

ALGOS = ("H0", "H1", "H2", "H3", "H4", "H5", "H6")


def summarize_obs(obs):
    if not obs:
        return None
    z = obs["zones"]
    return {
        "lp": obs.get("lp"), "turn": obs.get("turn_count"),
        "tp": obs.get("turn_player"), "phase": obs.get("phase"),
        "hand": {str(p): [c.get("code") for c in z[str(p)].get("hand", [])]
                 for p in (0, 1)},
        "mzone": {str(p): [(c.get("code"), c.get("sequence"),
                            c.get("position"))
                           for c in z[str(p)].get("mzone", [])]
                  for p in (0, 1)},
        "szone": {str(p): [(c.get("code"), c.get("sequence"),
                            c.get("position"))
                           for c in z[str(p)].get("szone", [])]
                  for p in (0, 1)},
        "grave": {str(p): [c.get("code") for c in z[str(p)].get("grave", [])]
                  for p in (0, 1)},
        "extra_counts": {str(p): len(z[str(p)].get("extra", []))
                         for p in (0, 1)},
        "deck_counts": obs.get("deck_counts"),
    }


def _counter_dict(c):
    return {str(k): int(v) for k, v in sorted(c.items(), key=lambda kv: -kv[1])}


def _dispatch(ctx, prefix, algo):
    if algo == "H0":
        return run_dfs(ctx, prefix, improved=False)
    if algo == "H1":
        return run_dfs(ctx, prefix, improved=True)
    if algo == "H2":
        return run_beam(ctx, prefix, ctx.beam_width)
    if algo == "H3":
        return run_best_first(ctx, prefix, use_plan=False)
    if algo == "H4":
        return run_mcts(ctx, prefix)
    if algo == "H5":
        return run_best_first(ctx, prefix, use_plan=True)
    if algo == "H6":
        res, route = run_beam(ctx, prefix, 4)
        if res == "FOUND":
            return res, route
        if ctx.budget <= 0 or ctx.budget_exhausted or ctx.time_exhausted:
            return "BUDGET", None
        ctx.visited = type(ctx.visited)(enabled=ctx.dedup_enabled)
        return run_best_first(ctx, prefix, use_plan=True)
    raise ValueError(f"unknown algo: {algo}")


def run_search(spec, prefix=(), player=1, algo="H1", budget=200,
               information_mode="public_info", use_v2=True, ordering="v2",
               macro_level="prompt_level", dedup=True, por=True,
               max_prompts=800, max_depth=400, time_limit=None,
               beam_width=8, mcts_c=1.4, seed=1, verify=True, corpus=None,
               lookahead_steps=0, avoid_labels=None):
    t0 = time.perf_counter()
    ctx = R18Context(spec, player, corpus=corpus, budget=budget,
                     max_prompts=max_prompts, max_depth=max_depth,
                     information_mode=information_mode, use_v2=use_v2,
                     ordering=ordering, macro_level=macro_level,
                     dedup=dedup, por=por, algo=algo, time_limit=time_limit,
                     beam_width=beam_width, mcts_c=mcts_c, seed=seed,
                     lookahead_steps=lookahead_steps,
                     avoid_labels=avoid_labels)
    if algo == "H0":
        ctx.use_v2 = False
        ctx.ordering = "r16"
        ctx.dedup_enabled = False
        ctx.lookahead_steps = -1
    if algo == "H6" and macro_level == "prompt_level":
        ctx.macro_level = "plan_guided"
    try:
        root = prepare_root(ctx, prefix)
    except Exception as exc:
        return {"status": "ERROR", "found": False, "route": None,
                "error": f"root: {type(exc).__name__}: {exc}",
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    rec = {
        "algo": algo, "player": player, "budget_initial": ctx.budget_initial,
        "information_mode": information_mode, "use_v2": ctx.use_v2,
        "ordering": ctx.ordering, "macro_level": ctx.macro_level,
        "dedup": ctx.dedup_enabled, "por": ctx.por_enabled,
        "root": summarize_obs(root["obs"]),
        "root_state": root["state"], "root_win": root["win"],
        "avoid_labels": sorted(ctx.avoid_labels),
    }
    if root["win"] is not None:
        ok = root["win"]["winner"] == player
        rec.update(status="FOUND_LETHAL" if ok else "PROVEN_NO_LETHAL",
                   found=ok, route=list(prefix) if ok else None,
                   conditions={"already_ended": True},
                   stats={"elapsed_sec": round(time.perf_counter() - t0, 3)})
        return rec
    if root["state"].get("turn_player") != player:
        rec.update(status="NOT_SELF_TURN", found=False, route=None,
                   stats={"elapsed_sec": round(time.perf_counter() - t0, 3)})
        return rec
    try:
        status, route = _dispatch(ctx, list(prefix), algo)
    except Exception as exc:
        ctx.error = f"{type(exc).__name__}: {exc}"
        status, route = "ERROR", None
    elapsed = round(time.perf_counter() - t0, 3)
    exhaustive = status == "PROVEN"
    mapped = {
        "FOUND": "FOUND_RAW", "PROVEN": "PROVEN_NO_LETHAL",
        "BUDGET": "BUDGET_EXHAUSTED", "INCOMPLETE": "BUDGET_EXHAUSTED",
        "UNSUPPORTED": "PROTOCOL_UNSUPPORTED", "ERROR": "ENGINE_ERROR",
    }.get(status, status)
    rec["status"] = mapped
    rec["found"] = status == "FOUND"
    rec["route"] = route
    rec["conditions"] = {
        "exhaustive": exhaustive,
        "budget_exhausted": ctx.budget_exhausted or status in ("BUDGET", "INCOMPLETE"),
        "limit_hit": ctx.limit_hit, "time_exhausted": ctx.time_exhausted,
        "width_pruned": ctx.width_pruned, "por_pruned": ctx.por_pruned,
        "unsupported": ctx.unsupported, "error": ctx.error,
        "completeness_basis": (
            "all engine-reported choices expanded; no value pruning"
            if exhaustive else
            "not proven no-lethal; budget/width/limits leave outcome open"),
        "heuristic_admissible": False,
    }
    rec["stats"] = {
        "budget_remaining": ctx.budget, "decision_expansions": ctx.expansions,
        "decision_nodes": ctx.nodes, "engine_steps": ctx.steps,
        "auto_steps": ctx.auto_steps, "macro_steps": ctx.macro_steps,
        "elapsed_sec": elapsed,
        "distinct_visited": len(ctx.visited.seen),
        "dedup_pruned": ctx.dedup_pruned, "por_pruned": ctx.por_pruned,
        "cycles": ctx.cycles, "max_depth_seen": ctx.max_depth_seen,
        "width_pruned": ctx.width_pruned,
    }
    rec["stats"]["by_prompt"] = _counter_dict(ctx.by_prompt)
    rec["stats"]["by_action"] = _counter_dict(ctx.by_action)
    rec["stats"]["by_action_card"] = _counter_dict(ctx.by_action_card)
    rec["stats"]["leaf_reasons"] = _counter_dict(ctx.leaf_reasons)
    rec["stats"]["by_first_action"] = _counter_dict(ctx.by_first_action)
    rec["stats"]["leaf_first_action"] = _counter_dict(ctx.leaf_first)
    rec["stats"]["legal_counts"] = _counter_dict(ctx.legal_counts)
    rec["stats"]["depth_hist"] = _counter_dict(ctx.depth_hist)
    rec["fail_samples"] = ctx.fail_samples[:20]
    rec["decision_samples"] = ctx.decision_samples[:30]
    if status == "FOUND" and route is not None:
        if verify:
            check = verify_route(spec, route, player, corpus=None)
            rec["independent_replay"] = {
                "ok": check.get("ok"), "win": check.get("win"),
                "reason": check.get("reason"),
                "final_lp": (check.get("final") or {}).get("lp"),
            }
            if check.get("ok"):
                rec["status"] = "FOUND_LETHAL"
            else:
                rec["status"] = "REPLAY_MISMATCH"
                rec["found"] = False
        else:
            rec["status"] = "FOUND_RAW"
    return rec


def run_search_and_verify(*args, **kw):
    kw.setdefault("verify", True)
    return run_search(*args, **kw)
