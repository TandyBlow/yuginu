"""Detailed target-resolution event probabilities for one deck."""
from collections import Counter

from .ref_solver import evaluate_opening
from .target_events import (opening_event_probability,
                            opening_joint_win_resolved)

TOL = 1e-9


def detail(deck, opponent, neg_opponent, hand_size, horizon, lp):
    dc = dict(Counter(deck))
    rr = evaluate_opening(
        dc, opponent, hand_size=hand_size, horizon=horizon, lp=lp,
        self_policy="optimal", opp_policy="minimax")
    row = {"W": round(rr["p_self_win"], 10),
           "outcomes": {k: round(rr[k], 10) for k in
                        ("p_self_win", "p_opp_win", "p_draw",
                         "p_unresolved", "p_target_resolved")}}
    p_act = opening_event_probability(
        dc, opponent, opponent, hand_size=hand_size, horizon=horizon, lp=lp,
        self_policy="optimal", opp_policy="minimax", event="activation")
    p_res_event = opening_event_probability(
        dc, opponent, opponent, hand_size=hand_size, horizon=horizon, lp=lp,
        self_policy="optimal", opp_policy="minimax", event="resolution")
    joint = opening_joint_win_resolved(
        dc, opponent, opponent, hand_size=hand_size, horizon=horizon, lp=lp,
        self_policy="optimal", opp_policy="minimax")
    p_res = row["outcomes"]["p_target_resolved"]
    w = row["W"]
    no_target = dict(dc)
    no_target["target"] -= 1
    if no_target["target"] == 0:
        del no_target["target"]
    no_target["blank"] = no_target.get("blank", 0) + 1
    w_without = evaluate_opening(
        no_target, opponent, hand_size=hand_size, horizon=horizon, lp=lp,
        self_policy="optimal", opp_policy="minimax")["p_self_win"]
    greedy_act_neg = opening_event_probability(
        dc, neg_opponent, neg_opponent, hand_size=hand_size,
        horizon=horizon, lp=lp, self_policy="greedy", opp_policy="greedy",
        event="activation")
    greedy_res_neg = opening_event_probability(
        dc, neg_opponent, neg_opponent, hand_size=hand_size,
        horizon=horizon, lp=lp, self_policy="greedy", opp_policy="greedy",
        event="resolution")
    return {
        "deck": list(deck), "W": w,
        "p_target_activated": round(p_act, 10),
        "p_target_resolved_event": round(p_res_event, 10),
        "p_target_resolved_outcome": p_res,
        "p_win_and_resolved": joint,
        "p_win_given_resolved": round(joint / p_res, 6) if p_res > TOL else None,
        "p_win_given_not_resolved": round(
            (w - joint) / (1 - p_res), 6) if p_res < 1 - TOL else None,
        "causal_influence_replace_target_by_blank": round(w - w_without, 10),
        "W_without_one_target_copy": round(w_without, 10),
        "copies": {"target": dc.get("target", 0),
                   "core_a": dc.get("core_a", 0),
                   "core_b": dc.get("core_b", 0),
                   "core_search": dc.get("core_search", 0),
                   "core_ss": dc.get("core_ss", 0),
                   "res": dc.get("res", 0), "neg": dc.get("neg", 0)},
        "negation_contrast_greedy": {
            "opponent": neg_opponent,
            "p_activated": greedy_act_neg,
            "p_resolved": greedy_res_neg,
        },
    }


