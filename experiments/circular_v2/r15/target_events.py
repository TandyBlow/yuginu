"""Event-probability traversal on the exact R15 MiniDuel policy graph."""
from .ref_actions import legal_decisions
from .ref_policy import greedy_choice
from .ref_solver import choose_action, solve_vec
from .ref_state import opening_states, public_view


def _policy_memo(state, self_policy, opp_policy):
    """Build exact value memo for reachable states under deterministic policies."""
    memo = {}
    stack = [state]
    seen = set()
    while stack:
        st = stack.pop()
        if st in seen or st.winner is not None:
            continue
        seen.add(st)
        solve_vec(st, self_policy, opp_policy, memo)
        actions = legal_decisions(st)
        for _label, outcomes in actions:
            for nxt, p in outcomes:
                if p > 0 and nxt not in seen:
                    stack.append(nxt)
    return memo


def _pick(state, actions, self_policy, opp_policy, value_memo):
    dm = 1 - state.active if state.phase == "respond" else state.active
    rule = self_policy if dm == 0 else opp_policy
    if rule == "greedy":
        return greedy_choice(actions, public_view(state, dm))
    return choose_action(state, self_policy, opp_policy, value_memo)


def _future(state, self_policy, opp_policy, value_memo, event, memo):
    """Probability of a future event along policy-chosen actions from state."""
    if state in memo:
        return memo[state]
    if state.winner is not None:
        if event == "resolution":
            out = 1.0 if state.resolved else 0.0
        else:
            out = 0.0
    else:
        actions = legal_decisions(state)
        if not actions:
            out = 0.0
        else:
            idx = _pick(state, actions, self_policy, opp_policy, value_memo)
            label, outcomes = actions[idx]
            if event == "activation" and label.startswith("activate:target"):
                out = 1.0
            else:
                out = 0.0
                for nxt, p in outcomes:
                    if p > 0:
                        out += p * _future(nxt, self_policy, opp_policy,
                                           value_memo, event, memo)
    memo[state] = out
    return out


def _joint_win_resolved(state, self_policy, opp_policy, value_memo, memo):
    if state in memo:
        return memo[state]
    if state.winner is not None:
        out = 1.0 if (state.winner == 0 and state.resolved) else 0.0
    else:
        actions = legal_decisions(state)
        if not actions:
            out = 0.0
        else:
            idx = _pick(state, actions, self_policy, opp_policy, value_memo)
            _label, outcomes = actions[idx]
            out = 0.0
            for nxt, p in outcomes:
                if p > 0:
                    out += p * _joint_win_resolved(
                        nxt, self_policy, opp_policy, value_memo, memo)
    memo[state] = out
    return out


def opening_event_probability(deck0, deck1, opp, *, hand_size, horizon, lp,
                              self_policy="optimal", opp_policy="minimax",
                              event="activation"):
    items = list(opening_states(deck0, opp, hand_size=hand_size,
                                horizon=horizon, lp=lp))
    value_memo = {}
    total = 0.0
    for st, p in items:
        solve_vec(st, self_policy, opp_policy, value_memo)
        total += p * _future(st, self_policy, opp_policy, value_memo,
                             event, {})
    return round(total, 10)


def opening_joint_win_resolved(deck0, deck1, opp, *, hand_size, horizon, lp,
                               self_policy="optimal", opp_policy="minimax"):
    items = list(opening_states(deck0, opp, hand_size=hand_size,
                                horizon=horizon, lp=lp))
    value_memo = {}
    total = 0.0
    for st, p in items:
        solve_vec(st, self_policy, opp_policy, value_memo)
        total += p * _joint_win_resolved(
            st, self_policy, opp_policy, value_memo, {})
    return round(total, 10)
