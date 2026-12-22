"""Heuristics for R8 abstract planning: goal count, HAdd, HMax (relaxed)."""
import heapq
from collections import Counter

from .heuristic_ops import (FACT_LOCS, _short, build_relaxed_ops,
                            goal_fact_items, present_facts)

INF = 10 ** 9


def _goal_remaining_count(state, items):
    avail = {
        "field": Counter(int(v["code"]) for v in state["field"].values()),
        "szone": Counter(int(v["code"]) for v in state["szone"].values()),
        "hand": Counter(state["hand"]),
    }
    need = Counter(items)
    rem = 0
    for (loc, code), n in need.items():
        rem += max(0, n - avail.get(loc, Counter()).get(code, 0))
    return rem


class GoalCountHeuristic:
    name = "goal_count"

    def __init__(self, facts, goals, spec=None):
        self.items = goal_fact_items(goals)

    def __call__(self, state):
        return float(_goal_remaining_count(state, self.items))

    def info(self):
        return {"name": self.name}


class RelaxedHeuristic:
    """Delete-relaxed forward heuristic over generic card operators.

    HMax = 1 + max(pre) per operator; HAdd = 1 + sum(pre).  Both are
    empirical relaxed-planning estimates, not proven lower bounds.
    """

    def __init__(self, facts, goals, spec=None, mode="h_add"):
        self.mode = mode
        self.name = mode
        self.items = goal_fact_items(goals)
        ops = build_relaxed_ops(facts, spec)
        all_facts = set(self.items)
        for pre, eff in ops:
            all_facts.update(pre)
            all_facts.add(eff)
        self.fid = {f: i for i, f in enumerate(sorted(all_facts))}
        self.n = len(self.fid)
        self.ops = []
        self.rev = [[] for _ in range(self.n)]
        for pre, eff in ops:
            self.ops.append((tuple(self.fid[p] for p in pre), self.fid[eff]))
        for oi, (pre, _eff) in enumerate(self.ops):
            for p in pre:
                self.rev[p].append(oi)
        self.goal_ids = [self.fid[g] for g in self.items]
        self.count_h = GoalCountHeuristic(facts, goals, spec)

    def __call__(self, state):
        if not self.goal_ids:
            return 0.0
        dist = [INF] * self.n
        heap = []
        for key in present_facts(state):
            fid = self.fid.get(key)
            if fid is not None and dist[fid] > 0:
                dist[fid] = 0
                heapq.heappush(heap, (0, fid))
        remaining = [len(pre) for pre, _eff in self.ops]
        acc = [0] * len(self.ops)
        best = [0] * len(self.ops)
        done = [False] * self.n
        while heap:
            d, f = heapq.heappop(heap)
            if done[f] or d > dist[f]:
                continue
            done[f] = True
            for oi in self.rev[f]:
                if remaining[oi] <= 0:
                    continue
                remaining[oi] -= 1
                if self.mode == "h_max":
                    if d > best[oi]:
                        best[oi] = d
                else:
                    acc[oi] += d
                if remaining[oi] == 0:
                    c = 1 + (best[oi] if self.mode == "h_max" else acc[oi])
                    eff = self.ops[oi][1]
                    if c < dist[eff]:
                        dist[eff] = c
                        heapq.heappush(heap, (c, eff))
        vals = []
        for gid in self.goal_ids:
            vals.append(dist[gid] if dist[gid] < INF else
                        (1000.0 + self.count_h(state)))
        if self.mode == "h_max":
            return float(max(vals))
        return float(sum(vals))

    def info(self):
        return {"name": self.name, "facts": self.n, "ops": len(self.ops)}


def build_heuristic(name, facts, goals, spec=None):
    if name == "goal_count":
        return GoalCountHeuristic(facts, goals, spec)
    if name in ("h_add", "h_max"):
        return RelaxedHeuristic(facts, goals, spec, mode=name)
    raise ValueError(f"unknown heuristic: {name}")
