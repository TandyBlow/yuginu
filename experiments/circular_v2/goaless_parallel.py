"""Multiprocessing helpers for goal-less search experiments."""
import multiprocessing
import time

from script_model.engine.corpus import Corpus
from .native_duel import find_root
from .goaless_engine import drive_prefix2
from .goaless_search import explore_goaless
from .replay import make_entry
from .goaless_options import resolve_spec


def worker_explore(payload):
    """Run one independent explore_goaless job in a fresh process."""
    spec, kwargs = payload
    return explore_goaless(spec, **kwargs)


def run_jobs(jobs, workers=None):
    """Run independent (spec, kwargs) searches; results in input order."""
    if workers is None:
        workers = max(1, min(len(jobs), (multiprocessing.cpu_count() or 1) - 1))
    if workers <= 1 or len(jobs) <= 1:
        return [worker_explore(j) for j in jobs]
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=workers) as pool:
        return pool.map(worker_explore, jobs, chunksize=1)


def _merge_stats(parts, elapsed, workers):
    keys_sum = ("nodes_explored", "decisions", "fresh_sessions", "branches_generated",
                "pruned_duplicate_states", "pruned_cycles", "pruned_symmetry_options",
                "pruned_filler_options", "pruned_shuffle_options",
                "pruned_battle_options", "pruned_symmetry_no_choice", "dead_ends",
                "turn_limit_states", "duel_end_states", "blocked_states",
                "error_states", "unexplored_children", "unique_states")
    merged = {k: sum(p["stats"].get(k, 0) for p in parts) for k in keys_sum}
    merged["max_depth_reached"] = max((p["stats"]["max_depth_reached"] for p in parts), default=0)
    merged["elapsed_sec"] = round(elapsed, 4)
    merged["worker_elapsed_sum"] = round(sum(p["stats"]["elapsed_sec"] for p in parts), 4)
    merged["workers"] = workers
    merged["tasks"] = len(parts)
    merged["python_peak_kb"] = round(sum(p["stats"]["python_peak_kb"] for p in parts), 1)
    budget = set()
    for p in parts:
        budget.update(p["stats"]["budget"])
    merged["budget"] = sorted(budget)
    merged["terminations"] = {}
    for p in parts:
        for k, v in p["stats"]["terminations"].items():
            merged["terminations"][k] = merged["terminations"].get(k, 0) + v
    merged["unsupported_examples"] = []
    for p in parts:
        merged["unsupported_examples"].extend(p["stats"].get("unsupported_examples", []))
    merged["blocked_example"] = next((p["stats"].get("blocked_example") for p in parts
                                      if p["stats"].get("blocked_example")), None)
    merged["per_worker_nodes"] = [p["stats"]["nodes_explored"] for p in parts]
    return merged


def _split_prefixes(work_spec, mode, root_res, root, split_depth=3, max_tasks=48):
    corpus = Corpus(root=root)
    try:
        nodes = [([], root_res)]
        for _ in range(split_depth):
            nxt = []
            for prefix, res0 in nodes:
                if res0["status"] != "decision":
                    nxt.append((prefix, res0))
                    continue
                for ch in res0["choices"]:
                    pre = res0["prefix"] + [make_entry(ch, res0["prompt"])]
                    r = drive_prefix2(work_spec, mode, pre, corpus=corpus, root=root,
                                      keep_live=False)
                    nxt.append((pre, r))
            if len(nxt) > max_tasks:
                return nodes
            nodes = nxt
        return nodes
    finally:
        corpus.close()


def parallel_explore(spec, total_nodes=800, timeout=120.0, workers=None,
                     mode="optimized", order="default"):
    """Partition decision prefixes at depth 2, run subtrees in parallel, merge."""
    workers = workers or max(1, (multiprocessing.cpu_count() or 1) - 1)
    root = find_root()
    work_spec = resolve_spec(spec, mode)
    t0 = time.perf_counter()
    root_res = drive_prefix2(work_spec, mode, [], root=root, keep_live=False)
    if root_res["status"] != "decision":
        serial = explore_goaless(spec, mode=mode, max_nodes=total_nodes,
                                 timeout=timeout, order=order, root=root,
                                 measure_memory=False, collect_snapshots=True)
        return {"merged": serial, "root_choices": 0, "tasks": 1}
    initial_snap = root_res["snapshot"]
    choices = root_res["choices"]
    tasks = _split_prefixes(work_spec, mode, root_res, root)
    per = max(1, total_nodes // max(1, workers))
    jobs = []
    for pre, _ in tasks:
        jobs.append((dict(spec), {
            "mode": mode, "max_nodes": per, "timeout": timeout, "order": order,
            "collect_snapshots": True, "measure_memory": False,
            "start_prefix": pre, "initial_snap": initial_snap,
            "symmetry_prune": work_spec.get("symmetry_prune"),
        }))
    parts = run_jobs(jobs, workers=min(workers, len(jobs)))
    elapsed = time.perf_counter() - t0
    terminals, edges, node_info, hashes = {}, {}, {}, set()
    for p in parts:
        for t in p["terminals"]:
            h = t["state_hash"]
            cur = terminals.get(h)
            if cur is None:
                terminals[h] = t
            else:
                for tt in t["terminations"]:
                    if tt not in cur["terminations"]:
                        cur["terminations"].append(tt)
                if t["prefix_len"] < cur["prefix_len"]:
                    cur["prefix"] = t["prefix"]
                    cur["prefix_len"] = t["prefix_len"]
                    cur["depth"] = t["depth"]
        for k, v in p["node_info"].items():
            node_info.setdefault(k, v)
        for k, vs in p["edges"].items():
            edges.setdefault(k, set()).update(vs)
        hashes.update(p["all_hashes"])
    merged = _merge_stats(parts, elapsed, min(workers, len(parts)))
    merged_result = {
        "stats": merged, "terminals": list(terminals.values()), "edges": edges,
        "node_info": node_info, "frontier": [], "initial": initial_snap,
        "root_hash": root_res.get("root_hash"), "all_hashes": sorted(hashes),
        "root_decision_choices": [c["label"] for c in choices],
    }
    return {"merged": merged_result, "root_choices": len(choices),
            "tasks": len(tasks)}
