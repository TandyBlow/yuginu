"""Finite-horizon real-engine interval reporting and chance-node self-check."""
from .horizon_api import evaluate_horizon
from .horizon_math import leaf, average_chance, OUTCOMES


def evaluate_horizons(spec, prefix=(), player=None, horizons=(1, 2, 3, 4),
                      budget_nodes=60, self_rule="max", opp_rule="min",
                      information_mode="public_info", mode="v2", corpus=None,
                      max_prompts=250, max_depth=150, script_source=None):
    out = {"player": player, "horizons": {}, "config": {
        "horizons": list(horizons), "budget_nodes": budget_nodes,
        "self_rule": self_rule, "opp_rule": opp_rule,
        "information_mode": information_mode, "mode": mode,
        "interpretation": {
            "event_by_T": "win/loss/draw event occurs by horizon T; "
                          "non-win at T means the event did not occur",
            "whole_game_future": "the same continuing state is not a loss; "
                                 "future win interval includes continuing mass",
        },
    }}
    for t in horizons:
        res = evaluate_horizon(
            spec, prefix=prefix, player=player, horizon_turns=t,
            budget_nodes=budget_nodes, self_rule=self_rule,
            opp_rule=opp_rule, information_mode=information_mode,
            mode=mode, corpus=corpus, max_prompts=max_prompts,
            max_depth=max_depth, script_source=script_source)
        out["horizons"][str(t)] = res
    return out


def chance_self_check():
    """Verify chance averaging and conservative interval arithmetic."""
    outcomes = [(leaf("win"), 0.25), (leaf("loss"), 0.50),
                (leaf("continue"), 0.25)]
    avg = average_chance(outcomes)
    full = average_chance([(leaf("win"), 0.5), (leaf("loss"), 0.5)])
    partial = average_chance([(leaf("win"), 0.5),
                              ({"win_L": 0.0, "win_U": 1.0,
                                "unknown_U": 1.0, "complete": False,
                                "dist": None}, 0.5)])
    assert abs(avg["win_L"] - 0.25) < 1e-9
    assert abs(avg["dist"]["loss"] - 0.5) < 1e-9
    assert abs(full["win_U"] - 0.5) < 1e-9 and full["complete"]
    assert partial["win_L"] == 0.5 and partial["win_U"] == 1.0
    assert not partial["complete"] and partial["unknown_U"] == 0.5
    return {
        "chance_distribution": {"win": avg["dist"]["win"], "loss": avg["dist"]["loss"],
                                "draw": avg["dist"]["draw"],
                                "continue": avg["dist"]["continue"]},
        "chance_interval_check": {"full_win_U": full["win_U"],
                                  "partial_win": [partial["win_L"],
                                                  partial["win_U"]],
                                  "partial_unknown_U": partial["unknown_U"]},
        "outcomes": list(OUTCOMES),
    }
