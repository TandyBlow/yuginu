"""R16 win-condition, real-draw, replay and Lua/V2 differential tests."""
from experiments.circular_v2.tests.r16_battle_util import (
    _run, _kinds, _damage, _diff_key, _CASES)


def test_effect_damage_lp_recovery_deckout_and_special_victory():
    r = _run("effect_damage_lethal")
    assert r["status"] == "WIN_SELF"
    assert (r["win_event"]["player"], r["win_event"]["reason"]) == (0, 1)
    assert _damage(r, 1) == [800]
    r = _run("lp_recovery_no_heal")
    assert r["status"] == "WIN_OPP"
    assert (r["win_event"]["player"], r["win_event"]["reason"]) == (0, 1)
    assert _damage(r, 1) == [3000]
    assert r["final_summary"]["lp"] == [8000, 0]
    r = _run("lp_recovery_with_heal")
    assert r["win_event"] is None
    assert [(e["player"], e["amount"]) for e in r["lp_changes"]
            if e["kind"] == "recover"] == [(1, 600)]
    assert _damage(r, 1) == [3000]
    assert r["final_summary"]["lp"] == [8000, 600]
    r = _run("deck_empty_overdraw")
    assert r["status"] == "WIN_OPP"
    assert (r["win_event"]["player"], r["win_event"]["reason"]) == (0, 2)
    r = _run("special_victory_exodia")
    assert r["status"] == "WIN_SELF"
    assert (r["win_event"]["player"], r["win_event"]["reason"]) == (1, 16)
    draws = [e for e in _kinds(r, "draw") if e["player"] == 1]
    assert draws[-1]["codes"] == [33396948]


def test_mp2_after_battle_is_entered_from_real_prompt():
    r = _run("mp2_after_battle")
    assert r["status"] == "STOPPED"
    assert any(a["label"] == "to_m2" for a in r["actions"])
    assert any(e["kind"] == "new_phase" and e["raw"] == "0001"
               for e in r["events"])
    assert r["replay_consistency"]["ok"]


def test_real_draws_opponent_actions_and_two_full_turns():
    r = _run("opponent_turn_draw_actions")
    draws = _kinds(r, "draw")
    assert draws[0]["player"] == 0 and draws[0]["count"] == 5
    assert draws[1]["player"] == 1 and draws[1]["count"] == 5
    assert draws[2]["player"] == 1 and draws[2]["count"] == 1
    assert draws[2]["codes"] == [11091375]
    assert any(e["code"] == 97590747 for e in _kinds(r, "summoning"))
    assert len(_kinds(r, "attack")) == 1
    assert len(_kinds(r, "battle")) == 1
    r = _run("two_full_turns_real_draw")
    turns = [e["player"] for e in _kinds(r, "new_turn")]
    assert turns[:4] == [0, 1, 0, 1]
    draws = _kinds(r, "draw")
    assert any(d["player"] == 0 and d["count"] == 1 for d in draws)
    assert any(d["player"] == 1 and d["count"] == 1 for d in draws)
    assert len(_kinds(r, "attack")) >= 3
    assert len({e["attacker"]["player"] for e in _kinds(r, "attack")}) == 2


def test_all_v2_runs_replay_consistently_without_fallback():
    for name in _CASES:
        r = _run(name)
        assert r["replay_consistency"]["ok"], (name, r["replay_consistency"])
        assert r["fallback_scripts"] == [], (name, r["fallback_scripts"])


def test_lua_v2_differential_no_silent_fallback():
    names = ["piercing", "honest_damage_step",
             "battle_destruction_trigger", "attack_negated",
             "target_removed_replay", "lp_recovery_with_heal",
             "acid_golem_no_attack", "effect_damage_lethal",
             "special_victory_exodia"]
    for name in names:
        lua = _run(name, "lua")
        v2 = _run(name, "v2")
        assert lua["fallback_scripts"] == []
        assert v2["fallback_scripts"] == []
        assert _diff_key(lua) == _diff_key(v2), name
    assert any(e["code"] == 94192409
               for e in _kinds(_run("target_removed_replay", "v2"),
                               "chain_activate"))
