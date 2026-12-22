"""Collect visible-CA evidence during search settlement."""
from .card_advantage import visible_ca, is_stable, time_rank, rank_label


class CAHook:
    """state_hook for goaless_engine.drive_prefix2 / explore_goaless."""

    def __init__(self, track_unstable=False, keep_prefixes=24):
        self.track_unstable = track_unstable
        self.keep_prefixes = keep_prefixes
        self.stable_states = []
        self.unstable_states = []
        self.stable_peak = None
        self.unstable_peak = None
        self.best_by_rank = {}
        self.worst_by_rank = {}
        self.prompts_seen = 0

    def _remember(self, rank, ca, work, prompt, stable):
        item = {
            "value": ca["value"], "ca": ca, "rank": rank,
            "rank_name": rank_label(rank), "stable": stable,
            "prompt": prompt.get("name"), "prefix_len": len(work),
            "prefix": list(work) if len(work) <= 120 else None,
        }
        if stable:
            self.stable_states.append(item)
            cur = self.best_by_rank.get(rank)
            if cur is None or item["value"] > cur["value"]:
                self.best_by_rank[rank] = item
            cur = self.worst_by_rank.get(rank)
            if cur is None or item["value"] < cur["value"]:
                self.worst_by_rank[rank] = item
            if self.stable_peak is None or item["value"] > self.stable_peak["value"]:
                self.stable_peak = item
        else:
            self.unstable_states.append(item)
            if self.unstable_peak is None or item["value"] > self.unstable_peak["value"]:
                self.unstable_peak = item

    def __call__(self, session, prompt, ev, work):
        self.prompts_seen += 1
        chain = tuple(session.chain_active)
        stable = is_stable(prompt, chain)
        if not stable and not self.track_unstable:
            return
        snap = session.snapshot2()
        ca = visible_ca(snap)
        self._remember(time_rank(snap), ca, work, prompt, stable)

    def summary(self):
        by_rank = {}
        for s in self.stable_states:
            row = by_rank.setdefault(s["rank"], {"count": 0, "max": None, "min": None})
            row["count"] += 1
            row["max"] = s["value"] if row["max"] is None else max(row["max"], s["value"])
            row["min"] = s["value"] if row["min"] is None else min(row["min"], s["value"])
        return {
            "stable_count": len(self.stable_states),
            "unstable_count": len(self.unstable_states),
            "stable_peak": None if self.stable_peak is None else self.stable_peak["value"],
            "unstable_peak": None if self.unstable_peak is None else self.unstable_peak["value"],
            "stable_by_rank": by_rank,
            "best_by_rank": {str(k): v for k, v in self.best_by_rank.items()},
            "worst_by_rank": {str(k): v for k, v in self.worst_by_rank.items()},
            "prompts_seen": self.prompts_seen,
        }
