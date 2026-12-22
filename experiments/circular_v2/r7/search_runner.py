"""Run existing search algorithms with R7 diagnostic and goal hooks."""
import time

from ..goaless_search import explore_goaless
from ..goaless_engine import drive_prefix2
from ..goaless_options import resolve_spec
from ..native_duel import find_root
from ..r4.config import SearchConfig
from ..r4.graph_search import run_graph_search
from ..r4.orders import make_order_fn
from ..replay import make_entry
from pathlib import Path


def cfg_with(cfg, **kw):
    base = {k: getattr(cfg, k) for k in (
        "script_source", "pruning_mode", "action_order", "node_budget",
        "time_budget", "turn_limit", "workers", "seed", "max_depth",
        "strict_scripts", "allow_missing_scripts", "store_history",
        "collect_snapshots", "resource_eval", "dedup_states")}
    base.update(kw)
    return SearchConfig(**base)


def _dfs(spec, cfg, root, corpus, order_fn=None, diag_hook=None,
         goal_fn=None, measure_memory=False, context_order_fn=None):
    return explore_goaless(
        spec, mode=cfg.pruning_mode, max_nodes=cfg.node_budget,
        timeout=cfg.time_budget, max_depth=cfg.max_depth,
        order=cfg.action_order, root=root, corpus=corpus,
        collect_snapshots=cfg.collect_snapshots,
        measure_memory=measure_memory,
        dedup_states=cfg.effective_dedup(),
        symmetry_prune=cfg.symmetry_prune(), order_fn=order_fn,
        script_source=cfg.script_source, strict_scripts=cfg.strict_scripts,
        allow_missing_scripts=cfg.allow_missing_scripts,
        store_history=cfg.store_history,
        collect_features=cfg.resource_eval != "none",
        diag_hook=diag_hook, goal_fn=goal_fn,
        context_order_fn=context_order_fn)


def _graph(spec, cfg, root, corpus, algorithm, order_fn=None, diag_hook=None,
           goal_fn=None, context_order_fn=None):
    return run_graph_search(spec, cfg, root=root, corpus=corpus,
                            algorithm=algorithm, diag_hook=diag_hook,
                            goal_fn=goal_fn, order_fn=order_fn,
                            context_order_fn=context_order_fn)


def _offset_hook(recorder, offset, component):
    if recorder is None:
        return None

    def hook(ev):
        e = dict(ev)
        if isinstance(e.get("node_index"), int):
            e["node_index"] = e["node_index"] + offset
        e["component"] = component
        recorder.hook(e)
    return hook


def _fair_branch(spec, cfg, root, corpus, node_budget, time_budget,
                 recorder=None, offset=0, goal_fn=None):
    work_spec = resolve_spec(spec, cfg.pruning_mode, cfg.symmetry_prune())
    res = drive_prefix2(work_spec, cfg.pruning_mode, [], root=root, corpus=corpus,
                        script_source=cfg.script_source,
                        strict_scripts=cfg.strict_scripts,
                        allow_missing_scripts=cfg.allow_missing_scripts)
    if res["status"] != "decision":
        raw = _dfs(spec, cfg_with(cfg, node_budget=node_budget,
                                  time_budget=time_budget), root, corpus,
                   diag_hook=_offset_hook(recorder, offset, "branch"),
                   goal_fn=goal_fn)
        return raw
    prompt, choices = res["prompt"], res["choices"]
    base_prefix = res["prefix"]
    initial = res["snapshot"]
    n = len(choices)
    base, rem = divmod(node_budget, max(1, n))
    terminals, total_nodes, goal = [], 0, None
    t0 = time.perf_counter()
    orders = ("default", "reverse", "label")
    for i, choice in enumerate(choices):
        share = base + (1 if i < rem else 0)
        if share <= 0:
            continue
        t_left = max(0.1, (time_budget or 30.0) / max(1, n))
        order_fn = make_order_fn(orders[i % len(orders)], cfg.seed + i)
        part = explore_goaless(
            spec, mode=cfg.pruning_mode, max_nodes=share, timeout=t_left,
            max_depth=cfg.max_depth, root=root, corpus=corpus,
            collect_snapshots=True, measure_memory=False,
            dedup_states=cfg.effective_dedup(),
            symmetry_prune=cfg.symmetry_prune(),
            start_prefix=base_prefix + [make_entry(choice, prompt)],
            initial_snap=initial, order_fn=order_fn,
            script_source=cfg.script_source,
            strict_scripts=cfg.strict_scripts,
            allow_missing_scripts=cfg.allow_missing_scripts,
            collect_features=True,
            diag_hook=_offset_hook(recorder, offset + total_nodes,
                                   f"branch_{i}"),
            goal_fn=goal_fn)
        total_nodes += part["stats"].get("nodes_explored", 0)
        terminals.extend(part.get("terminals", ()))
        if part.get("goal_hit") and goal is None:
            goal = part["goal_hit"]
            break
    stats = {"nodes_explored": total_nodes, "decisions": 0,
             "budget": sorted(set()), "elapsed_sec": round(time.perf_counter() - t0, 4)}
    out = {"stats": stats, "terminals": terminals, "initial": initial}
    if goal is not None:
        out["goal_hit"] = goal
    return out


def run_diag_search(spec, cfg, algorithm="dfs", root=None, corpus=None,
                    order_fn=None, recorder=None, goal_fn=None,
                    measure_memory=False, context_order_fn=None):
    root = Path(root) if root else find_root()
    t0 = time.perf_counter()
    if algorithm == "dfs":
        raw = _dfs(spec, cfg, root, corpus, order_fn=order_fn,
                   diag_hook=recorder.hook if recorder else None,
                   goal_fn=goal_fn, measure_memory=measure_memory,
                   context_order_fn=context_order_fn)
        return {"algorithm": algorithm, "result": raw,
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    if algorithm in ("bfs", "fair", "novelty"):
        raw = _graph(spec, cfg, root, corpus, algorithm, order_fn=order_fn,
                     diag_hook=recorder.hook if recorder else None,
                     goal_fn=goal_fn, context_order_fn=context_order_fn)
        return {"algorithm": algorithm, "result": raw,
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    if algorithm == "hybrid":
        parts = (("dfs", 0.6), ("branch", 0.2), ("novelty", 0.2))
        offset, terminals, components, total_nodes, goal = 0, [], [], 0, None
        for kind, frac in parts:
            nodes = max(1, int(cfg.node_budget * frac))
            tb = (cfg.time_budget * frac) if cfg.time_budget else None
            sub = cfg_with(cfg, node_budget=nodes, time_budget=tb)
            if kind == "dfs":
                part = _dfs(spec, sub, root, corpus, order_fn=order_fn,
                            diag_hook=_offset_hook(recorder, offset, kind),
                            goal_fn=goal_fn,
                            context_order_fn=context_order_fn)
            elif kind == "branch":
                part = _fair_branch(spec, sub, root, corpus, nodes,
                                    tb or 30.0, recorder, offset, goal_fn)
            else:
                part = _graph(spec, sub, root, corpus, "novelty",
                              order_fn=order_fn,
                              diag_hook=_offset_hook(recorder, offset, kind),
                              goal_fn=goal_fn,
                              context_order_fn=context_order_fn)
            n = part.get("stats", {}).get("nodes_explored", 0)
            components.append({"kind": kind, "nodes": n,
                               "elapsed_sec": part.get("stats", {}).get("elapsed_sec")})
            total_nodes += n
            offset += n
            terminals.extend(part.get("terminals", ()))
            if part.get("goal_hit") and goal is None:
                goal = part["goal_hit"]
                break
        raw = {"stats": {"nodes_explored": total_nodes,
                         "elapsed_sec": round(time.perf_counter() - t0, 4),
                         "budget": ["hybrid"], "terminals": {}},
               "terminals": terminals, "components": components}
        if goal is not None:
            raw["goal_hit"] = goal
        return {"algorithm": algorithm, "result": raw,
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    raise ValueError(f"unknown algorithm: {algorithm}")
