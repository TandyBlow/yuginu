"""Job runner and compact result rows for Round-4 matrices."""
import hashlib
import multiprocessing
import time

from .config import SearchConfig
from .coverage import tactic_key, visible_board_key
from .routes import evaluate_routes
from .search import run_search

STAT_KEYS = (
    "nodes_explored", "decisions", "fresh_sessions", "branches_generated",
    "max_depth_reached", "pruned_duplicate_states", "pruned_cycles",
    "pruned_symmetry_options", "pruned_filler_options", "pruned_shuffle_options",
    "pruned_battle_options", "dead_ends", "turn_limit_states", "duel_end_states",
    "blocked_states", "error_states", "unexplored_children", "unique_states",
    "replay_sec", "settle_sec", "messages_seen", "responses_seen", "prompts_seen",
    "decision_prompt_types", "novel_feature_atoms", "script_fallbacks",
)


def _sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest() if text else None


def compact_row(out, cfg, routes=None, opp_policy=None):
    summary = out["summary"]
    stats = summary["stats"]
    elapsed = stats.get("elapsed_sec") or 0.0
    terminals = out["result"]["terminals"]
    boards, tactics = set(), set()
    for t in terminals:
        snap = t.get("snapshot")
        if snap is not None:
            boards.add(_sha(visible_board_key(snap)))
            tactics.add(_sha(tactic_key(t)))
    row = {
        "config": cfg.as_dict(),
        "elapsed_sec": elapsed,
        "budget_hit": stats.get("budget", []),
        "stats": {k: stats.get(k) for k in STAT_KEYS},
        "coverage": summary["coverage"],
        "ca": summary.get("ca"),
        "board_hashes": sorted(x for x in boards if x),
        "tactic_hashes": sorted(x for x in tactics if x),
        "throughput": {
            "nodes_per_sec": round(stats.get("nodes_explored", 0) / elapsed, 3)
            if elapsed else None,
            "decisions_per_sec": round(stats.get("decisions", 0) / elapsed, 3)
            if elapsed else None,
            "responses_per_sec": round(stats.get("responses_seen", 0) / elapsed, 3)
            if elapsed else None,
            "fresh_replays_per_sec": round(stats.get("fresh_sessions", 0) / elapsed, 3)
            if elapsed else None,
            "tactics_per_sec": round(summary["coverage"]["distinct_tactic_representatives"]
                                     / elapsed, 3) if elapsed else None,
            "prefix_replay_share": round(stats.get("replay_sec", 0.0) / elapsed, 4)
            if elapsed else None,
            "duplicate_state_ratio": summary["coverage"].get("duplicate_state_ratio"),
        },
    }
    if routes is not None and opp_policy is not None:
        row["route_eval"] = evaluate_routes(
            terminals, routes, opp_policy,
            self_player=int(0))
    return row


def _job(payload):
    spec, cfg_dict, routes, opp_policy = payload
    cfg = SearchConfig(**cfg_dict)
    t0 = time.perf_counter()
    out = run_search(spec, cfg)
    row = compact_row(out, cfg, routes, opp_policy)
    row["wall_sec"] = round(time.perf_counter() - t0, 4)
    row["job"] = {"script_source": cfg.script_source,
                  "algorithm": cfg.search_algorithm,
                  "pruning_mode": cfg.pruning_mode,
                  "action_order": cfg.action_order,
                  "node_budget": cfg.node_budget,
                  "time_budget": cfg.time_budget,
                  "seed": cfg.seed, "opp_policy": opp_policy}
    return row


def run_jobs(payloads, workers=1):
    if workers <= 1 or len(payloads) <= 1:
        return [_job(p) for p in payloads]
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=min(workers, len(payloads))) as pool:
        return pool.map(_job, payloads, chunksize=1)


def union_metrics(rows):
    boards = set()
    tactics = set()
    for r in rows:
        boards.update(r.get("board_hashes") or ())
        tactics.update(r.get("tactic_hashes") or ())
    return {"boards_union": len(boards), "tactics_union": len(tactics),
            "rows": len(rows),
            "elapsed_sum": round(sum(r["elapsed_sec"] for r in rows), 3)}
