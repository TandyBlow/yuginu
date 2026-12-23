"""Reachability oracle (existential DFS) and stochastic MDP value solver."""
import time
from dataclasses import replace
from fractions import Fraction

from .vgame_actions import legal_actions
from .vgame_state import (count, freeze, goal_met, state_key, thaw, total)


class Oracle:
    """Reachability from a base state with varying hand/deck multisets.

    Semantics: existential over legal action sequences and over chance outcomes
    (favorable draw/mill order).  status is reachable / unreachable / unknown.
    """

    def __init__(self, rules, base_state, goal, max_nodes=20000,
                 time_limit=10.0):
        self.rules = rules
        self.base = base_state
        self.goal = goal
        self.max_nodes = int(max_nodes)
        self.time_limit = float(time_limit)
        self.cache = {}
        self.calls = 0

    def initial(self, hand, deck):
        return replace(self.base, hand=freeze(hand), deck=freeze(deck))

    def can_achieve(self, hand, deck, use_cache=True):
        key = (freeze(hand), freeze(deck))
        if use_cache and key in self.cache:
            return self.cache[key]
        self.calls += 1
        start = self.initial(hand, deck)
        res = self._solve(start)
        if use_cache:
            self.cache[key] = res
        return res

    def _solve(self, start):
        t0 = time.perf_counter()
        nodes = 0
        if goal_met(start, self.goal):
            return {"status": "reachable", "witness": [], "nodes": 0,
                    "exhausted": False, "elapsed_sec": 0.0}
        seen = {state_key(start)}
        stack = [(start, [])]
        exhausted = False
        while stack:
            if nodes >= self.max_nodes or \
                    time.perf_counter() - t0 >= self.time_limit:
                exhausted = True
                break
            state, path = stack.pop()
            nodes += 1
            acts = legal_actions(state, self.rules)
            for label, outcomes in acts:
                for nxt, prob in outcomes:
                    if prob <= 0:
                        continue
                    if goal_met(nxt, self.goal):
                        return {"status": "reachable",
                                "witness": path + [label], "nodes": nodes,
                                "exhausted": False,
                                "elapsed_sec": round(time.perf_counter() - t0, 5)}
                    k = state_key(nxt)
                    if k in seen:
                        continue
                    seen.add(k)
                    stack.append((nxt, path + [label]))
        status = "unknown" if exhausted else "unreachable"
        return {"status": status, "witness": None, "nodes": nodes,
                "exhausted": exhausted,
                "elapsed_sec": round(time.perf_counter() - t0, 5)}


class MDP:
    """Exact optimal reachability probability over hidden deck order.

    State contains only visible zones and remaining multiset (no order),
    so the policy cannot peek at future draws.  Chance outcomes are weighted
    using exact Fractions by default.
    """

    def __init__(self, rules, goal, max_depth=24):
        self.rules = rules
        self.goal = goal
        self.max_depth = int(max_depth)
        self.cache = {}
        self.calls = 0

    def value(self, state, depth=0):
        if goal_met(state, self.goal):
            return Fraction(1)
        if depth >= self.max_depth:
            return Fraction(0)
        key = (state_key(state), depth)
        if key in self.cache:
            return self.cache[key]
        self.calls += 1
        acts = legal_actions(state, self.rules)
        if not acts:
            self.cache[key] = Fraction(0)
            return Fraction(0)
        best = Fraction(0)
        for _label, outcomes in acts:
            exp = Fraction(0)
            for nxt, p in outcomes:
                exp += p * self.value(nxt, depth + 1)
            if exp > best:
                best = exp
        self.cache[key] = best
        return best
