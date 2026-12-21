"""Cached route fixtures shared across test modules."""
from functools import lru_cache

from experiments.circular_v2.diff_test import collect_trace, differential
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.solver import solve
from experiments.circular_v2.trace import trace_route


@lru_cache(maxsize=None)
def solved(goal, opp="passive", nodes=3000, timeout=30.0):
    spec = make_scenario(name=goal, opp=opp)
    res = solve(spec, goal, max_nodes=nodes, max_depth=180, timeout=timeout)
    return spec, res


@lru_cache(maxsize=None)
def traced(goal, opp="passive"):
    spec, res = solved(goal, opp)
    trace = trace_route(spec, "v2", res["solution"]["prefix"], goal=goal)
    return spec, res, trace


@lru_cache(maxsize=None)
def diff(goal, opp="passive"):
    spec, res = solved(goal, opp)
    return differential(spec, res["solution"]["prefix"])


@lru_cache(maxsize=None)
def collected(goal, opp="passive"):
    spec, res = solved(goal, opp)
    return collect_trace(spec, "v2", res["solution"]["prefix"])
