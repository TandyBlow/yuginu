"""R14 regression tests: MiniDuel outcomes, policies, traces, effect value."""
from dataclasses import replace

from experiments.circular_v2.r14 import duel_tactic
from experiments.circular_v2.r14.duel_actions import legal_decisions
from experiments.circular_v2.r14.duel_decks import CANDIDATE_DECKS, OPPONENT_DECK
from experiments.circular_v2.r14.duel_solver import evaluate_opening, evaluate_state
from experiments.circular_v2.r14.duel_state import make_state, opening_states
from experiments.circular_v2.r14.duel_trace import trace_game
from experiments.circular_v2.r14.effect_value import (fixed_state_effect_value,
                                                       rules_without_effect)
from experiments.circular_v2.r14.vgame_engine import MDP
from experiments.circular_v2.r14.vgame_state import freeze, initial_state
from experiments.circular_v2.r14.vgame_types import make_rules


def test_opening_probabilities_and_terminal_sum_to_one():
    d0 = {"res": 1, "big": 1, "starter": 1}
    d1 = {"res": 1, "big": 1, "neg": 1}
    for hz in (2, 4):
        r = evaluate_opening(d0, d1, hand_size=2, horizon=hz,
                             rule_self="greedy", rule_opp="adversarial")
        assert abs(r["p_self_win"] + r["p_opp_win"] + r["p_draw"] - 1.0) < 1e-6
        assert abs(r["weight_sum"] - 1.0) < 1e-8
    states = list(opening_states(d0, d1, hand_size=2, horizon=2))
    assert abs(sum(p for _s, p in states) - 1.0) < 1e-9


def test_burn_lethal_and_altwin_special_victory():
    r = evaluate_opening({"burn2": 2, "res": 1}, {"res": 1, "big": 1, "blank": 1},
                         hand_size=3, horizon=4, rule_self="greedy",
                         rule_opp="greedy")
    assert r["p_self_win"] > 0.99
    r2 = evaluate_opening({"altwin": 1, "res": 1, "ss_res": 1},
                          {"res": 1, "big": 1, "blank": 1},
                          hand_size=3, horizon=4, rule_self="greedy",
                          rule_opp="greedy")
    assert r2["p_self_win"] > 0.99


def test_deck_out_loss_and_negate_response():
    st = make_state({"res": 1, "blank": 2}, {"res": 1, "blank": 2},
                    hand0={"res": 1}, hand1={"res": 1}, horizon=2)
    # end_turn draws for next player when deck has that card; here deck has 1 blank
    acts = dict((lbl, outs) for lbl, outs in legal_decisions(st))
    assert "end_turn" in acts
    st_empty = make_state({"res": 1}, {"res": 1}, hand0={"res": 1},
                          hand1={"res": 1}, horizon=4)
    acts2 = dict((lbl, outs) for lbl, outs in legal_decisions(st_empty))
    assert acts2["end_turn"][0][0].winner == 0
    # neg response phase
    st_neg = make_state({"burn2": 1, "res": 2}, {"neg": 1, "res": 2},
                        hand0={"burn2": 1, "res": 2},
                        hand1={"neg": 1, "res": 2}, horizon=4)
    acts3 = dict((lbl, outs) for lbl, outs in legal_decisions(st_neg))
    nxt = acts3["activate:burn2"][0][0]
    assert nxt.phase == "respond"
    resp = dict((lbl, outs) for lbl, outs in legal_decisions(nxt))
    assert "negate" in resp and "pass" in resp
    assert resp["negate"][0][0].lp == (4000, 4000)


def test_duel_tactic_oracle_and_waiting_monotone():
    deck = {"big": 1, "res": 1, "blank": 2}
    goal = {"field_has": {"big": 1}}
    oracle = duel_tactic.DuoOracle(duel_tactic.duel_tactic_base(), goal)
    f2 = duel_tactic.reach_fraction(oracle, deck, 2)
    assert f2["probability"] > 0 and f2["resolved"]
    wt = duel_tactic.waiting(oracle, {}, deck, H_values=(1, 2, 3, 4))
    assert wt["probability_sums_to_one"]
    assert all(v["identity_ok"] for v in wt["H_sensitivity"].values())


def test_trace_game_terminates_with_action_log():
    deck0 = {"starter": 1, "big": 1, "res": 2, "blank": 1}
    deck1 = {"res": 2, "burn2": 1, "big": 1, "neg": 1}
    t = trace_game(deck0, deck1, {"starter": 1, "big": 1, "res": 1},
                   {"res": 1, "burn2": 1, "neg": 1},
                   deck_full0=CANDIDATE_DECKS["lethal_starter"],
                   deck_full1=OPPONENT_DECK, horizon=4, seed=3)
    assert t["steps"] > 0
    assert t["terminal"]["winner"] in (0, 1, 2)
    assert len(t["actions"]) == t["steps"]
    assert "label" in t["actions"][0] and "lp_after" in t["actions"][0]


def test_fixed_state_effect_value_allowed_vs_forbidden():
    rules = make_rules()
    goal = {"field_has": {"fin": 1}}
    v = fixed_state_effect_value(rules, {"starter": 1, "blank": 1},
                                 {"fin": 1, "blank": 2}, goal, "starter", "e1")
    assert v["allowed_probability"] == 1.0
    assert v["forbidden_probability"] == 0.0
    assert v["delta_probability"] == 1.0
    v2 = fixed_state_effect_value(rules, {"starter": 1, "starter2": 1},
                                  {"fin": 1, "blank": 2}, goal, "starter", "e1")
    assert v2["delta_probability"] == 0.0


def test_goal_already_achieved_has_zero_marginal():
    rules = make_rules()
    goal = {"field_has": {"fin": 1}}
    base = initial_state(hand={}, deck={"fin": 1, "blank": 2}, field={"fin": 1})
    m = MDP(rules, goal)
    st = replace(base, hand=freeze({"starter": 1}), deck=freeze({"fin": 1, "blank": 1}))
    assert float(m.value(st)) == 1.0


def test_rule_without_effect_removes_only_target_effect():
    rules = make_rules()
    r2 = rules_without_effect(rules, "starter", "e1")
    assert len(rules["cards"]["starter"]["effects"]) == 1
    assert r2["cards"]["starter"]["effects"] == []
    assert len(rules["cards"]["starter2"]["effects"]) == 1


def test_duel_goals_are_not_manual_strength_scores():
    for deck in CANDIDATE_DECKS.values():
        for card in deck:
            assert isinstance(card, str)
    # no numeric strength field exists in card definitions
    from experiments.circular_v2.r14.duel_cards import DUEL_CARDS
    for d in DUEL_CARDS.values():
        assert not any(k in d for k in ("score", "value", "strength", "rating"))
