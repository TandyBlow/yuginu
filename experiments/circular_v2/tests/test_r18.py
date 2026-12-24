"""R18 regression tests: parser payloads, public obs, ordering, testset."""
import copy

from experiments.circular_v2.r18 import goals as G
from experiments.circular_v2.r18 import info as I
from experiments.circular_v2.r18 import ordering as O
from experiments.circular_v2.r18 import planner as P
from experiments.circular_v2.r18 import routes_text
from experiments.circular_v2.r18 import tactics as T
from experiments.circular_v2.r18 import v2_features as VF
from experiments.circular_v2.r18 import verify_states as VS
from experiments.circular_v2.native_choices_extra import select_sum_choices


def _snap():
    return {
        "turn_player": 1, "turn_count": 2, "phase": 1,
        "lp": [8000, 8000], "deck_counts": [34, 34],
        "zones": {
            "0": {"hand": [{"code": 123456, "sequence": 0,
                            "position": 10}],
                  "mzone": [], "szone": [], "grave": [], "removed": [],
                  "extra": [{"code": 111, "sequence": 0, "position": 8}]},
            "1": {"hand": [{"code": 36521307, "sequence": 0,
                            "position": 10}],
                  "mzone": [{"code": 36521307, "sequence": 2,
                             "position": 1}],
                  "szone": [], "grave": [], "removed": [],
                  "extra": [{"code": 68934651, "sequence": 0,
                             "position": 8},
                            {"code": 85692042, "sequence": 1,
                             "position": 8}]},
        },
        "deck_order": [[], []],
        "normal_summon_activity": [0, 0],
        "activity": {}, "restrictions": {}, "chain": [],
        "atkdef": {"0": [], "1": [{"position": 1, "atk": 1500}]},
        "dyn_effects": {}, "player_effects": {}, "flags": {},
        "blocked_effects": {},
    }


def test_public_observation_own_extra_and_hidden():
    obs = I.public_observation(_snap(), 1)
    assert obs["zones"]["1"]["extra"][0]["code"] == 68934651
    assert obs["zones"]["0"]["extra"][0]["code"] == 0
    assert obs["zones"]["0"]["hand"][0]["code"] == 0
    assert obs["zones"]["1"]["hand"][0]["code"] == 36521307
    assert len(obs["sm_digest"]) == 40


def test_public_sm_digest_changes_with_sm_but_hidden_not_leak():
    s = _snap()
    s["player_effects"] = {"1": [[1012, 2058, 0]]}
    a = I.public_observation(s, 1)
    s2 = copy.deepcopy(s)
    s2["player_effects"] = {"1": [[1012, 2059, 0]]}
    b = I.public_observation(s2, 1)
    assert a["sm_digest"] != b["sm_digest"]
    assert I.public_digest(a) != I.public_digest(b)
    s3 = copy.deepcopy(s)
    s3["zones"]["0"]["hand"][0]["code"] = 999999
    assert I.public_digest(a) == I.public_digest(
        I.public_observation(s3, 1))


def test_state_key_full_vs_public():
    s = _snap()
    obs_pub = I.public_observation(s, 1)
    assert I.state_key(obs_pub, "public_info", 1) == \
        I.state_key(obs_pub, "public_info", 1)
    s2 = copy.deepcopy(s)
    s2["dyn_effects"] = {"x": [1]}
    assert I.state_key(I.public_observation(s2, 1), "public_info", 1) != \
        I.state_key(obs_pub, "public_info", 1)
    assert I.state_key(s2, "full", 1) != I.state_key(s, "full", 1)


def test_select_sum_payload_padding():
    p = {"acc": 3, "mode": 0, "min": 2, "max": 2, "must": [],
         "cards": [
             {"code": 11, "info": {"player": 1, "location": 1,
                                   "sequence": 0, "position": 8},
              "param": 1},
             {"code": 22, "info": {"player": 1, "location": 1,
                                   "sequence": 1, "position": 8},
              "param": 2},
             {"code": 33, "info": {"player": 1, "location": 1,
                                   "sequence": 2, "position": 8},
              "param": 3}]}
    choices = select_sum_choices(p)
    assert len(choices) == 1
    assert choices[0]["value"] == b"\x02\x00\x01"
    assert "select_sum:" in choices[0]["label"]


def test_goals_and_plan_optimistic_marked():
    obs = I.public_observation(_snap(), 1)
    res = G.evaluate_goals(obs, 1)
    assert res["primary"]["kind"] == "battle_damage"
    assert "optimistic_upper_bound" in res["primary"]
    assert res["primary"]["verified"] is False
    plan = P.reverse_plan(obs, 1, None)
    assert plan["provenance"]["extra"]
    assert plan["steps"]


def test_ordering_enables_extra_and_link_cost():
    obs = I.public_observation(_snap(), 1)
    # lv4 field + lv4 hand + rank4 xyz in extra -> enabling xyz
    m = VF.meta(36521307)
    assert O._enables_extra(obs, 1, None, m, True) >= 1
    # link cost subset uses ratings: only one link-1 on field -> need 1
    cost = O._link_cost(obs, 1, {"level": 1})
    assert cost == 1500.0
    ch = {"label": "select:c36521307@p1:1:0", "cards": [{"code": 36521307}]}
    prompt = {"name": "SELECT_CARD", "cards": [
        {"code": 36521307, "info": {"location": 1}}]}
    r = O._card_rank(ch, prompt, None, 1, obs)
    assert r > 0


def test_routes_text_smoke():
    route = [{"label": "activate:c36521307:2:0", "pt": "SELECT_IDLECMD",
              "player": 1},
             {"label": "to_bp", "pt": "SELECT_IDLECMD", "player": 1}]
    txt = routes_text.route_to_chinese(route)
    assert "斩机 圆武" in txt and "进入战斗阶段" in txt


def test_coverage_probability():
    deck = [1, 1, 2, 3, 4, 5]
    assert T.coverage_probability(deck, [1], 5) > 0.9
    assert T.coverage_probability(deck, [999], 5) == 0.0


def test_verify_states_small():
    out = VS.run_verify_states(min_states=8, min_checks=40, max_seconds=20)
    assert out["distinct_states"] >= 8
    assert out["continuation_checks"] >= 40
    assert not out["restore_failures"]
    assert out["digest_audit"]["own_extra_codes_visible"] is True


def test_testset_answer_isolation():
    import json
    from pathlib import Path
    base = Path("experiments/circular_v2/r18_results")
    q = base / "testset_queries.json"
    a = base / "testset_answers.json"
    if not q.exists() or not a.exists():
        return
    queries = json.loads(q.read_text(encoding="utf-8"))
    answers = json.loads(a.read_text(encoding="utf-8"))
    assert queries["n"] >= 20
    assert answers["n"] >= 20
    for case in queries["cases"]:
        for key in ("route", "win", "independent_replay"):
            assert key not in case
    for cid, ans in answers["answers"].items():
        assert ans["verified"] is True
        assert ans["independent_replay"]["ok"] is True
        assert ans["invariants"]["lp_8000"] is True
