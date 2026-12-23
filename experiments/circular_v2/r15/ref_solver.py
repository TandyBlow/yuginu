"""Exact DP and opening-hand evaluation for the R15 extended MiniDuel."""
import time

from .ref_actions import legal_decisions
from .ref_policy import greedy_choice
from .ref_state import opening_states, public_view

OUTCOME_KEYS = ("p_self_win", "p_opp_win", "p_draw", "p_unresolved",
                "p_target_resolved")


def terminal_vec(state):
    if state.winner is None:
        return None
    idx = {0: 0, 1: 1, 2: 2, 3: 3}[state.winner]
    v = [0.0] * 5
    v[idx] = 1.0
    v[4] = 1.0 if state.resolved else 0.0
    return tuple(v)


def _unresolved_vec(state):
    return (0.0, 0.0, 0.0, 1.0, 1.0 if state.resolved else 0.0)


def _add_scaled(acc, vec, p):
    return tuple(acc[i] + vec[i] * p for i in range(5))


def _pick(action_vecs, rule, dm):
    if rule == "random":
        n = len(action_vecs)
        return tuple(sum(av[1][i] for av in action_vecs) / n
                     for i in range(5))
    if rule == "greedy":
        return None  # handled by caller
    if rule == "optimal":
        if dm == 0:
            key = lambda av: (av[1][0], av[1][2], -av[1][1])
        else:
            key = lambda av: (av[1][1], av[1][2], -av[1][0])
        return max(action_vecs, key=key)[1]
    if rule == "minimax":
        if dm == 0:
            key = lambda av: (av[1][0], av[1][2], -av[1][1])
            return max(action_vecs, key=key)[1]
        key = lambda av: (-av[1][0], av[1][1], av[1][2])
        return max(action_vecs, key=key)[1]
    raise ValueError("unknown policy " + str(rule))


def solve_vec(state, self_policy, opp_policy, memo):
    v = terminal_vec(state)
    if v is not None:
        return v
    key = state
    cached = memo.get(key)
    if cached is not None:
        return cached
    actions = legal_decisions(state)
    if not actions:
        out = _unresolved_vec(state)
        memo[key] = out
        return out
    dm = 1 - state.active if state.phase == "respond" else state.active
    rule = self_policy if dm == 0 else opp_policy
    action_vecs = []
    for action, outcomes in actions:
        acc = (0.0, 0.0, 0.0, 0.0, 0.0)
        if not outcomes:
            acc = _unresolved_vec(state)
        for nxt, p in outcomes:
            if p <= 0:
                continue
            acc = _add_scaled(acc, solve_vec(nxt, self_policy, opp_policy,
                                             memo), p)
        action_vecs.append((action, acc))
    if rule == "greedy":
        view = public_view(state, dm)
        idx = greedy_choice(actions, view)
        result = action_vecs[idx][1]
    else:
        result = _pick(action_vecs, rule, dm)
    memo[key] = result
    return result


def evaluate_opening(deck0, deck1, *, hand_size=3, hand1_size=None,
                     horizon=4, lp=4000, active=0, self_policy="greedy",
                     opp_policy="random", memo=None):
    t0 = time.perf_counter()
    memo = memo if memo is not None else {}
    totals = (0.0, 0.0, 0.0, 0.0, 0.0)
    weight_sum = 0.0
    n_states = 0
    for st, prob in opening_states(deck0, deck1, hand_size=hand_size,
                                   hand1_size=hand1_size, horizon=horizon,
                                   lp=lp, active=active):
        n_states += 1
        weight_sum += prob
        v = solve_vec(st, self_policy, opp_policy, memo)
        totals = _add_scaled(totals, v, prob)
    out = {OUTCOME_KEYS[i]: round(totals[i], 10) for i in range(5)}
    out.update({
        "weight_sum": round(weight_sum, 10),
        "opening_states": n_states, "memo_states": len(memo),
        "self_policy": self_policy, "opp_policy": opp_policy,
        "horizon": horizon, "hand_size": hand_size, "lp": lp,
        "active": active,
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    })
    return out


def value_of_state(state, self_policy, opp_policy, memo=None):
    return solve_vec(state, self_policy, opp_policy,
                     memo if memo is not None else {})


def action_values(state, self_policy, opp_policy, memo):
    actions = legal_decisions(state)
    out = []
    for _label, outcomes in actions:
        acc = (0.0, 0.0, 0.0, 0.0, 0.0)
        if not outcomes:
            acc = _unresolved_vec(state)
        for nxt, p in outcomes:
            if p <= 0:
                continue
            acc = _add_scaled(acc, solve_vec(nxt, self_policy, opp_policy,
                                             memo), p)
        out.append(acc)
    return actions, out


def choose_action(state, self_policy, opp_policy, memo, uniform_fn=None):
    """Policy action index consistent with solve_vec; uniform_fn for random."""
    actions, vecs = action_values(state, self_policy, opp_policy, memo)
    if not actions:
        return None
    dm = 1 - state.active if state.phase == "respond" else state.active
    rule = self_policy if dm == 0 else opp_policy
    if rule == "greedy":
        return greedy_choice(actions, public_view(state, dm))
    if rule == "random":
        u = uniform_fn() if uniform_fn is not None else 0.0
        return min(len(actions) - 1, int(u * len(actions)))
    if rule == "optimal":
        if dm == 0:
            key = lambda v: (v[0], v[2], -v[1])
        else:
            key = lambda v: (v[1], v[2], -v[0])
    elif rule == "minimax":
        if dm == 0:
            key = lambda v: (v[0], v[2], -v[1])
        else:
            key = lambda v: (-v[0], v[1], v[2])
    else:
        raise ValueError("unknown policy " + str(rule))
    return max(range(len(vecs)), key=lambda i: key(vecs[i]))
