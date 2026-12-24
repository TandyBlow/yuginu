"""R16 directed real-engine battle protocol regression tests."""
from experiments.circular_v2.r16.battle_scenarios import HONEST, NEGATE_ATTACK
from experiments.circular_v2.tests.r16_battle_util import (
    _run, _kinds, _damage)


def test_direct_attack_and_three_blue_eyes_lethal():
    r = _run("direct_3000")
    assert _kinds(r, "attack")[0]["target"] is None
    assert _damage(r, 0) == [3000]
    b = _kinds(r, "battle")[0]
    assert (b["attacker_atk"], b["target_destroyed"]) == (3000, False)
    r = _run("three_blue_eyes_lethal")
    assert r["status"] == "WIN_SELF"
    assert (r["win_event"]["player"], r["win_event"]["reason"]) == (1, 1)
    assert len(_kinds(r, "attack")) == 3
    assert _damage(r, 0) == [3000, 3000, 3000]
    assert r["replay_consistency"]["ok"]


def test_attack_defense_piercing_equality_and_lower_attack():
    r = _run("attack_position_battle")
    b = _kinds(r, "battle")[0]
    assert (b["attacker_atk"], b["target_atk"]) == (3000, 2500)
    assert b["target_destroyed"] and not b["attacker_destroyed"]
    assert _damage(r, 0) == [500]
    r = _run("defense_position_attacked")
    b = _kinds(r, "battle")[0]
    assert b["target_destroyed"] and not b["attacker_destroyed"]
    assert _damage(r) == []
    r = _run("piercing")
    assert _damage(r, 0) == [900]
    b = _kinds(r, "battle")[0]
    assert b["attacker_atk"] == 1900 and b["target_destroyed"]
    r = _run("equal_atk_mutual_destruction")
    b = _kinds(r, "battle")[0]
    assert b["attacker_destroyed"] and b["target_destroyed"]
    assert _damage(r) == []
    r = _run("lower_atk_attacker_loses")
    b = _kinds(r, "battle")[0]
    assert b["attacker_destroyed"] and not b["target_destroyed"]
    assert _damage(r, 1) == [500]


def test_honest_damage_step_atk_change():
    r = _run("honest_damage_step")
    b = _kinds(r, "battle")[0]
    assert b["attacker_atk"] == 6000
    assert b["target_atk"] == 3000
    assert b["target_destroyed"]
    assert _damage(r, 0) == [3000]
    assert any(a["label"].startswith("chain:") and f"c{HONEST}" in a["label"]
               for a in r["actions"])


def test_target_removed_replay_and_attack_cancel():
    r = _run("target_removed_replay")
    atk = _kinds(r, "attack")
    assert len(atk) == 2
    assert atk[0]["target"] is not None and atk[1]["target"] is None
    assert _kinds(r, "battle")[0]["target_destroyed"] is False
    assert _damage(r, 0) == [3000]
    assert any(a["label"] == "yes:d30" for a in r["actions"])
    assert any(p["name"] == "SELECT_YESNO" and p["desc"] == 30
               for p in r["prompts"])
    assert 13039848 not in r["final_summary"]["grave"]["0"]
    assert any(e.get("code") == 13039848 and e["from"]["location"] == 4
               for e in r["zone_changes"])
    r = _run("attack_cancel")
    assert _kinds(r, "attack") == []
    assert _kinds(r, "battle") == []
    assert any(a["label"].startswith("cancel") for a in r["actions"])
    assert any(lab.startswith("attack:") for lab in r["prompts"][-1]["legal"])


def test_attack_negated():
    r = _run("attack_negated")
    assert len(_kinds(r, "attack_disabled")) == 1
    assert len(_kinds(r, "attack")) == 1
    assert _kinds(r, "battle") == []
    assert _damage(r) == []
    assert any(a["label"].startswith("chain:")
               and f"c{NEGATE_ATTACK}" in a["label"] for a in r["actions"])


def test_battle_destruction_trigger_and_multiple_attacks():
    r = _run("battle_destruction_trigger")
    b = _kinds(r, "battle")[0]
    assert b["attacker_atk"] == 1400 and b["target_atk"] == 1800
    assert b["attacker_destroyed"] and not b["target_destroyed"]
    assert _damage(r, 1) == [400]
    ss = _kinds(r, "spsummoning")
    assert ss and ss[0]["code"] == 4392470
    assert any(a["label"].startswith("yes") for a in r["actions"])
    r = _run("multiple_attacks")
    assert len(_kinds(r, "attack")) == 2
    assert [b["attacker_atk"] for b in _kinds(r, "battle")] == [1000, 1000]
    assert _damage(r, 0) == [1000, 1000]


def test_self_restrictions_and_first_turn_battle_rule():
    r = _run("cannot_direct_attack")
    assert _kinds(r, "attack") == []
    assert not any(lab.startswith("attack:")
                   for lab in r["prompts"][-1]["legal"])
    r = _run("acid_golem_no_attack")
    assert _kinds(r, "attack") == []
    assert not any(lab.startswith("attack:")
                   for lab in r["prompts"][-1]["legal"])
    assert _damage(r, 1) == [2000]
    r = _run("first_turn_no_battle")
    assert "to_bp" not in r["prompts"][-1]["legal"]
    r = _run("turn2_battle_available")
    assert "to_bp" in r["prompts"][-1]["legal"]
