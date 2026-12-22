"""Shared SearchConfig factory for real-deck R5 experiments."""
from ..r4.config import SearchConfig


def make_cfg(node_budget=60, time_budget=15.0, **kw):
    base = dict(
        script_source="lua", search_algorithm="dfs", pruning_mode="optimized",
        action_order="default", node_budget=node_budget, time_budget=time_budget,
        turn_limit=2, workers=1, seed=7, max_depth=200, strict_scripts=False,
        allow_missing_scripts=True, store_history=False, collect_snapshots=True,
        resource_eval="light", dedup_states=None,
    )
    base.update(kw)
    return SearchConfig(**base)
