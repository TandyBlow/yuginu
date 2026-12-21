"""Prefix-replay depth-first search over engine-legal choices."""
import time

from script_model.engine.corpus import Corpus
from .native_duel import find_root
from .replay import drive_prefix, make_entry, prompt_hash
from .resources import board_signature
from .events import action_history


def _close(live):
    if live is not None:
        live[0].close()


def solve(spec, goal, mode="v2", max_nodes=4000, max_depth=160, timeout=60.0,
          root=None, dedup_states=True):
    root = root or find_root()
    corpus = Corpus(root=root)
    t0 = time.perf_counter()
    stats = {
        "nodes_explored": 0, "decisions": 0, "branches_generated": 0,
        "max_depth_reached": 0, "pruned_filler_options": 0,
        "pruned_shuffle_options": 0, "pruned_battle_options": 0,
        "pruned_symmetry_options": 0, "pruned_cycles": 0,
        "pruned_duplicate_states": 0, "dead_ends": 0, "duel_end_states": 0,
        "blocked_states": 0, "duplicate_state_observations": 0,
        "fresh_session_replays": 0, "budget": {}, "unsupported_examples": [],
        "blocked_example": None, "dedup_states": dedup_states,
    }
    budgets, seen_states, found, root_status = set(), {}, None, None
    visited = {}

    def explore(prefix, depth, ancestors, live=None, pending=None):
        nonlocal found, root_status
        if found is not None:
            _close(live)
            return True
        if timeout and time.perf_counter() - t0 > timeout:
            budgets.add("time")
            _close(live)
            return False
        if stats["nodes_explored"] >= max_nodes:
            budgets.add("nodes")
            _close(live)
            return False
        if depth > max_depth:
            budgets.add("depth")
            _close(live)
            return False
        if live is None:
            stats["fresh_session_replays"] += 1
        res = drive_prefix(spec, mode, prefix, goal=goal, corpus=corpus, root=root,
                           live=live, pending_choice=pending, keep_live=True)
        stats["nodes_explored"] += 1
        stats["max_depth_reached"] = max(stats["max_depth_reached"], depth)
        status = res["status"]
        if depth == 0:
            root_status = status
        if status == "goal":
            found = res
            return True
        if status == "blocked":
            stats["blocked_states"] += 1
            if stats["blocked_example"] is None:
                stats["blocked_example"] = {"reason": res.get("reason"),
                                            "prefix_len": len(prefix)}
            if res.get("reason", {}).get("reason") == "unsupported_message":
                if len(stats["unsupported_examples"]) < 8:
                    stats["unsupported_examples"].append(res["reason"])
            return False
        if status == "dead":
            stats["dead_ends"] += 1
            return False
        if status == "end":
            stats["duel_end_states"] += 1
            return False
        if status == "error":
            stats["blocked_states"] += 1
            if stats["blocked_example"] is None:
                stats["blocked_example"] = {"reason": res.get("reason"),
                                            "prefix_len": len(prefix)}
            return False
        if status != "decision":
            return False
        stats["decisions"] += 1
        choices = res["choices"]
        meta = res.get("meta", {})
        stats["pruned_filler_options"] += meta.get("filler_filtered", 0)
        stats["pruned_shuffle_options"] += meta.get("shuffle_pruned", 0)
        stats["pruned_battle_options"] += meta.get("battle_pruned", 0)
        stats["pruned_symmetry_options"] += meta.get("symmetry_pruned", 0)
        prompt = res["prompt"]
        th, ah = action_history(res.get("events", ()))
        sig = (board_signature(res["snapshot"]), prompt_hash(prompt),
               th, ah, tuple(res.get("chain_active", ())))
        seen_states[sig] = seen_states.get(sig, 0) + 1
        if seen_states[sig] > 1:
            stats["duplicate_state_observations"] += 1
        live_pair = res.get("_live")
        if sig in ancestors:
            stats["pruned_cycles"] += 1
            _close(live_pair)
            return False
        if dedup_states:
            prev_depth = visited.get(sig)
            if prev_depth is not None and depth >= prev_depth:
                stats["pruned_duplicate_states"] += 1
                _close(live_pair)
                return False
            if prev_depth is None or depth < prev_depth:
                visited[sig] = depth
        stats["branches_generated"] += len(choices)
        next_anc = ancestors | {sig}
        consumed = False
        for idx, choice in enumerate(choices):
            if stats["nodes_explored"] >= max_nodes:
                budgets.add("nodes")
                break
            if timeout and time.perf_counter() - t0 > timeout:
                budgets.add("time")
                break
            child_prefix = res["prefix"] + [make_entry(choice, prompt)]
            if idx == 0 and live_pair is not None:
                consumed = True
                ok = explore(child_prefix, depth + 1, next_anc,
                             live=live_pair, pending=choice)
            else:
                ok = explore(child_prefix, depth + 1, next_anc)
            if ok:
                return True
        if live_pair is not None and not consumed:
            _close(live_pair)
        return False

    explore([], 0, frozenset())
    elapsed = time.perf_counter() - t0
    corpus.close()
    stats["elapsed_sec"] = round(elapsed, 4)
    stats["budget"] = sorted(budgets)
    if found is not None:
        status = "found"
        solution = {
            "goal": found["goal"], "prefix": found["prefix"],
            "prompt": found["prompt"], "snapshot": found["snapshot"],
            "events": found["events"],
        }
    else:
        solution = None
        if root_status == "blocked" or (stats["blocked_states"] and
                                        stats["nodes_explored"] == stats["blocked_states"]):
            status = "blocked"
        elif budgets:
            status = "budget_exhausted"
        elif root_status == "error":
            status = "error"
        else:
            status = "exhausted_no_solution"
    return {"status": status, "stats": stats, "solution": solution,
            "root_status": root_status}
