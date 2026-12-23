"""R15 D: information-set consistency and hidden-information experiment."""
from collections import defaultdict
import json

from . import common
from .ref_actions import legal_decisions
from .ref_policy import greedy_choice
from .ref_solver import (action_values, choose_action, evaluate_opening,
                         solve_vec)
from .ref_state import opening_states, public_view

DECK0 = {"draw2": 1, "starter": 1, "destroy": 1, "big": 1,
         "search_start": 1}
DECK1 = {"res": 1, "burn2": 1, "core_b": 1, "neg": 1, "starter": 1}
HAND, HORIZON, LP = 2, 3, 2000
TOL = 1e-9


def _view_key(state, player=0):
    return json.dumps(public_view(state, player), sort_keys=True,
                      default=str)


def _info_set_audit():
    memo = {}
    groups = defaultdict(list)
    for st, prob in opening_states(DECK0, DECK1, hand_size=HAND,
                                   horizon=HORIZON, lp=LP):
        if st.phase != "act" or st.active != 0:
            continue
        groups[_view_key(st, 0)].append((st, prob))
    info_sets = []
    greedy_inconsistent = 0
    full_inconsistent = 0
    states_checked = 0
    for key, items in groups.items():
        actions_per_state = []
        greedy_labels = []
        optimal_labels = []
        for st, _prob in items:
            actions = legal_decisions(st)
            view = public_view(st, 0)
            gi = greedy_choice(actions, view)
            solve_vec(st, "optimal", "minimax", memo)
            oi = choose_action(st, "optimal", "minimax", memo)
            actions_per_state.append(actions)
            greedy_labels.append(actions[gi][0])
            optimal_labels.append(actions[oi][0])
            states_checked += 1
        if len(set(greedy_labels)) > 1:
            greedy_inconsistent += 1
        if len(set(optimal_labels)) > 1:
            full_inconsistent += 1
        info_sets.append({
            "n_states": len(items),
            "weight": round(sum(p for _s, p in items), 10),
            "greedy_labels": sorted(set(greedy_labels)),
            "optimal_labels": sorted(set(optimal_labels)),
            "actions_same_labels": len({
                tuple(l for l, _o in outs) for outs in actions_per_state}) == 1,
        })
    return {
        "opening_states": states_checked,
        "info_sets": len(groups),
        "greedy_inconsistent_info_sets": greedy_inconsistent,
        "full_info_optimal_inconsistent_info_sets": full_inconsistent,
        "public_info_consistency_ok": greedy_inconsistent == 0,
        "full_info_reads_hidden_choice": full_inconsistent > 0,
        "sample": [x for x in info_sets
                   if len(x["optimal_labels"]) > 1][:5],
    }


def _belief_state_value():
    """Best single action per public info set vs unconstrained full-info action."""
    memo = {}
    groups = defaultdict(list)
    for st, prob in opening_states(DECK0, DECK1, hand_size=HAND,
                                   horizon=HORIZON, lp=LP):
        if st.phase != "act" or st.active != 0:
            continue
        groups[_view_key(st, 0)].append((st, prob))
    total_weight = sum(p for st, p in opening_states(
        DECK0, DECK1, hand_size=HAND, horizon=HORIZON, lp=LP))
    full_value = 0.0
    greedy_value = 0.0
    belief_value = 0.0
    for key, items in groups.items():
        acc_by_label = {}
        full_acc = 0.0
        greedy_acc = 0.0
        for st, prob in items:
            actions = legal_decisions(st)
            view = public_view(st, 0)
            gi = greedy_choice(actions, view)
            _acts, vecs = action_values(st, "optimal", "minimax", memo)
            labels = [lbl for lbl, _outs in actions]
            values = {lbl: vec[0] for lbl, vec in zip(labels, vecs)}
            full_acc += prob * max(values.values())
            greedy_acc += prob * values[labels[gi]]
            for lbl, val in values.items():
                acc_by_label[lbl] = acc_by_label.get(lbl, 0.0) + prob * val
        if not acc_by_label:
            continue
        belief_acc = max(acc_by_label.values())
        full_value += full_acc
        greedy_value += greedy_acc
        belief_value += belief_acc
    return {
        "full_info_optimal_opening_value": round(full_value / total_weight, 10),
        "greedy_public_info_opening_value": round(greedy_value / total_weight, 10),
        "belief_single_action_value": round(belief_value / total_weight, 10),
        "public_info_action_regret_vs_full_info": round(
            (full_value - belief_value) / total_weight, 10),
        "belief_dominates_greedy_opening": belief_value >= greedy_value - TOL,
    }


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    audit = _info_set_audit()
    belief = _belief_state_value()
    w_random = evaluate_opening(
        DECK0, DECK1, hand_size=HAND, horizon=HORIZON, lp=LP,
        self_policy="random", opp_policy="minimax")
    w_greedy = evaluate_opening(
        DECK0, DECK1, hand_size=HAND, horizon=HORIZON, lp=LP,
        self_policy="greedy", opp_policy="minimax")
    w_optimal = evaluate_opening(
        DECK0, DECK1, hand_size=HAND, horizon=HORIZON, lp=LP,
        self_policy="optimal", opp_policy="minimax")
    out = {
        "schema": "r15_hidden_info_v1",
        "config": {"deck0": DECK0, "deck1": DECK1, "hand_size": HAND,
                   "horizon": HORIZON, "lp": LP,
                   "opponent_policy": "minimax full current state"},
        "info_set_audit": audit,
        "belief_state_experiment": belief,
        "policy_groups": {
            "A_random_legal_vs_minimax": {
                "p_self_win": round(w_random["p_self_win"], 10),
                "p_unresolved": round(w_random["p_unresolved"], 10)},
            "B_public_info_greedy_vs_minimax": {
                "p_self_win": round(w_greedy["p_self_win"], 10),
                "p_unresolved": round(w_greedy["p_unresolved"], 10)},
            "C_full_state_optimal_vs_minimax": {
                "p_self_win": round(w_optimal["p_self_win"], 10),
                "p_unresolved": round(w_optimal["p_unresolved"], 10)},
        },
        "information_value": {
            "full_minus_public_greedy": round(
                w_optimal["p_self_win"] - w_greedy["p_self_win"], 10),
            "public_greedy_minus_random": round(
                w_greedy["p_self_win"] - w_random["p_self_win"], 10),
            "interpretation": "Differences are win-rate vs a fixed opponent "
                              "policy, not universal strength; public-view "
                              "policy keys exclude opponent hand/deck contents.",
        },
        "future_draw_note": "Optimal/minimax use current remaining deck "
                            "multiset only and average over draws via chance "
                            "outcomes; no future draw-order peeking.",
    }
    common.write_json(out_dir / "hidden_info.json", out)
    if verbose:
        print("hidden info: info_sets=%d full_inconsistent=%d greedy_ok=%s "
              "W rand/greedy/opt=%.4f/%.4f/%.4f belief=%s" % (
                  audit["info_sets"],
                  audit["full_info_optimal_inconsistent_info_sets"],
                  audit["public_info_consistency_ok"],
                  w_random["p_self_win"], w_greedy["p_self_win"],
                  w_optimal["p_self_win"], belief))
    return out
