"""Terminal and node bookkeeping for goal-less search."""
import hashlib
import json
import time

from .resource_model import realized_features, compact_features, p0_card_zones
from .goaless_options import NODE_FEATURE_KEYS


def strip_raw(snap):
    return {k: v for k, v in snap.items() if k != "raw"}


def prefix_sha(prefix):
    raw = json.dumps(prefix, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


class GoalessRecorder:
    def __init__(self, meta, initial, collect_snapshots=True, collect_features=True,
                 self_player=0):
        self.meta = meta
        self.initial = initial
        self.collect_snapshots = collect_snapshots
        self.collect_features = collect_features
        self.self_player = self_player
        self.terminals = {}
        self.node_info = {}
        self.started = time.perf_counter()

    def features(self, snap, events):
        if not self.collect_features:
            return None, None
        f = realized_features(self.initial["snap"], snap, events, self.meta,
                              self_player=self.self_player)
        return compact_features(f), f

    def node(self, snap, events, depth):
        feats, full = self.features(snap, events)
        node = {k: full[k] for k in NODE_FEATURE_KEYS}
        node["p0_zones"] = p0_card_zones(snap, self.self_player)
        node["activated"] = tuple(full["activated"])
        node["depth"] = depth
        return feats, node

    def note_node(self, state_hash, snap, events, depth):
        if not self.collect_features or state_hash in self.node_info:
            return
        _, node = self.node(snap, events, depth)
        self.node_info[state_hash] = node

    def record(self, termination, reason, depth, prefix, snap, events, chain_active,
               state_hash, prompt_name=None, choices=None, auto=False):
        if state_hash is None:
            return None
        if snap is not None and self.collect_features:
            feats, node = self.node(snap, events, depth)
            if state_hash not in self.node_info:
                self.node_info[state_hash] = node
        else:
            feats = None
        if state_hash in self.terminals:
            rec = self.terminals[state_hash]
            if termination not in rec["terminations"]:
                rec["terminations"].append(termination)
            if depth < rec["depth"]:
                rec["depth"], rec["prefix"] = depth, list(prefix)
                rec["prefix_len"], rec["prefix_sha256"] = len(prefix), prefix_sha(prefix)
            return rec
        rec = {
            "state_hash": state_hash, "termination": termination,
            "terminations": [termination], "reason": reason, "depth": depth,
            "prefix": list(prefix), "prefix_len": len(prefix),
            "prefix_sha256": prefix_sha(prefix),
            "prompt": prompt_name, "auto": auto,
            "available_actions": [c["label"] for c in choices] if choices else [],
            "features": feats,
            "time_sec": round(time.perf_counter() - self.started, 6),
        }
        if snap is not None and self.collect_snapshots:
            rec["snapshot"] = strip_raw(snap)
        self.terminals[state_hash] = rec
        return rec

    def list_terminals(self):
        return list(self.terminals.values())


def new_stats(mode, max_nodes, timeout, max_depth, order):
    keys0 = ("nodes_explored", "decisions", "fresh_sessions", "branches_generated",
             "max_depth_reached", "pruned_duplicate_states", "pruned_cycles",
             "pruned_symmetry_options", "pruned_filler_options",
             "pruned_shuffle_options", "pruned_battle_options",
             "pruned_symmetry_no_choice", "dead_ends", "turn_limit_states",
             "duel_end_states", "blocked_states", "error_states",
             "unexplored_children")
    stats = {k: 0 for k in keys0}
    stats.update({"terminations": {}, "budget": set(), "unsupported_examples": [],
                  "blocked_example": None, "order": order, "mode": mode,
                  "replay_sec": 0.0, "settle_sec": 0.0,
                  "messages_seen": 0, "responses_seen": 0, "prompts_seen": 0,
                  "max_nodes": max_nodes, "timeout": timeout, "max_depth": max_depth})
    return stats


def record_non_decision(rec, stats, st, res, depth, snap, evs, ca, h):
    if st == "dead":
        if res.get("reason") == "symmetry_pruned_no_choice":
            stats["pruned_symmetry_no_choice"] += 1
        else:
            stats["dead_ends"] += 1
            rec.record("no_legal_action", res.get("reason"), depth,
                       res.get("prefix", []), snap, evs, ca, h,
                       prompt_name=(res.get("prompt") or {}).get("name"))
    elif st in ("blocked", "error"):
        stats["blocked_states" if st == "blocked" else "error_states"] += 1
        if stats["blocked_example"] is None:
            stats["blocked_example"] = {"reason": res.get("reason"),
                                        "prefix_len": len(res.get("prefix", []))}
        reason = res.get("reason")
        if st == "blocked" and isinstance(reason, dict) and reason.get("reason") == "unsupported_message":
            if len(stats["unsupported_examples"]) < 8:
                stats["unsupported_examples"].append(reason)
        rec.record("blocked", "blocked" if st == "blocked" else "error", depth,
                   res.get("prefix", []), snap, evs, ca, h)
