import pytest

from experiments.circular_v2.r257 import actions as AC, equivalence as EQ
from experiments.circular_v2.r257 import events as EV, observe as OB
from experiments.circular_v2.r257 import regimes as RG, state as ST, toy_models as TM


def _snap():
    return {
        "turn_count": 1, "phase": 4, "turn_player": 0, "lp": [8000, 6500],
        "deck_counts": [30, 35], "chain": [],
        "normal_summon_activity": ["0"], "flags": {"0": {"can_spsummon": True}},
        "restrictions": {"0": {"cannot_ss": False}, "1": {"cannot_ss": False}},
        "blocked_effects": [],
        "zones": {
            "0": {"hand": [11, 12], "mzone": [{"code": 101, "position": 1,
                  "sequence": 0, "overlays": [{"code": 102}]}],
                  "szone": [{"code": 201, "position": 8, "sequence": 0}],
                  "grave": [31], "removed": [41], "extra": [51], "fzone": [61]},
            "1": {"hand": [21, 22], "mzone": [{"code": 103, "position": 1,
                  "sequence": 0}],
                  "szone": [{"code": 202, "position": 8, "sequence": 0}],
                  "grave": [32], "removed": [], "extra": [], "fzone": []},
        },
    }


def test_state_from_snapshot_and_validate():
    st = ST.from_snapshot(_snap())
    assert ST.validate_state(st) == []
    assert ST.card_counts_by_zone(st, 0)["hand"] == 2
    assert st["players"]["0"]["mzone"][0]["overlays"] == [102]
    assert ST.physical_card_count(st, "0") == (2 + 1 + 1 + 1 + 1 + 1 + 1 + 30)
    assert st["constraints"]["normal_summon_activity"] == ["0"]


def test_available_resource_count_not_defined():
    st = ST.from_snapshot(_snap())
    with pytest.raises(ST.NotDefinedError):
        ST.available_resource_count(st, 0)


def test_observation_masks_hidden_information():
    st = ST.from_snapshot(_snap())
    o0 = OB.observe(st, 0)
    assert o0["players"]["0"]["hand"] == [11, 12]
    assert o0["players"]["1"]["hand"] is None
    assert o0["players"]["1"]["hand_count"] == 2
    assert o0["players"]["1"]["szone"][0]["code"] is None
    assert o0["players"]["1"]["mzone"][0]["code"] == 103
    assert OB.observe(st, "public")["players"]["0"]["hand"] is None
    assert OB.observe(st, "omniscient")["players"]["1"]["hand"] == [21, 22]
    st2 = ST.from_snapshot(_snap())
    st2["players"]["1"]["hand"] = [21, 99]
    st2["players"]["1"]["szone"][0]["code"] = 999
    assert OB.observation_digest(OB.observe(st, 0)) == \
        OB.observation_digest(OB.observe(st2, 0))


def test_event_normalization_and_negation_classification():
    raw = [
        {"kind": "chain_activate", "code": 1, "controller": 0},
        {"kind": "chain_negated", "code": 2},
        {"kind": "chain_disabled", "code": 3},
        {"kind": "summoning", "code": 444},
        {"kind": "move", "code": 444, "from": {"location": 4},
         "to": {"location": 16}, "reason": 0},
    ]
    norm = EV.normalize(raw)
    assert [e["type"] for e in norm] == [
        "activate", "negate_activation", "negate_effect",
        "summon_attempt", "send_grave"]
    neg = EV.classify_negations(raw)
    assert neg["activation_negated"] and neg["effect_negated"]
    assert neg["summon_negated"] and 444 in neg["negated_codes"]
    raw_ok = [{"kind": "summoning", "code": 444},
              {"kind": "summoned"},
              {"kind": "move", "code": 444, "from": {"location": 4},
               "to": {"location": 16}}]
    assert not EV.classify_negations(raw_ok)["summon_negated"]


def test_action_parsing():
    labels = ["summon:c1:2:0", "mset:c1:2:0", "activate:c1:2:0:d9",
              "to_ep", "shuffle_hand"]
    assert AC.legal_action_count(labels) == 3
    assert AC.parse_label("to_ep").kind == "pass"
    a = AC.parse_label("activate:c1:2:0:d9")
    assert (a.kind, a.card, a.location, a.sequence, a.desc) == \
        ("activate", 1, "2", 0, "d9")
    c = AC.parse_label("chain:0:c7:d8:2:0", prompt="SELECT_CHAIN")
    assert (c.kind, c.actor, c.card, c.location, c.sequence, c.desc) == \
        ("activate", None, 7, "2", 0, "d8")


def test_bisimulation_refines_by_behaviour_not_zone_equality():
    states = ["s1", "s2", "t1", "t2", "WIN", "LOSE"]
    trans = {
        "s1": [("a", None, "WIN")],
        "s2": [("a", None, "LOSE")],
        "t1": [("b", None, "WIN")],
        "t2": [("a", None, "WIN")],
    }
    term = {"WIN": "win", "LOSE": "lose", "s1": None, "s2": None,
            "t1": None, "t2": None}
    part = EQ.partition_refinement(states, trans, term)
    assert part["s1"] == part["t2"]
    assert part["s1"] != part["s2"] and part["s1"] != part["t1"]
    assert not EQ.bisimilar(states, trans, term, "s1", "s2")


def test_toy_game_regime_values():
    games = TM.flip_games()
    assert RG.profile(games["combo"], "s") == [1.0]
    assert RG.profile(games["combo"], "t") == [0.0]
    assert RG.profile(games["beatdown"], "t") == [1.0]
    assert RG.compare(games["hybrid"], "s", "t")["incomparable"]
    iv = RG.interval(games["hybrid"], "s")
    assert (iv["min"], iv["max"]) == (0.0, 1.0)
    assert iv["n_opponent_strategies"] >= 2
    solo = TM.solo_games()
    assert RG.solo(solo, solo["starts"]["s"])["sure_win"]
    gain = TM.loop_games()["gain"]
    assert RG.solo(gain, "G0")["win_prob"] == 1.0
