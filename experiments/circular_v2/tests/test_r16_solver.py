"""R16 lethal solver, interference and next-turn threat tests."""
from functools import lru_cache

from experiments.circular_v2.r16.battle_cases import make_spec, card
from experiments.circular_v2.r16.battle_helpers import (
    BE, COMPULSORY, NEGATE_ATTACK, turn2)
from experiments.circular_v2.r16.interference import analyze_interference
from experiments.circular_v2.r16.lethal import find_lethal
from experiments.circular_v2.r16.lethal_order import order_choices
from experiments.circular_v2.r16.threat import analyze_next_turn_threat


@lru_cache(maxsize=None)
def _three_be():
    sp = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    return sp, turn2(sp), find_lethal(
        {"spec": sp, "prefix": turn2(sp)}, player=1, search_budget=20,
        information_mode="public_info")


def test_found_lethal_route_replays_with_battle_order():
    sp, _pre, res = _three_be()
    assert res["status"] == "FOUND_LETHAL" and res["lethal"]
    assert res["replay_check"]["ok"]
    attacks = [a["label"] for a in res["route"]
               if a["label"].startswith("attack:")]
    assert len(attacks) == 3
    assert res["conditions"]["information_mode"] == "public_info"
    assert res["search"]["decision_expansions"] <= 20


def test_budget_and_proven_no_lethal_statuses():
    sp = make_spec(mzone=[card(BE)])
    pre = turn2(sp)
    b = find_lethal({"spec": sp, "prefix": pre}, player=1, search_budget=1)
    assert b["status"] == "BUDGET_EXHAUSTED" and b["lethal"] is None
    sp2 = make_spec(mzone=[card(BE, 1, i) for i in range(2)])
    pre2 = turn2(sp2)
    n = find_lethal({"spec": sp2, "prefix": pre2}, player=1,
                    search_budget=60)
    assert n["status"] == "PROVEN_NO_LETHAL"
    assert n["conditions"]["exhaustive"] is True
    assert n["lethal"] is False


def test_choice_ordering_is_conservative():
    snap = {"lp": [8000, 3000], "atkdef": {"1": [
        {"sequence": 0, "atk": 3000, "defense": 2500, "position": 1}]}}
    legal = [
        {"label": "to_ep"}, {"label": "to_bp"},
        {"label": "attack:c1:0", "direct": False},
    ]
    ordered = order_choices(
        {"name": "SELECT_BATTLECMD"}, legal, snap, 1)
    assert ordered[0]["label"].startswith("attack:")
    legal2 = [{"label": "to_ep"}, {"label": "to_bp"}]
    ordered2 = order_choices(
        {"name": "SELECT_IDLECMD"}, legal2, snap, 1)
    assert ordered2[0]["label"] == "to_bp"
    naive = order_choices(
        {"name": "SELECT_IDLECMD"}, legal2, snap, 1, {"naive": True})
    assert naive == legal2


def test_one_interference_modes_and_replan():
    sp = make_spec(mzone=[card(BE)], opp_lp=3000,
                   opp_szone=[card(COMPULSORY, 0x0A, 0)])
    res = analyze_interference(
        {"spec": sp, "prefix": turn2(sp)}, player=1, budgets=(1,),
        fixed_policies=(), search_budget=30, replan_budget=10)
    modes = res["modes"]
    assert modes["A_decline"]["status"] == "FOUND_LETHAL"
    assert modes["B_one"]["status"] == "PROVEN_NO_LETHAL"
    assert modes["B_one"]["exhaustive"] is True
    assert res["distinctions"]["exists_route"] is True
    assert res["distinctions"]["robust_strategy_one_interference"] is False
    cases = res["replan_single"]["cases"]
    assert cases and all(c["status"] == "PROVEN_NO_LETHAL" for c in cases)


def test_next_turn_threat_negate_attack_stops_lethal():
    base = dict(self_player=0, lp=3000, opp_mzone=[card(BE)], opp_lp=8000)
    res = analyze_next_turn_threat(
        make_spec(szone=[card(NEGATE_ATTACK, 0x0A, 0)], **base),
        defender=0, budgets=(1,), fixed_policies=("activate",),
        search_budget=30, replan_budget=10, information_mode="public_info")
    assert res["status"] == "OK" and res["advance_status"] == "OK"
    assert res["modes"]["no_defense"]["status"] == "FOUND_LETHAL"
    assert res["modes"]["defender_policy_activate"]["status"] == (
        "PROVEN_NO_LETHAL")
    assert res["modes"]["defender_interference_1"]["status"] == (
        "PROVEN_NO_LETHAL")
    assert res["answers"]["opponent_has_lethal_if_ignored"] is True
    assert res["answers"]["opponent_lethal_vs_fixed_defense"] is False
    assert res["answers"]["stopping_interferences"]
