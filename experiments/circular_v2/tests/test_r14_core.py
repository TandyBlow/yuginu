"""R14 regression tests: exact virtual math, waiting, equivalence, race."""
from math import comb

import pytest

from experiments.circular_v2.r14 import real_math, real_routes
from experiments.circular_v2.r14.interference import negate_value_table
from experiments.circular_v2.r14.model_equiv import equivalent_hand_count
from experiments.circular_v2.r14.model_hand_size import min_hand_size
from experiments.circular_v2.r14.model_reach import (physical_bruteforce,
                                                      reach_exists_fraction)
from experiments.circular_v2.r14.model_waiting import (expected_first_success,
                                                        expected_rth_success,
                                                        waiting_exact)
from experiments.circular_v2.r14.race import (first_success_dist, race_prob,
                                              scan_non_additivity)
from experiments.circular_v2.r14.theory_checks_a import (
    check_1_hypergeometric, check_2_first_success_waiting, check_3_rth_success,
    check_4_draw2_distance, check_5_search_vs_draw2, check_6_negate_nonlinearity,
    check_7_followup, check_8_destroy_gy)
from experiments.circular_v2.r14.theory_checks_b import (
    check_9_brick_draw, check_10_substitutes, check_11_complementary,
    check_12_multi_tactic, check_13_hopt_duplicates,
    check_14_search_target_in_hand, check_15_time_value)
from experiments.circular_v2.r14.vgame_engine import Oracle
from experiments.circular_v2.r14.vgame_state import initial_state
from experiments.circular_v2.r14.vgame_types import make_rules


@pytest.fixture(scope="module")
def rules():
    return make_rules()


def test_theory_checks_1_to_8_pass(rules):
    checks = [check_1_hypergeometric(rules), check_2_first_success_waiting(rules),
              check_3_rth_success(rules), check_4_draw2_distance(rules),
              check_5_search_vs_draw2(rules), check_6_negate_nonlinearity(rules),
              check_7_followup(rules), check_8_destroy_gy(rules)]
    assert [c["id"] for c in checks] == list(range(1, 9))
    assert all(c["pass"] for c in checks)


def test_theory_checks_9_to_15_pass(rules):
    checks = [check_9_brick_draw(rules), check_10_substitutes(rules),
              check_11_complementary(rules), check_12_multi_tactic(rules),
              check_13_hopt_duplicates(rules),
              check_14_search_target_in_hand(rules),
              check_15_time_value(rules)]
    assert [c["id"] for c in checks] == list(range(9, 16))
    assert all(c["pass"] for c in checks)


def test_exact_fraction_matches_bruteforce_and_hypergeom(rules):
    deck = {"starter": 2, "blank": 4}
    goal = {"hand_has_any": ["starter"]}
    for h in range(0, 5):
        ex = reach_exists_fraction(rules, deck, goal, h)
        bf = physical_bruteforce(rules, deck, goal, h)
        formula = 1 - comb(4, h) / comb(6, h) if h <= 4 else 1.0
        assert abs(ex["probability"] - formula) < 1e-9
        assert abs(bf["probability"] - formula) < 1e-9


def test_waiting_exact_identity_and_nonmonotone(rules):
    base = initial_state(hand={}, deck={})
    goal = {"hand_has_any": ["starter"]}
    deck = {"starter": 3, "brick": 5}
    oracle = Oracle(rules, base, goal)
    ff = lambda hand, rem: oracle.can_achieve(hand, rem)["status"]
    ex = waiting_exact(ff, {}, deck, H_values=(0, 1, 2, 3, 5, 8, 10))
    assert ex["probability_sums_to_one"]
    assert ex["P_T_infinity"] == 0.0
    for row in ex["H_sensitivity"].values():
        assert row["identity_ok"]
    assert abs(ex["H_sensitivity"]["10"]["R_H"] -
               expected_first_success(8, 3)) < 1e-9
    # non-monotone immediate reachability on the search/T deck
    goal_t = {"field_has": {"T": 1}}
    deck_t = {"search": 1, "T": 1, "blank": 2}
    oracle_t = Oracle(rules, base, goal_t)
    ff_t = lambda hand, rem: oracle_t.can_achieve(hand, rem)["status"]
    wt = waiting_exact(ff_t, {}, deck_t, H_values=(0, 1, 2, 3))
    assert wt["non_monotone_immediate"]
    assert wt["H_sensitivity"]["3"]["identity_ok"]
    assert wt["probability_sums_to_one"]


def test_rth_success_formula_and_waiting_rows(rules):
    base = initial_state(hand={}, deck={})
    deck = {"res": 4, "brick": 4}
    goal = {"hand_has": {"res": 2}}
    oracle = Oracle(rules, base, goal)
    ff = lambda hand, rem: oracle.can_achieve(hand, rem)["status"]
    ex = waiting_exact(ff, {}, deck, H_values=(10,))
    assert abs(ex["H_sensitivity"]["10"]["R_H"] -
               expected_rth_success(8, 4, 2)) < 1e-9


def test_min_hand_and_equivalent_hand_edge_cases(rules):
    goal = {"field_has": {"fin": 1}}
    res = min_hand_size(rules, {"p1": 2, "fin": 1, "blank": 3}, goal)
    assert res["status"] == "proven_unreachable" and res["k"] is None
    assert min_hand_size(rules, {"starter": 1, "fin": 1, "blank": 2},
                         goal)["k"] == 1
    curve = [(0, 0.0), (1, 0.25), (2, 0.3333333333), (3, 0.25), (4, 0.0)]
    eq = equivalent_hand_count(curve, 0.3, deck_size=4)
    assert eq["status"] == "multiple_roots"
    assert len(eq["brackets"]) == 2
    assert equivalent_hand_count(curve, 0.5, deck_size=4)["status"] == "out_of_range"
    flat = [(0, 0.5), (1, 0.5), (2, 0.5)]
    eqf = equivalent_hand_count(flat, 0.5, deck_size=3)
    assert eqf["status"] == "plateau"
    assert eqf["equivalents_h"] == [0.0, 1.0, 2.0]


def test_negation_tables_saturation_and_cost():
    t = negate_value_table(("draw2",), max_negates=3, negate_cost=0)
    assert t["marginals"] == [2, 0, 0]
    t3 = negate_value_table(("draw2", "draw2", "draw2"), max_negates=3,
                            negate_cost=0)
    assert t3["marginals"] == [2, 2, 2]
    combo = negate_value_table(("combo",), max_negates=3, negate_cost=0)
    assert combo["marginals"] == [4, 0, 0]


def test_race_closed_form_and_nonadditivity():
    d = first_success_dist(8, 2, 1)
    assert abs(sum(d.values()) - 1.0) < 1e-12
    assert abs(sum(k * p for k, p in d.items()) - 3.0) < 1e-12
    r = race_prob(8, 2, 1, 8, 2, 1, 4)
    assert abs(r["p_self_win"] + r["p_opp_win"] + r["p_draw"] - 1.0) < 1e-9
    rows = scan_non_additivity()
    assert len(rows) == 90
    assert any(x["self_improve_better"] for x in rows)
    assert any(x["opp_delay_better"] for x in rows)


def test_real_math_closed_forms_match_enumeration():
    assert abs(real_math.p_at_least_one(40, 3, 5) -
               (1 - comb(37, 5) / comb(40, 5))) < 1e-12
    p = real_math.p_groups(40, [1, 1, 1, 1], 5)
    assert abs(p - (5 * 4 * 3 * 2) / (40 * 39 * 38 * 37)) < 1e-12
    assert real_math.p_groups(40, [1, 1, 1, 0], 5) == 0.0
    w = real_math.groups_waiting(40, [1, 1, 1, 1])
    assert w["K"] == 4 and w["P_T_infinity"] == 0.0
    zh = real_math.zhanji_single_route(40, 3)
    assert zh["K"] == 1 and zh["P_T_infinity"] == 0.0
    h5 = next(x["R_H"] for x in zh["H_sensitivity"] if x["H"] == 5)
    assert abs(h5 - sum(comb(37, 5 + k) / comb(40, 5 + k)
                        for k in range(5))) < 1e-9


def test_real_route_feasibility_nonmonotone_deck_min():
    routes = [{"hand_min": {1: 1}, "deck_min": {2: 1}, "extra_min": {}}]
    main = {1: 1, 2: 1, 3: 1, 4: 1}
    conds = real_routes.filter_routes(routes, main, {})
    fc = real_routes.f_curve(conds, main, hs=(1, 2, 3, 4))
    assert abs(fc["curve"][0]["probability"] - 1 / 4) < 1e-9
    assert abs(fc["curve"][1]["probability"] - 1 / 3) < 1e-9
    assert abs(fc["curve"][2]["probability"] - 1 / 4) < 1e-9
    assert fc["curve"][3]["probability"] == 0.0
    assert real_routes.min_k(conds, main)["k"] == 1
