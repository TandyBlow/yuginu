"""Finite-state mathematical model for interference and negation values.

This module is synthetic (no ocgcore).  Visible state is the same
C = mh + mf - oh - of as card_advantage.visible_ca.  Opponent threats are
cards in hand; activating removes the card from hand, then resolves or is
negated.  The model is used to derive joint/interaction values, not to score
real cards.
"""

THREATS = {
    "draw2": {"draw": 2, "summon": 0, "destroy": 0, "spawn": ()},
    "summon": {"draw": 0, "summon": 1, "destroy": 0, "spawn": ()},
    "destroy2": {"draw": 0, "summon": 0, "destroy": 2, "spawn": ()},
    "combo2": {"draw": 0, "summon": 0, "destroy": 0, "spawn": ("draw2", "draw2")},
    "combo1": {"draw": 0, "summon": 0, "destroy": 0, "spawn": ("draw2",)},
}


def _ca(mh, mf, oh, of):
    return mh + mf - oh - of


def _resolve(threat, mh, mf, oh, of):
    spec = THREATS[threat]
    if spec["draw"]:
        oh += spec["draw"]
    if spec["summon"]:
        of += spec["summon"]
    if spec["destroy"]:
        mf = max(0, mf - spec["destroy"])
    spawned = list(spec["spawn"])
    oh += len(spawned)
    return mh, mf, oh, of, tuple(spawned)


def _negate(neg_left, mh, mf, hand_cost, field_break):
    if hand_cost:
        if mh <= 0:
            return None
        mh -= 1
    if field_break:
        if mf <= 0:
            return None
        mf -= 1
    return neg_left - 1, mh, mf


def fixed_sequence(sequence, negates, initial=(0, 0), hand_cost=False,
                   field_break=False):
    """Opponent order fixed; we choose negate/not for each activation."""
    mh0, mf0 = initial
    oh0 = len(sequence)

    def rec(i, neg_left, mh, mf, oh, of):
        if i >= len(sequence):
            return _ca(mh, mf, oh, of)
        t = sequence[i]
        oh_after_act = oh - 1
        no_neg = _resolve(t, mh, mf, oh_after_act, of)
        best = rec(i + 1, neg_left, no_neg[0], no_neg[1], no_neg[2], no_neg[3])
        if neg_left > 0:
            got = _negate(neg_left, mh, mf, hand_cost, field_break)
            if got is not None:
                n2, mh2, mf2 = got
                best = max(best, rec(i + 1, n2, mh2, mf2, oh_after_act, of))
        return best

    return rec(0, negates, mh0, mf0, oh0, 0)


def replan(threats, negates, initial=(0, 0), hand_cost=False,
           field_break=False):
    """Opponent adaptively chooses threats (or stops); we respond."""
    mh0, mf0 = initial
    oh0 = len(threats)

    def rec(threats, neg_left, mh, mf, oh, of):
        stop_val = _ca(mh, mf, oh, of)
        if not threats:
            return stop_val
        worst = stop_val
        for idx in sorted(set(range(len(threats)))):
            t = threats[idx]
            rest = threats[:idx] + threats[idx + 1:]
            oh_after_act = oh - 1
            spawned = THREATS[t]["spawn"]
            no_neg = _resolve(t, mh, mf, oh_after_act, of)
            next_t = rest + spawned
            no_val = rec(next_t, neg_left, no_neg[0], no_neg[1],
                         no_neg[2], no_neg[3])
            best = no_val
            if neg_left > 0:
                got = _negate(neg_left, mh, mf, hand_cost, field_break)
                if got is not None:
                    n2, mh2, mf2 = got
                    best = max(best, rec(rest, n2, mh2, mf2, oh_after_act, of))
            worst = min(worst, best)
        return worst

    return rec(tuple(threats), negates, mh0, mf0, oh0, 0)


def both_choose(threats, negates, my_draws=0, rounds=3, initial=(0, 0),
                hand_cost=False, field_break=False):
    """Finite horizon: we choose proactive draw/pass, opponent chooses threat."""
    mh0, mf0 = initial
    oh0 = len(threats)

    def opp_turn(threats, neg_left, mh, mf, oh, of, draws, r):
        if r <= 0:
            return _ca(mh, mf, oh, of)
        best = _ca(mh, mf, oh, of)  # opponent may stop
        for idx in sorted(set(range(len(threats)))):
            t = threats[idx]
            rest = threats[:idx] + threats[idx + 1:]
            oh_after_act = oh - 1
            no = _resolve(t, mh, mf, oh_after_act, of)
            n_t = rest + no[4]
            no_val = our_turn(n_t, neg_left, no[0], no[1], no[2], no[3],
                              draws, r - 1)
            val = no_val
            if neg_left > 0:
                got = _negate(neg_left, mh, mf, hand_cost, field_break)
                if got is not None:
                    n2, mh2, mf2 = got
                    val = max(val, our_turn(rest, n2, mh2, mf2,
                                            oh_after_act, of, draws, r - 1))
            best = min(best, val)
        return best

    def our_turn(threats, neg_left, mh, mf, oh, of, draws, r):
        if r <= 0:
            return _ca(mh, mf, oh, of)
        vals = [opp_turn(threats, neg_left, mh, mf, oh, of, draws, r)]
        if draws > 0 and mh > 0:
            # own draw-2 card: spend 1 hand card, draw 2 => +1 hand
            vals.append(opp_turn(threats, neg_left, mh + 1, mf, oh, of,
                                 draws - 1, r))
        return max(vals)

    return our_turn(tuple(threats), negates, mh0, mf0, oh0, 0, my_draws, rounds)


def effect_table():
    rows = {}
    for t in ("draw2", "summon", "destroy2", "combo2", "combo1"):
        spec = THREATS[t]
        res = 0
        if spec["draw"]:
            res -= spec["draw"]
        if spec["summon"]:
            res -= spec["summon"]
        if spec["destroy"]:
            res -= spec["destroy"]
        spawned = len(spec["spawn"])
        res -= spawned
        rows[t] = {
            "activation_visible_delta": 1,
            "resolution_visible_delta": res,
            "no_negate_delta": 1 + res,
            "negate_no_cost_delta": 1,
            "single_step_negate_marginal_no_cost": -res,
            "single_step_negate_marginal_cost1": -res - 1,
            "spawn": list(spec["spawn"]),
        }
    return rows


def joint_tables():
    t3 = ["draw2", "draw2", "draw2"]
    fixed_nocost = {str(k): fixed_sequence(t3, k) for k in range(4)}
    fixed_cost = {str(k): fixed_sequence(t3, k, initial=(0, 3),
                                         field_break=True) for k in range(4)}
    combo = ["combo2"]
    combo_vals = {str(k): replan(combo, k) for k in range(4)}
    combo_with_bait = {str(k): replan(["combo2", "draw2"], k) for k in range(3)}
    both = {str(k): both_choose(t3, k, my_draws=1, rounds=4,
                                initial=(1, 0)) for k in range(4)}
    return {
        "three_independent_negates_no_cost": fixed_nocost,
        "three_independent_negates_field_cost": fixed_cost,
        "combo2_replan": combo_vals,
        "combo2_plus_draw2_replan": combo_with_bait,
        "three_negates_both_choose_with_own_draw": both,
    }
