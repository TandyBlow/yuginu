"""Goal-aware exact coverage helpers built on R9 integer probability."""
from ..r9 import probability
from . import goal_model, routes as routes_lib


def coverage(routes, deck_counts):
    return probability.coverage(routes, deck_counts)


def coverage_routes_union(route_lists, deck_counts):
    seen, merged = set(), []
    for routes in route_lists:
        for r in routes:
            sig = routes_lib.route_signature(r)
            if sig in seen:
                continue
            seen.add(sig)
            merged.append(r)
    return probability.coverage(merged, deck_counts)


def coverage_for_goal(routes, goal, deck_counts, extra_codes=None):
    selected = routes_lib.routes_for_goal(routes, goal, extra_codes=extra_codes)
    return probability.coverage(selected, deck_counts), selected


def coverage_for_goals_any(routes, goals, deck_counts, extra_codes=None):
    return prob_any_goals(routes, goals, deck_counts, extra_codes)


def prob_any_goals(routes, goals, deck_counts, extra_codes=None):
    selected = []
    seen = set()
    for goal in goals:
        for r in routes_lib.routes_for_goal(routes, goal, extra_codes=extra_codes):
            sig = routes_lib.route_signature(r)
            if sig in seen:
                continue
            seen.add(sig)
            selected.append(r)
    return probability.coverage(selected, deck_counts), selected


def prob_all_goals(routes, goals, deck_counts, extra_codes=None):
    goal = goals[0]
    for g in goals[1:]:
        goal = goal_model.goal_intersection(goal, g)
    return coverage_for_goal(routes, goal, deck_counts, extra_codes=extra_codes)


def coverage_per_goal(routes, goals_by_name, deck_counts, extra_codes=None):
    out = {}
    for name, goal in goals_by_name.items():
        cov, selected = coverage_for_goal(
            routes, goal, deck_counts, extra_codes=extra_codes)
        out[name] = {"coverage": cov, "route_count": len(selected)}
    return out


def implication_violations(routes, goals_by_name, deck_counts, extra_codes=None):
    """Check P(A) <= P(B) for every structural implication A => B."""
    cov = coverage_per_goal(routes, goals_by_name, deck_counts, extra_codes)
    names = sorted(goals_by_name)
    bad = []
    for a in names:
        for b in names:
            if a == b:
                continue
            if goal_model.goal_implies(goals_by_name[a], goals_by_name[b]):
                pa = cov[a]["coverage"]["numerator"]
                pb = cov[b]["coverage"]["numerator"]
                if pa > pb:
                    bad.append({"a": a, "b": b, "pa": pa, "pb": pb})
    return bad


def composite_checks(routes, goals_by_name, deck_counts, extra_codes=None):
    """Basic probability algebra checks for selected goal pairs."""
    from itertools import combinations
    names = sorted(goals_by_name)
    cov = coverage_per_goal(routes, goals_by_name, deck_counts, extra_codes)
    out = {"violations": [], "pairs": []}
    for a, b in combinations(names, 2):
        ga, gb = goals_by_name[a], goals_by_name[b]
        and_cov, _ = prob_all_goals(routes, [ga, gb], deck_counts, extra_codes)
        or_cov, _ = prob_any_goals(routes, [ga, gb], deck_counts, extra_codes)
        pa = cov[a]["coverage"]["numerator"]
        pb = cov[b]["coverage"]["numerator"]
        if and_cov["numerator"] > min(pa, pb):
            out["violations"].append(["and_gt_min", a, b])
        if or_cov["numerator"] < max(pa, pb):
            out["violations"].append(["or_lt_max", a, b])
        if or_cov["numerator"] > pa + pb:
            out["violations"].append(["or_gt_sum", a, b])
        if goal_model.goal_implies(ga, gb) and pa > pb:
            out["violations"].append(["implies", a, b])
        if goal_model.goal_implies(gb, ga) and pb > pa:
            out["violations"].append(["implies", b, a])
        out["pairs"].append({"a": a, "b": b, "pa": pa, "pb": pb,
                             "and": and_cov["numerator"],
                             "or": or_cov["numerator"]})
    return out
