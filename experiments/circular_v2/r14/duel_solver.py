"""Policy evaluation and exact expected outcome DP for MiniDuel."""
import time

from .duel_actions import legal_decisions
from .duel_cards import atk_of, DUEL_CARDS
from .duel_state import opening_states, public_view
from .vgame_state import total


def _priority(label, view, rules):
    """Deterministic visible-information heuristic; higher is preferred."""
    if view["phase"] == "respond":
        return 100.0 if label == "negate" else 0.0
    if label == "activate:altwin":
        return 120.0
    if label == "activate:burn2":
        return 110.0 if view["opp_lp"] <= 2000 else 60.0
    if label.startswith("attack:direct:"):
        card = label.split(":")[-1]
        a = atk_of(card)
        return (115.0 if a >= view["opp_lp"] else 70.0 + a / 10000.0)
    if label.startswith("attack:"):
        body = label.split("attack:", 1)[1]
        if ">" not in body:
            return 0.0
        a_name, d_name = body.split(">", 1)
        a, d = atk_of(a_name), atk_of(d_name)
        if a > d:
            return 66.0 + (a - d) / 10000.0 + a / 1000000.0
        if a == d:
            return 48.0 + a / 1000000.0
        return 5.0
    if label == "ss_big":
        return 85.0
    if label.startswith("normal:"):
        card = label.split(":", 1)[1]
        if card == "res":
            return 50.0
        if DUEL_CARDS.get(card, {}).get("atk", 0) > 0:
            return 40.0 + atk_of(card) / 10000.0
        return 0.0
    if label.startswith("activate:search_big"):
        return 75.0
    if label == "activate:search_res":
        return 46.0
    if label == "activate:draw2":
        return 42.0
    if label == "activate:ss_res":
        return 55.0
    if label.startswith("activate:destroy"):
        return 44.0
    if label == "activate:mill":
        return 20.0
    if label == "gy_res":
        return 65.0
    if label == "end_turn":
        return 0.0
    return 10.0


def greedy_choice(state, actions, player, rules=None):
    view = public_view(state, player)
    best_i, best_key = None, None
    for i, (label, _outcomes) in enumerate(actions):
        key = (_priority(label, view, rules), label)
        if best_key is None or key > best_key:
            best_key, best_i = key, i
    return best_i


def visible_ca(state):
    return (total(state.hand[0]) + total(state.field[0]) -
            total(state.hand[1]) - total(state.field[1]))


def _terminal_vec(state):
    ca = float(visible_ca(state))
    if state.winner == 0:
        return (1.0, 0.0, 0.0, ca)
    if state.winner == 1:
        return (0.0, 1.0, 0.0, ca)
    return (0.0, 0.0, 1.0, ca)


def _add_scaled(acc, vec, p):
    return tuple(acc[i] + vec[i] * p for i in range(4))


class _RulesCtx:
    def __init__(self, rule_self, rule_opp):
        self.self_rule, self.opp_rule = rule_self, rule_opp


def solve(state, rules, memo, ctx, depth=0):
    if state.winner is not None:
        return _terminal_vec(state)
    key = state
    if key in memo:
        return memo[key]
    if depth > 40:
        return (0.0, 0.0, 1.0, float(visible_ca(state)))
    actions = legal_decisions(state, rules)
    if not actions:
        memo[key] = (0.0, 0.0, 1.0, float(visible_ca(state)))
        return memo[key]
    dm = 1 - state.active if state.phase == "respond" else state.active
    rule = ctx.self_rule if dm == 0 else ctx.opp_rule
    action_vecs = []
    for action in actions:
        label, outcomes = action
        acc = (0.0, 0.0, 0.0, 0.0)
        for nxt, p in outcomes:
            if p <= 0:
                continue
            v = solve(nxt, rules, memo, ctx, depth + 1)
            acc = _add_scaled(acc, v, p)
        action_vecs.append((action, acc))
    if rule == "greedy":
        idx = greedy_choice(state, actions, dm, rules)
        result = action_vecs[idx][1]
    elif rule == "random":
        n = len(action_vecs)
        result = tuple(sum(v[i] for _, v in action_vecs) / n
                       for i in range(4))
    elif rule == "adversarial":
        if dm == 0:
            best = max(action_vecs,
                       key=lambda av: (av[1][0], av[1][2], -av[1][1]))
        else:
            best = max(action_vecs,
                       key=lambda av: (av[1][1], av[1][2], -av[1][0]))
        result = best[1]
    else:
        raise ValueError("unknown rule " + str(rule))
    memo[key] = result
    return result


def evaluate_state(state, rule_self="greedy", rule_opp="random",
                   memo=None, rules=None):
    memo = memo if memo is not None else {}
    ctx = _RulesCtx(rule_self, rule_opp)
    return solve(state, rules, memo, ctx), memo


def evaluate_opening(deck0, deck1, *, hand_size=3, horizon=4, lp=4000,
                     rule_self="greedy", rule_opp="random", memo=None):
    t0 = time.perf_counter()
    memo = memo if memo is not None else {}
    ctx = _RulesCtx(rule_self, rule_opp)
    totals = (0.0, 0.0, 0.0, 0.0)
    weight_sum = 0.0
    n_states = 0
    for st, prob in opening_states(deck0, deck1, hand_size=hand_size,
                                   horizon=horizon, lp=lp):
        n_states += 1
        v = solve(st, None, memo, ctx, 0)
        totals = _add_scaled(totals, v, prob)
        weight_sum += prob
    return {
        "p_self_win": round(totals[0], 8),
        "p_opp_win": round(totals[1], 8),
        "p_draw": round(totals[2], 8),
        "expected_terminal_visible_ca": round(totals[3], 8),
        "weight_sum": round(weight_sum, 8),
        "opening_states": n_states,
        "memo_states": len(memo),
        "rule_self": rule_self, "rule_opp": rule_opp,
        "horizon": horizon, "hand_size": hand_size,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
