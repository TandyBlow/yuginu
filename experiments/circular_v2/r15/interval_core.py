"""Budget-limited sound interval solver L(s) <= W(s) <= U(s) for MiniDuel."""
from .ref_actions import legal_decisions
from .ref_policy import greedy_choice, priority
from .ref_state import public_view

EPS = 1e-12


def terminal_bound(state):
    if state.winner is None:
        return None
    return (1.0, 1.0, True) if state.winner == 0 else (0.0, 0.0, True)


def _action_bounds(state, outcomes, self_rule, opp_rule, budget, memo, stats):
    lo = hi = mass = 0.0
    complete = True
    for nxt, p in outcomes:
        if p <= 0:
            continue
        mass += p
        cl, cu, cc = _rec(nxt, self_rule, opp_rule, budget, memo, stats)
        lo += p * cl
        hi += p * cu
        if not cc:
            complete = False
    if mass < 1.0 - 1e-9:
        hi += 1.0 - mass
        complete = False
    return lo, hi, complete


def _rec(state, self_rule, opp_rule, budget, memo, stats):
    stats["calls"] += 1
    tb = terminal_bound(state)
    if tb is not None:
        stats["terminals"] += 1
        return tb
    cached = memo.get(state)
    if cached is not None:
        stats["memo_hits"] += 1
        return cached
    if budget[0] is not None and budget[0] <= 0:
        stats["budget_stops"] += 1
        return 0.0, 1.0, False
    actions = legal_decisions(state)
    if not actions:
        return 0.0, 1.0, False
    if budget[0] is not None:
        budget[0] -= 1
    stats["nodes"] += 1
    dm = 1 - state.active if state.phase == "respond" else state.active
    rule = self_rule if dm == 0 else opp_rule
    if rule not in ("max", "min", "greedy", "random"):
        raise ValueError("unknown interval rule " + str(rule))
    if rule == "greedy":
        view = public_view(state, dm)
        idx = greedy_choice(actions, view)
        lo, hi, cc = _action_bounds(state, actions[idx][1], self_rule,
                                    opp_rule, budget, memo, stats)
        if cc and abs(hi - lo) <= 1e-12:
            memo[state] = (lo, hi, True)
        return lo, hi, cc
    ordered = list(enumerate(actions))
    if rule in ("max", "min") and len(ordered) > 1:
        view = public_view(state, dm)
        ordered.sort(key=lambda it: (priority(it[1][0], view), it[1][0]),
                     reverse=True)
    bounds = []
    for pos, (idx, (label, outcomes)) in enumerate(ordered):
        lo, hi, cc = _action_bounds(state, outcomes, self_rule, opp_rule,
                                    budget, memo, stats)
        bounds.append((lo, hi, cc))
        if rule == "max" and lo >= 1.0 - EPS:
            memo[state] = (1.0, 1.0, True)
            return 1.0, 1.0, True
        if rule == "min" and hi <= EPS:
            memo[state] = (0.0, 0.0, True)
            return 0.0, 0.0, True
    if not bounds:
        return 0.0, 1.0, False
    if rule == "max":
        lo = max(b[0] for b in bounds)
        hi = max(b[1] for b in bounds)
        cc = all(b[2] for b in bounds) and len(bounds) == len(actions)
    elif rule == "min":
        lo = min(b[0] for b in bounds)
        hi = min(b[1] for b in bounds)
        cc = all(b[2] for b in bounds) and len(bounds) == len(actions)
    else:  # random: uniform average over actions
        lo = sum(b[0] for b in bounds) / len(bounds)
        hi = sum(b[1] for b in bounds) / len(bounds)
        cc = all(b[2] for b in bounds) and len(bounds) == len(actions)
    if cc and abs(hi - lo) <= 1e-12:
        memo[state] = (lo, hi, True)
    return lo, hi, cc


def solve_interval(state, self_rule, opp_rule, budget_nodes=None, memo=None):
    memo = memo if memo is not None else {}
    budget = [None if budget_nodes is None else int(budget_nodes)]
    stats = {"nodes": 0, "calls": 0, "terminals": 0, "memo_hits": 0,
             "budget_stops": 0}
    lo, hi, cc = _rec(state, self_rule, opp_rule, budget, memo, stats)
    return {"L": round(lo, 12), "U": round(hi, 12),
            "complete": bool(cc), "stats": stats,
            "memo_size": len(memo)}
