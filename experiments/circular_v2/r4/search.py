"""Search dispatcher and result normalization for SearchConfig."""
from ..goaless_search import explore_goaless
from ..native_duel import find_root
from ..r3.ca_hook import CAHook
from .coverage import summarize_terminals
from .orders import make_order_fn


def _summarize(raw, cfg):
    stats = raw["stats"]
    hook = raw.get("_hook")
    summary = {
        "config": cfg.as_dict(),
        "stats": stats,
        "coverage": summarize_terminals(raw.get("terminals", ()), stats),
        "initial_present": raw.get("initial") is not None,
        "root_hash": raw.get("root_hash"),
    }
    if hook is not None:
        summary["ca"] = hook.summary()
    return summary


def run_search(spec, cfg, root=None, corpus=None, order_fn=None):
    root = root or find_root()
    hook = CAHook(track_unstable=False) if cfg.resource_eval == "full" else None
    if cfg.search_algorithm == "dfs":
        if order_fn is None:
            order_fn = make_order_fn(cfg.action_order, cfg.seed)
        raw = explore_goaless(
            spec, mode=cfg.pruning_mode, max_nodes=cfg.node_budget,
            timeout=cfg.time_budget, max_depth=cfg.max_depth,
            order=cfg.action_order, root=root, corpus=corpus,
            collect_snapshots=cfg.collect_snapshots, measure_memory=False,
            dedup_states=cfg.effective_dedup(),
            symmetry_prune=cfg.symmetry_prune(), order_fn=order_fn,
            state_hook=hook, script_source=cfg.script_source,
            strict_scripts=cfg.strict_scripts,
            allow_missing_scripts=cfg.allow_missing_scripts,
            store_history=cfg.store_history,
            collect_features=cfg.resource_eval != "none")
    else:
        from .graph_search import run_graph_search
        raw = run_graph_search(spec, cfg, root=root, corpus=corpus,
                               algorithm=cfg.search_algorithm)
    raw["_hook"] = hook
    summary = _summarize(raw, cfg)
    if hook is not None:
        summary["ca"] = hook.summary()
    raw.pop("_hook", None)
    return {"result": raw, "summary": summary, "hook": hook}
