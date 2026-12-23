"""R15 regression tests: corrected R14 stats, exact/interval solvers, pairing."""
from experiments.circular_v2.r15 import common
from experiments.circular_v2.r15.autobuild_core import (ALL_DECKS,
                                                       eval_exact_reference,
                                                       neighbors, swap_distance)
from experiments.circular_v2.r15.incremental import wrong_reuse_counterexample
from experiments.circular_v2.r15.interval_deck import evaluate_interval_deck
from experiments.circular_v2.r15.pair_coupling import (diff_slots,
                                                       slot_permutation)
from experiments.circular_v2.r15.pair_interval import (basic_difference_bounds,
                                                       shared_state_tightened_bounds)
from experiments.circular_v2.r15.r14_stats import (find_counterexamples_fixed,
                                                   legacy_counts)
from experiments.circular_v2.r15.ref_solver import evaluate_opening
from experiments.circular_v2.r15.synergy_experiment import _deck_replacing_big
from experiments.circular_v2.r15.target_constraint import _enumerate as enum_m
from experiments.circular_v2.r15.target_events import opening_event_probability


def test_r14_counterexample_direction_symmetry_and_swap_invariance():
    suite = common.read_json(common.R14_RESULTS / "duel_suite.json")
    res = suite["results"]
    legacy = legacy_counts(res)
    fixed = find_counterexamples_fixed(res)
    assert legacy["legacy_higher_expansion_more_interruptible"] == 8
    key = "higher_expansion_lower_adversarial_win_larger_opponent_policy_gap"
    assert fixed["counts"][key] == 24
    rev = find_counterexamples_fixed(dict(reversed(list(res.items()))))
    assert rev["counts"] == fixed["counts"]
    for k, v in fixed["items"].items():
        assert rev["items"][k] == v


def test_exact_outcomes_sum_and_unresolved_is_not_draw():
    d0 = {"res": 1, "big": 1, "neg": 1}
    d1 = {"res": 1, "big": 1, "neg": 1}
    r = evaluate_opening(d0, d1, hand_size=2, horizon=2, lp=4000,
                         self_policy="greedy", opp_policy="greedy")
    assert abs(sum(r[k] for k in ("p_self_win", "p_opp_win", "p_draw",
                                   "p_unresolved")) - 1.0) < 1e-9
    assert r["p_draw"] == 0.0
    assert r["p_unresolved"] > 0.0


def test_interval_bounds_sound_and_full_equals_exact():
    d0 = {"starter": 1, "big": 1, "res": 1, "burn2": 1}
    d1 = {"res": 2, "big": 1, "burn2": 1, "neg": 1}
    exact = evaluate_opening(d0, d1, hand_size=2, horizon=2, lp=2000,
                             self_policy="optimal", opp_policy="minimax")
    w = exact["p_self_win"]
    for b in (0, 5, 20, None):
        r = evaluate_interval_deck(d0, d1, hand_size=2, horizon=2, lp=2000,
                                    self_rule="max", opp_rule="min",
                                    budget_nodes=b)
        assert r["L"] - 1e-8 <= w <= r["U"] + 1e-8
    full = evaluate_interval_deck(d0, d1, hand_size=2, horizon=2, lp=2000,
                                  self_rule="max", opp_rule="min")
    assert abs(full["L"] - w) < 1e-8 and abs(full["U"] - w) < 1e-8


def test_pair_coupling_slot_diff_and_permutation():
    deck = {"big": 1, "burn2": 1, "res": 2, "starter": 1}
    r = diff_slots(deck, "res", "draw2")
    d0, d1 = r["cards0"], r["cards1"]
    assert len(d1) == len(d0) == 5
    assert sorted(d1) == sorted(["big", "burn2", "res", "draw2", "starter"])
    assert sum(a != b for a, b in zip(d0, d1)) == 1
    assert d1[r["swap_slot"]] == "draw2"
    assert swap_distance(tuple(d0), tuple(d1)) == 1
    p = slot_permutation(123, 6, 0)
    assert sorted(p) == list(range(6))
    assert p == slot_permutation(123, 6, 0)


def test_canonical_equivalence_rejects_wrong_visible_reuse():
    c = wrong_reuse_counterexample()
    assert c["naive_visible_key_equal"] is True
    assert c["canonical_key_equal"] is False
    assert c["exact_values_differ"] is True
    assert c["exact_W0"] != c["exact_W1"]


def test_shared_state_interval_tightening_sound():
    lo, hi = basic_difference_bounds(0.2, 0.4, 0.3, 0.5)
    assert abs(lo - (0.3 - 0.4)) < 1e-12
    assert abs(hi - (0.5 - 0.2)) < 1e-12
    lo2, hi2 = shared_state_tightened_bounds(0.2, 0.4, 0.3, 0.5, 0.25)
    assert lo2 >= lo - 1e-12 and hi2 <= hi + 1e-12


def test_synergy_counterexample_conditions_and_interaction():
    base = eval_exact_reference(("big", "big", "big", "burn2", "burn2",
                                 "starter"))["W"]
    wa = eval_exact_reference(_deck_replacing_big(["syn_a"]))["W"]
    wb = eval_exact_reference(_deck_replacing_big(["syn_b"]))["W"]
    wab = eval_exact_reference(_deck_replacing_big(["syn_a", "syn_b"]))["W"]
    assert wa < base and wb < base and wab > base
    assert abs((wab - wa - wb + base) - 0.05) < 1e-9


def test_autobuild_enumeration_and_neighbors():
    assert len(ALL_DECKS) == 1428
    assert len(set(ALL_DECKS)) == 1428
    assert all(len(d) == 6 and max(d.count(c) for c in set(d)) <= 3
               for d in ALL_DECKS)
    d = ("big", "burn2", "neg", "res", "res", "starter")
    n1 = neighbors(d, ALL_DECKS, 1)
    assert len(n1) == 35
    assert all(swap_distance(d, x) == 1 for x in n1)


def test_hidden_info_information_set_consistency():
    from experiments.circular_v2.r15.hidden_info import _info_set_audit
    a = _info_set_audit()
    assert a["public_info_consistency_ok"] is True
    assert a["greedy_inconsistent_info_sets"] == 0
    assert a["full_info_optimal_inconsistent_info_sets"] > 0


def test_target_route_enumeration_and_event_probability():
    decks = enum_m()
    assert len(decks) == 357
    assert all(len(d) == 6 and max(d.count(c) for c in set(d)) <= 2
               for d in decks)
    d = {"core_a": 2, "core_b": 2, "core_ss": 1, "target": 1}
    opp = {"res": 2, "draw2": 2}
    r = evaluate_opening(d, opp, hand_size=3, horizon=3, lp=2000,
                         self_policy="optimal", opp_policy="minimax")
    assert r["p_target_resolved"] > 0.0
    act = opening_event_probability(d, opp, opp, hand_size=3, horizon=3,
                                    lp=2000, self_policy="optimal",
                                    opp_policy="minimax", event="activation")
    assert abs(act - r["p_target_resolved"]) < 1e-8
