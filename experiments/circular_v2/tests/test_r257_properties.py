import pytest

from experiments.circular_v2.r257 import counterexamples as CX, equivalence as EQ
from experiments.circular_v2.r257 import regimes as RG, state as ST
from experiments.circular_v2.r257 import toy_experiments as TE, toy_models as TM


def _margins():
    rows = TE.exp_duplicates()["single_starter_N5_h2"]
    return [r.get("marginal") for r in rows[1:]], rows


def test_c4_value_additivity_fails_for_copies():
    margins, rows = _margins()
    assert rows[0]["copies"] == 0 and rows[0]["win_prob"] == 0.0
    assert [round(m, 6) for m in margins] == [0.4, 0.3, 0.2]
    assert margins[0] > margins[-1]
    syn = TE.exp_duplicates()["synergy_N6_h2"]
    assert syn[0]["marginal_add_A"] < syn[-1]["marginal_add_A"]


def test_e1_same_zone_can_differ_in_future_behaviour():
    states = ["a", "b", "WIN", "LOSE"]
    trans = {"a": [("use", None, "WIN")], "b": [("use", None, "LOSE")]}
    term = {"WIN": "win", "LOSE": "lose", "a": None, "b": None}
    part = EQ.partition_refinement(states, trans, term)
    assert part["a"] != part["b"]
    assert not EQ.outcome_equivalent(states, trans, term, "a", "b")


def test_e2_noop_loop_and_e3_productive_loop():
    lp = TM.loop_games()
    assert RG.solo(lp["noop"], "A")["win_prob"] == 0.0
    assert RG.solo(lp["gain"], "G0")["win_prob"] == 1.0
    assert RG.solo(lp["gain"], "G1")["win_prob"] == 1.0
    r = TE.exp_loops_and_equiv()
    assert r["noop_A_vs_LOSE_bisimilar"] is False
    assert r["gain_G0_vs_G1_bisimilar"] is False


def test_e5_sure_win_depends_on_opponent_model():
    r = TE.exp_lp_card()
    assert all(v["win_prob"] == 1.0 for v in r["solo_passive"].values())
    burn = r["burn_opponent"]
    assert burn["compare_s_t"]["t_dominates_s"] is True
    assert burn["compare_s_t"]["incomparable"] is False
    assert burn["interval_s"]["min"] < 1.0
    assert burn["interval_t"] == {"min": 1.0, "max": 1.0, "n": 1} or \
        burn["interval_t"]["min"] == 1.0


def test_e6_e8_information_limits():
    h = TE.exp_hidden_info()
    assert h["observed_best"] == 0.5
    assert h["prophet_best"] == 1.0
    assert h["prophet_exploits_hidden"]
    assert h["obs_key_shared"]


def test_e7_rename_preserving_rule_references():
    r = CX.exp_rename_preserving_rules()
    assert r["base"] == 1.0
    assert r["rename_rule_and_state"] == 1.0
    assert r["rename_state_only"] == 0.0
    assert r["invariant_iff_rule_refs_updated"]


def test_e9_flip_and_r2_flip():
    r = TE.exp_regime_flip()["model_flip"]
    assert r["combo_s_gt_t"] and r["beatdown_t_gt_s"] and r["hybrid_incomparable"]
    r2 = TE.exp_r2_fixed_deck()
    assert r2["flip_between_decks"]


def test_b8_available_resource_count_undefined():
    st = ST.empty_state()
    with pytest.raises(ST.NotDefinedError):
        ST.available_resource_count(st, 0)
