"""Queue/priority graph searches with full prefix replay per expanded node."""
import time

from ..goaless_engine import drive_prefix2
from ..goaless_options import resolve_spec
from ..goaless_records import GoalessRecorder, new_stats
from ..native_duel import find_root
from ..resource_model import CardMeta
from ..replay import make_entry
from ..state_key import digest_key, state_key, rng_count, tail_ctx
from .graph_queues import QueueScheduler
from .graph_search_runtime import GraphSearchRuntime
from .graph_support import state_atoms, action_atom, add_edge
from .orders import make_order_fn


def run_graph_search(spec, cfg, root=None, corpus=None, algorithm=None,
                     diag_hook=None, goal_fn=None, order_fn=None,
                     context_order_fn=None):
    root = root or find_root()
    owns_corpus = corpus is None
    if corpus is None:
        from script_model.engine.corpus import Corpus
        corpus = Corpus(root=root)
    meta = CardMeta(str(root / "cards.cdb"))
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    if order_fn is None:
        order_fn = make_order_fn(cfg.action_order, cfg.seed)
    t0 = time.perf_counter()
    stats = new_stats(cfg.pruning_mode, cfg.node_budget, cfg.time_budget,
                      cfg.max_depth, cfg.action_order)
    stats.update({"search_algorithm": algorithm, "replay_sec": 0.0, "settle_sec": 0.0,
                  "messages_seen": 0, "responses_seen": 0, "prompts_seen": 0,
                  "decision_prompt_types": {}, "novel_feature_atoms": 0,
                  "script_fallbacks": []})
    initial = {"snap": None}
    rec = GoalessRecorder(meta, initial, cfg.collect_snapshots,
                          cfg.resource_eval != "none",
                          int(spec.get("self_player", 0)))
    visited, all_hashes, edges, frontier = {}, set(), {}, []
    seen_features, seen_actions, hook_depth = set(), set(), [0]
    dedup = cfg.effective_dedup()
    self_player = int(spec.get("self_player", 0))
    stop = [False]
    goal_hit = [None]
    runtime = GraphSearchRuntime(t0, cfg, rec, stats, all_hashes, edges,
                                 initial, hook_depth, diag_hook, goal_fn)
    _diag = runtime.diag

    def expand(node):
        prefix, depth, parent_h = node["prefix"], node["depth"], node.get("parent")
        parent_choice = node.get("parent_label")
        if stop[0]:
            return None
        if stats["nodes_explored"] >= cfg.node_budget:
            stats["budget"].add("nodes")
            if diag_hook is not None:
                diag_hook({"kind": "budget", "reason": "nodes", "depth": depth,
                           "node_index": stats["nodes_explored"]})
            return None
        if cfg.time_budget and time.perf_counter() - t0 > cfg.time_budget:
            stats["budget"].add("time")
            if diag_hook is not None:
                diag_hook({"kind": "budget", "reason": "time", "depth": depth,
                           "node_index": stats["nodes_explored"]})
            return None
        if depth > cfg.max_depth:
            stats["budget"].add("depth")
            if diag_hook is not None:
                diag_hook({"kind": "budget", "reason": "depth", "depth": depth,
                           "node_index": stats["nodes_explored"]})
            return None
        stats["fresh_sessions"] += 1
        hook_depth[0] = depth
        res = drive_prefix2(work_spec, cfg.pruning_mode, prefix, corpus=corpus,
                            root=root, keep_live=False, order_fn=order_fn,
                            stop_hook=runtime.stop_hook,
                            script_source=cfg.script_source,
                            strict_scripts=cfg.strict_scripts,
                            allow_missing_scripts=cfg.allow_missing_scripts,
                            store_history=cfg.store_history,
                            context_order_fn=context_order_fn)
        stats["nodes_explored"] += 1
        node_index = stats["nodes_explored"]
        runtime.account_res(res)
        stats["max_depth_reached"] = max(stats["max_depth_reached"], depth)
        snap = res.get("snapshot")
        if initial["snap"] is None and snap is not None:
            initial["snap"] = snap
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
                _diag("node", res, None, depth, node_index, "goal",
                      parent_h=parent_h, parent_choice=parent_choice)
                stop[0] = True
                return None
        if res["status"] != "decision":
            th = runtime.record_terminal(res, depth, snap, parent_h)
            _diag("node", res, th, depth, node_index, res["status"],
                  parent_h=parent_h, parent_choice=parent_choice)
            return ()
        stats["decisions"] += 1
        prompt, choices = res["prompt"], res["choices"]
        evs, ca = res["events"], res["chain_active"]
        meta_p = res.get("meta", {})
        stats["pruned_symmetry_options"] += meta_p.get("symmetry_pruned", 0)
        stats["pruned_filler_options"] += meta_p.get("filler_filtered", 0)
        stats["pruned_shuffle_options"] += meta_p.get("shuffle_pruned", 0)
        stats["pruned_battle_options"] += meta_p.get("battle_pruned", 0)
        h = digest_key(state_key(snap, prompt, choices, evs, ca, rng_count(evs),
                                 cfg.pruning_mode, tail=tail_ctx(res["prefix"])))
        all_hashes.add(h)
        add_edge(edges, parent_h, h)
        labels_diag = [c["label"] for c in choices]
        if h in node.get("ancestors", frozenset()):
            stats["pruned_cycles"] += 1
            _diag("pruned", res, h, depth, node_index, res["status"],
                  labels_diag, "cycle", parent_h, parent_choice)
            return ()
        prev = visited.get(h) if dedup else None
        if prev is not None and depth >= prev:
            stats["pruned_duplicate_states"] += 1
            _diag("pruned", res, h, depth, node_index, res["status"],
                  labels_diag, "duplicate", parent_h, parent_choice)
            return ()
        if dedup:
            visited[h] = min(depth, prev) if prev is not None else depth
        _diag("node", res, h, depth, node_index, res["status"], labels_diag,
              None, parent_h, parent_choice)
        labels = [c["label"] for c in choices]
        if not ca and ("to_ep" in labels or "no_chain" in labels):
            rec.record("voluntary_stop", "pass_available", depth, res["prefix"],
                       snap, evs, ca, h, prompt_name=prompt["name"], choices=choices)
        rec.note_node(h, snap, evs, depth)
        stats["branches_generated"] += len(choices)
        pname = prompt["name"]
        stats["decision_prompt_types"][pname] = stats["decision_prompt_types"].get(pname, 0) + 1
        atoms = state_atoms(snap, evs, self_player)
        new_atoms = atoms - seen_features
        seen_features.update(atoms)
        stats["novel_feature_atoms"] += len(new_atoms)
        next_anc = node.get("ancestors", frozenset()) | {h}
        children = []
        for idx, choice in enumerate(choices):
            branch = idx if depth == 0 else node.get("branch", 0)
            atom = action_atom(prompt, choice)
            is_new = atom not in seen_actions
            seen_actions.add(atom)
            children.append({
                "prefix": res["prefix"] + [make_entry(choice, prompt)],
                "depth": depth + 1, "parent": h, "ancestors": next_anc,
                "branch": branch, "index": idx,
                "parent_label": choice["label"],
                "novelty": len(new_atoms) + (1 if is_new else 0)})
        return children

    scheduler = QueueScheduler(algorithm)
    while stats["nodes_explored"] < cfg.node_budget and not stop[0]:
        if cfg.time_budget and time.perf_counter() - t0 > cfg.time_budget:
            stats["budget"].add("time")
            break
        node = scheduler.pop()
        if node is None:
            break
        children = expand(node)
        if stop[0]:
            break
        if children is None:
            break
        for child in children:
            scheduler.push(child)
    if stats["nodes_explored"] >= cfg.node_budget:
        stats["budget"].add("nodes")
    stats["elapsed_sec"] = round(time.perf_counter() - t0, 4)
    stats["budget"] = sorted(stats["budget"])
    stats["unique_states"] = len(all_hashes)
    stats["python_peak_kb"] = stats["python_retained_kb"] = 0.0
    for item in rec.list_terminals():
        for t in item["terminations"]:
            stats["terminations"][t] = stats["terminations"].get(t, 0) + 1
    meta.close()
    if owns_corpus:
        corpus.close()
    out = {"stats": stats, "terminals": rec.list_terminals(), "edges": edges,
           "node_info": rec.node_info, "frontier": frontier,
           "initial": initial["snap"], "root_hash": None,
           "all_hashes": sorted(all_hashes)}
    if goal_hit[0] is not None:
        out["goal_hit"] = goal_hit[0]
    return out
