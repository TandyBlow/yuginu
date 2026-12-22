"""Goal-less exhaustive or budgeted expansion search."""
import time
import tracemalloc
from pathlib import Path

from script_model.engine.corpus import Corpus
from .native_duel import find_root
from .replay import make_entry
from .goaless_engine import drive_prefix2
from .goaless_options import (DIRECTION_KEYS, NODE_FEATURE_KEYS, resolve_spec,
                              make_order_fn)
from .goaless_hooks import (add_edge as _add_edge, budget_stop, check_goal,
                            make_diag_hook, make_stop_hook,
                            record_terminal_state)
from .goaless_records import GoalessRecorder, prefix_sha, new_stats
from .goaless_result import close_and_result
from .state_key import state_key, board_key, digest_key, rng_count, tail_ctx
from .resource_model import CardMeta

__all__ = ["DIRECTION_KEYS", "NODE_FEATURE_KEYS", "make_order_fn",
           "explore_goaless"]


def explore_goaless(spec, mode="optimized", max_nodes=2000, timeout=120.0,
                    max_depth=200, order="default", root=None, corpus=None,
                    collect_snapshots=True, measure_memory=True, dedup_states=None,
                    symmetry_prune=None, start_prefix=None, initial_snap=None,
                    order_fn=None, state_hook=None, script_source=None,
                    strict_scripts=False, collect_features=True,
                    allow_missing_scripts=True, store_history=True,
                    diag_hook=None, goal_fn=None, context_order_fn=None):
    root = root or find_root()
    owns_corpus = corpus is None
    corpus = corpus or Corpus(root=root)
    meta = CardMeta(str(Path(root) / "cards.cdb"))
    work_spec = resolve_spec(spec, mode, symmetry_prune)
    if dedup_states is None:
        dedup_states = mode != "conservative"
    order_fn = order_fn or make_order_fn(order)
    t0 = time.perf_counter()
    if measure_memory:
        tracemalloc.start()
    stats = new_stats(mode, max_nodes, timeout, max_depth, order)
    initial = {"snap": initial_snap}
    rec = GoalessRecorder(meta, initial, collect_snapshots, collect_features,
                          int(spec.get("self_player", 0)))
    edges, visited, frontier, all_hashes = {}, {}, [], set()
    hook_depth = [0]
    stop = [False]
    goal_hit = [None]

    _diag = make_diag_hook(diag_hook, t0, goal_fn)
    _stop_hook = make_stop_hook(initial, all_hashes, rec, hook_depth, mode)

    def explore(prefix, depth, ancestors, live=None, pending=None,
                parent_h=None, parent_choice=None):
        if stop[0]:
            if live is not None:
                live[0].close()
            return None
        if budget_stop(stats, max_nodes, timeout, max_depth, t0, depth,
                       diag_hook):
            if live is not None:
                live[0].close()
            return None
        if live is None:
            stats["fresh_sessions"] += 1
        hook_depth[0] = depth
        res = drive_prefix2(work_spec, mode, prefix, corpus=corpus, root=root,
                            live=live, pending_choice=pending, keep_live=True,
                            order_fn=order_fn, stop_hook=_stop_hook,
                            state_hook=state_hook, script_source=script_source,
                            strict_scripts=strict_scripts,
                            allow_missing_scripts=allow_missing_scripts,
                            store_history=store_history,
                            context_order_fn=context_order_fn)
        stats["nodes_explored"] += 1
        node_index = stats["nodes_explored"]
        stats["replay_sec"] = round(stats.get("replay_sec", 0.0) + res.get("replay_sec", 0.0), 6)
        stats["settle_sec"] = round(stats.get("settle_sec", 0.0) + res.get("settle_sec", 0.0), 6)
        for key, src in (("messages_seen", "delta_messages"),
                         ("responses_seen", "delta_responses"),
                         ("prompts_seen", "delta_prompts")):
            stats[key] = stats.get(key, 0) + res.get(src, 0)
        if res.get("fallback_scripts"):
            stats["script_fallbacks"] = sorted(
                set(stats.get("script_fallbacks", ())) | set(res["fallback_scripts"]))
        stats["max_depth_reached"] = max(stats["max_depth_reached"], depth)
        if initial["snap"] is None and res.get("snapshot") is not None and depth == 0:
            initial["snap"] = res["snapshot"]
        st = res["status"]
        if check_goal(goal_fn, res, res.get("snapshot"), goal_hit, stop, _diag,
                      node_index, depth, parent_h, parent_choice, t0):
            return None
        if st == "decision":
            stats["decisions"] += 1
            snap, prompt, choices = res["snapshot"], res["prompt"], res["choices"]
            evs, ca = res["events"], res["chain_active"]
            meta_p = res.get("meta", {})
            stats["pruned_symmetry_options"] += meta_p.get("symmetry_pruned", 0)
            stats["pruned_filler_options"] += meta_p.get("filler_filtered", 0)
            stats["pruned_shuffle_options"] += meta_p.get("shuffle_pruned", 0)
            stats["pruned_battle_options"] += meta_p.get("battle_pruned", 0)
            rng = rng_count(evs)
            h = digest_key(state_key(snap, prompt, choices, evs, ca, rng, mode,
                                     tail=tail_ctx(res["prefix"])))
            all_hashes.add(h)
            live_pair = res.get("_live")
            labels_diag = [c["label"] for c in choices]
            if h in ancestors:
                stats["pruned_cycles"] += 1
                _diag("pruned", res, h, depth, node_index, st, labels_diag,
                      "cycle", parent_h, parent_choice)
                if live_pair is not None:
                    live_pair[0].close()
                return h
            prev = visited.get(h) if dedup_states else None
            if prev is not None and depth >= prev:
                stats["pruned_duplicate_states"] += 1
                _diag("pruned", res, h, depth, node_index, st, labels_diag,
                      "duplicate", parent_h, parent_choice)
                if live_pair is not None:
                    live_pair[0].close()
                return h
            _diag("node", res, h, depth, node_index, st, labels_diag,
                  None, parent_h, parent_choice)
            if dedup_states:
                visited[h] = min(depth, prev) if prev is not None else depth
            labels = [c["label"] for c in choices]
            if not ca and ("to_ep" in labels or "no_chain" in labels):
                rec.record("voluntary_stop", "pass_available", depth, res["prefix"],
                           snap, evs, ca, h, prompt_name=prompt["name"], choices=choices)
            rec.note_node(h, snap, evs, depth)
            stats["branches_generated"] += len(choices)
            next_anc = ancestors | {h}
            consumed = False
            for idx, choice in enumerate(choices):
                if stats["nodes_explored"] >= max_nodes:
                    stats["budget"].add("nodes")
                    stats["unexplored_children"] += len(choices) - idx
                    break
                if timeout and time.perf_counter() - t0 > timeout:
                    stats["budget"].add("time")
                    stats["unexplored_children"] += len(choices) - idx
                    break
                child_prefix = res["prefix"] + [make_entry(choice, prompt)]
                if idx == 0 and live_pair is not None:
                    consumed = True
                    child_h = explore(child_prefix, depth + 1, next_anc,
                                      live=live_pair, pending=choice,
                                      parent_h=h, parent_choice=choice["label"])
                else:
                    child_h = explore(child_prefix, depth + 1, next_anc,
                                      parent_h=h, parent_choice=choice["label"])
                _add_edge(edges, h, child_h)
                if stop[0]:
                    break
                if child_h is None:
                    frontier.append({"parent_state": h, "prefix": child_prefix})
            if live_pair is not None and not consumed:
                live_pair[0].close()
            return h
        snap = res.get("snapshot")
        evs = res.get("events", ())
        ca = res.get("chain_active", ())
        if snap is not None:
            h = digest_key(board_key(snap, evs, ca, rng_count(evs), mode))
        else:
            h = digest_key(("prefix", prefix_sha(res.get("prefix", []))))
        all_hashes.add(h)
        if stop[0]:
            return h
        _diag("node", res, h, depth, node_index, st,
              parent_h=parent_h, parent_choice=parent_choice)
        record_terminal_state(rec, stats, res, depth, snap, evs, ca, h)
        return h

    root_h = explore(list(start_prefix or []), 0, frozenset())
    elapsed = time.perf_counter() - t0
    if measure_memory:
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    else:
        cur, peak = 0, 0
    stats["elapsed_sec"] = round(elapsed, 4)
    stats["budget"] = sorted(stats["budget"])
    stats["python_peak_kb"] = round(peak / 1024.0, 1)
    stats["python_retained_kb"] = round(cur / 1024.0, 1)
    stats["unique_states"] = len(all_hashes)
    return close_and_result(stats, rec, edges, frontier, initial, root_h,
                            all_hashes, goal_hit, meta, corpus, owns_corpus)
