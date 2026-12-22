"""Runtime hooks and accounting for graph searches."""
import time

from ..goaless_records import record_non_decision
from ..state_key import digest_key, board_key, rng_count


class GraphSearchRuntime:
    def __init__(self, t0, cfg, rec, stats, all_hashes, edges, initial,
                 hook_depth, diag_hook, goal_fn):
        self.t0 = t0
        self.cfg = cfg
        self.rec = rec
        self.stats = stats
        self.all_hashes = all_hashes
        self.edges = edges
        self.initial = initial
        self.hook_depth = hook_depth
        self.diag_hook = diag_hook
        self.goal_fn = goal_fn

    def diag(self, event, res, h, depth, node_index, st, choices=None,
             pruned_reason=None, parent_h=None, parent_choice=None):
        if self.diag_hook is None:
            return
        self.diag_hook({
            "kind": event, "status": st, "node_index": node_index,
            "depth": depth, "time_sec": round(time.perf_counter() - self.t0, 6),
            "state_hash": h, "pruned_reason": pruned_reason,
            "parent_hash": parent_h, "parent_choice": parent_choice,
            "prefix": res.get("prefix", []),
            "prompt_name": (res.get("prompt") or {}).get("name"),
            "choices": list(choices) if choices is not None else None,
            "snapshot": res.get("snapshot"), "events": res.get("events", ()),
            "chain_active": res.get("chain_active", ()),
            "goal_hit": bool(self.goal_fn is not None and st == "goal"),
        })

    def stop_hook(self, stop):
        snap = stop["snapshot"]
        if self.initial["snap"] is None:
            self.initial["snap"] = snap
        evs, ca = stop.get("events", ()), stop.get("chain_active", ())
        h = digest_key(board_key(snap, evs, ca, rng_count(evs),
                                 self.cfg.pruning_mode))
        self.all_hashes.add(h)
        self.rec.record("voluntary_stop", "forced_pass", self.hook_depth[0],
                        stop["prefix"], snap, evs, ca, h,
                        prompt_name=stop["prompt"]["name"], auto=True)

    def record_terminal(self, res, depth, snap, parent_h):
        evs, ca = res.get("events", ()), res.get("chain_active", ())
        if snap is not None:
            h = digest_key(board_key(snap, evs, ca, rng_count(evs),
                                     self.cfg.pruning_mode))
        else:
            from ..goaless_records import prefix_sha
            h = digest_key(("prefix", prefix_sha(res.get("prefix", []))))
        self.all_hashes.add(h)
        if parent_h is not None:
            self.edges.setdefault(parent_h, set()).add(h)
        st = res["status"]
        if st in ("turn_limit", "end"):
            name = "turn_limit" if st == "turn_limit" else "duel_end"
            self.stats["turn_limit_states" if st == "turn_limit" else "duel_end_states"] += 1
            self.rec.record(name, name, depth, res.get("prefix", []), snap,
                            evs, ca, h,
                            prompt_name=(res.get("prompt") or {}).get("name"))
        else:
            record_non_decision(self.rec, self.stats, st, res, depth, snap,
                                evs, ca, h)
        return h

    def account_res(self, res):
        self.stats["replay_sec"] += res.get("replay_sec", 0.0)
        self.stats["settle_sec"] += res.get("settle_sec", 0.0)
        self.stats["messages_seen"] += res.get("delta_messages", 0)
        self.stats["responses_seen"] += res.get("delta_responses", 0)
        self.stats["prompts_seen"] += res.get("delta_prompts", 0)
        if res.get("fallback_scripts"):
            self.stats["script_fallbacks"] = sorted(
                set(self.stats["script_fallbacks"]) | set(res["fallback_scripts"]))
