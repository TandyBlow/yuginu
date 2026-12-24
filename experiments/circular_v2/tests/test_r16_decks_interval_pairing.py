"""R16 deck state, interval and paired-summary tests."""
import os

import pytest

from experiments.circular_v2.r16 import decks, deck_ops
from experiments.circular_v2.r16.battle_cases import make_spec, card
from experiments.circular_v2.r16.battle_helpers import BE, turn2
from experiments.circular_v2.r16.interval_real import (
    chance_self_check, evaluate_horizons)
from experiments.circular_v2.r16.paired_summary import summarize_pair


def test_real_40_card_opening_and_real_draw_reproducible():
    a = deck_ops.find_key("原神.ydk")
    b = deck_ops.find_key("耀圣.ydk")
    spec, meta = decks.build_initial_state(a, b, seed=3, self_player=1)
    assert len(spec["deck"]) == 40 and len(meta["expected_self_opening"]) == 5
    spec2, meta2 = decks.build_initial_state(a, b, seed=3, self_player=1)
    assert meta["self_main_order"] == meta2["self_main_order"]
    assert meta["opp_main_order"] == meta2["opp_main_order"]
    hands = decks.opening_hands(spec)
    assert hands["hands"][1] == meta["expected_self_opening"]
    assert hands["hands"][0] == meta["expected_opp_opening"]
    assert hands["draw_events"][0][0] == 0 and hands["draw_events"][0][1] == 5
    assert hands["draw_events"][1][0] == 1 and hands["draw_events"][1][1] == 5
    assert hands["first_prompt"] in ("SELECT_CHAIN", "SELECT_IDLECMD")
    # Non-40 original must be rejected for formal experiments.
    orig = os.path.join(decks.R5, "原神_45.ydk")
    if os.path.exists(orig):
        with pytest.raises(ValueError):
            decks.build_initial_state(orig, b, seed=3)


def test_second_player_draws_real_sixth_card():
    a = deck_ops.find_key("原神.ydk")
    b = deck_ops.find_key("耀圣.ydk")
    spec, _meta = decks.build_initial_state(a, b, seed=3, self_player=1)
    from experiments.circular_v2.r16.turns import prefix_to_turn
    adv = prefix_to_turn(spec, player=1, max_prompts=50)
    assert adv["status"] == "OK"
    # A normal first turn then turn switch must have produced a real draw.
    assert adv["state"]["turn_player"] == 1
    assert adv["prompts"] >= 1


def test_unselect_symmetry_prune_never_empties_legal_choices():
    from experiments.circular_v2.r16.battle_runner import run_directed
    from experiments.circular_v2.r16.policy import policy_greedy
    spec, _meta = decks.build_initial_state(
        deck_ops.find_key("原神.ydk"), deck_ops.find_key("耀圣.ydk"),
        seed=10, self_player=1)
    r = run_directed(spec, policy_greedy, opp_policy=policy_greedy,
                     max_turns=4, max_prompts=500, mode="v2")
    assert r["status"] != "NO_LEGAL"
    assert r["replay_consistency"]["ok"]


def test_chance_and_interval_bounds():
    chk = chance_self_check()["chance_interval_check"]
    assert chk["full_win_U"] == 0.5
    assert chk["partial_win"] == [0.5, 1.0]
    s3 = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    h3 = evaluate_horizons(s3, prefix=turn2(s3), player=1, horizons=(1, 2),
                           budget_nodes=10, information_mode="public_info")
    assert h3["horizons"]["1"]["complete"] is True
    assert h3["horizons"]["1"]["win_by_T"] == 1.0
    assert h3["horizons"]["1"]["future_win_interval"] == [1.0, 1.0]
    s2 = make_spec(mzone=[card(BE, 1, i) for i in range(2)])
    h2 = evaluate_horizons(s2, prefix=turn2(s2), player=1, horizons=(1,),
                           budget_nodes=10, information_mode="public_info")
    t1 = h2["horizons"]["1"]
    assert t1["complete"] is False
    assert t1["win"] == [0.0, 1.0]
    assert t1["win_by_T"] is None
    assert t1["search_unknown"] > 0


def test_paired_summary_keeps_unknowns_in_bounds():
    pair = {"name": "p", "note": "n", "base_deck": "a", "mod_deck": "b",
            "opp_deck": "c"}
    def sample(seed, bs, ms):
        def side(status):
            return {
                "rollout": {"status": status, "replay_ok": True,
                            "fallback_scripts": []},
                "current_lethal": {"status": "BUDGET_EXHAUSTED"},
                "interference_one": {"status": "BUDGET_EXHAUSTED"},
                "next_turn_threat": {"status": "BUDGET_EXHAUSTED"},
            }
        return {"seed": seed, "base": side(bs), "mod": side(ms)}
    samples = [
        sample(1, "WIN_SELF", "WIN_SELF"),
        sample(2, "TURN_LIMIT", "WIN_SELF"),
        sample(3, "WIN_OPP", "WIN_OPP"),
        sample(4, "TURN_LIMIT", "WIN_OPP"),
    ]
    s = summarize_pair(pair, samples)
    d = s["paired_win_rate_diff"]
    assert s["base"]["wins"] == 1 and s["mod"]["wins"] == 2
    assert s["base"]["continues"] == 2 and s["base"]["unknowns"] == 0
    assert d["known_pairs"] == 2 and d["incomplete_pairs"] == 2
    assert d["observed_mod_minus_base"] == 0.0
    assert d["lower_bound"] == -0.5 and d["upper_bound"] == 0.5
    assert s["change_count"] >= 2
