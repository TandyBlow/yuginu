"""Diagnostic hooks and terminal recording helpers for goal-less DFS."""
import time

from .goaless_records import record_non_decision
from .state_key import digest_key, board_key, rng_count


def budget_stop(stats, max_nodes, timeout, max_depth, t0, depth, diag_hook):
    if stats["nodes_explored"] >= max_nodes:
        reason = "nodes"
    elif timeout and time.perf_counter() - t0 > timeout:
        reason = "time"
    elif depth > max_depth:
        reason = "depth"
    else:
        return False
    stats["budget"].add(reason)
    if diag_hook is not None:
        diag_hook({"kind": "budget", "reason": reason, "depth": depth,
                   "node_index": stats["nodes_explored"]})
    return True


def make_diag_hook(diag_hook, t0, goal_fn):
    if diag_hook is None:
        def _noop(*args, **kwargs):
            return None
        return _noop

    def _diag(event, res, h, depth, node_index, st, choices=None,
              pruned_reason=None, parent_h=None, parent_choice=None):
        diag_hook({
            "kind": event, "status": st, "node_index": node_index,
            "depth": depth, "time_sec": round(time.perf_counter() - t0, 6),
            "state_hash": h, "pruned_reason": pruned_reason,
            "parent_hash": parent_h, "parent_choice": parent_choice,
            "prefix": res.get("prefix", []),
            "prompt_name": (res.get("prompt") or {}).get("name"),
            "choices": list(choices) if choices is not None else None,
            "snapshot": res.get("snapshot"), "events": res.get("events", ()),
            "chain_active": res.get("chain_active", ()),
            "goal_hit": bool(goal_fn is not None and st == "goal"),
        })
    return _diag


def make_stop_hook(initial, all_hashes, rec, hook_depth, mode):
    def _stop_hook(stop):
        snap = stop["snapshot"]
        if initial["snap"] is None:
            initial["snap"] = snap
        evs = stop.get("events", ())
        ca = stop.get("chain_active", ())
        key = board_key(snap, evs, ca, rng_count(evs), mode)
        h = digest_key(key)
        all_hashes.add(h)
        rec.record("voluntary_stop", "forced_pass", hook_depth[0], stop["prefix"],
                   snap, evs, ca, h, prompt_name=stop["prompt"]["name"], auto=True)
    return _stop_hook


def add_edge(edges, parent, child):
    if parent is not None and child is not None:
        edges.setdefault(parent, set()).add(child)


def check_goal(goal_fn, res, snap, goal_hit, stop, diag, node_index, depth,
               parent_h, parent_choice, t0):
    if goal_fn is not None and snap is not None:
        hit = goal_fn(snap, res)
        if hit:
            goal_hit[0] = {
                "node_index": node_index, "depth": depth,
                "time_sec": round(time.perf_counter() - t0, 6),
                "status": res["status"], "prefix": res.get("prefix", []),
                "prompt": res.get("prompt"), "snapshot": snap,
                "events": res.get("events", ()),
                "chain_active": res.get("chain_active", ()),
                "goal": hit,
            }
            diag("node", res, None, depth, node_index, "goal",
                 parent_h=parent_h, parent_choice=parent_choice)
            stop[0] = True
            if res.get("_live") is not None:
                res["_live"][0].close()
            return True
    return False


def record_terminal_state(rec, stats, res, depth, snap, evs, ca, h):
    st = res["status"]
    if st in ("turn_limit", "end"):
        name = "turn_limit" if st == "turn_limit" else "duel_end"
        stats["turn_limit_states" if st == "turn_limit" else "duel_end_states"] += 1
        rec.record(name, name, depth, res.get("prefix", []), snap, evs, ca, h,
                   prompt_name=(res.get("prompt") or {}).get("name"))
    else:
        record_non_decision(rec, stats, st, res, depth, snap, evs, ca, h)
