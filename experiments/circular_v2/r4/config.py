"""Separated search configuration: script source, pruning, algorithm, order."""
from dataclasses import dataclass, replace

SCRIPT_SOURCES = ("lua", "v2")
PRUNING_MODES = ("conservative", "optimized", "approximate")
ALGORITHMS = ("dfs", "bfs", "fair", "novelty")
ACTION_ORDERS = ("default", "natural", "label", "reverse", "seeded_random", "rotate")
RESOURCE_MODES = ("none", "light", "full")


@dataclass(frozen=True)
class SearchConfig:
    script_source: str = "lua"
    search_algorithm: str = "dfs"
    pruning_mode: str = "optimized"
    action_order: str = "default"
    node_budget: int = 1500
    time_budget: float | None = None
    turn_limit: int = 2
    workers: int = 1
    seed: int = 7
    max_depth: int = 200
    strict_scripts: bool = True
    allow_missing_scripts: bool = True
    store_history: bool = False
    collect_snapshots: bool = True
    resource_eval: str = "none"
    dedup_states: bool | None = None

    def __post_init__(self):
        checks = (
            ("script_source", SCRIPT_SOURCES),
            ("search_algorithm", ALGORITHMS),
            ("pruning_mode", PRUNING_MODES),
            ("action_order", ACTION_ORDERS),
            ("resource_eval", RESOURCE_MODES),
        )
        for field, allowed in checks:
            value = getattr(self, field)
            if value not in allowed:
                raise ValueError(f"{field}={value!r} not in {allowed}")
        if self.node_budget < 0:
            raise ValueError("node_budget must be >= 0")
        if self.time_budget is not None and self.time_budget < 0:
            raise ValueError("time_budget must be >= 0")
        if self.workers < 1:
            raise ValueError("workers must be >= 1")

    def with_overrides(self, **kwargs):
        return replace(self, **kwargs)

    def as_dict(self):
        return {
            "script_source": self.script_source,
            "search_algorithm": self.search_algorithm,
            "pruning_mode": self.pruning_mode,
            "action_order": self.action_order,
            "node_budget": self.node_budget,
            "time_budget": self.time_budget,
            "turn_limit": self.turn_limit,
            "workers": self.workers,
            "seed": self.seed,
            "max_depth": self.max_depth,
            "strict_scripts": self.strict_scripts,
            "allow_missing_scripts": self.allow_missing_scripts,
            "store_history": self.store_history,
            "collect_snapshots": self.collect_snapshots,
            "resource_eval": self.resource_eval,
            "dedup_states": self.dedup_states,
        }

    def symmetry_prune(self):
        if self.pruning_mode == "conservative":
            return False
        if self.pruning_mode == "approximate":
            return {"unselect": True, "position": True, "place": True}
        return {"unselect": True, "position": False, "place": False}

    def effective_dedup(self):
        if self.dedup_states is not None:
            return self.dedup_states
        return self.pruning_mode != "conservative"
