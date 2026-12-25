import json

from experiments.circular_v2.r257 import cases_common as C, engine_lab as EL
from experiments.circular_v2.r257 import paths as P


def _case_dicts():
    out = {}
    for f in sorted((P.OUT / "cases").glob("*.json")):
        if f.name in ("summary.json", "d7_copy_marginals.json"):
            continue
        out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    return out


def test_saved_case_records_all_verified():
    summary = json.loads((P.OUT / "cases" / "summary.json").read_text(encoding="utf-8"))
    assert summary["all_verified"] is True
    cases = _case_dicts()
    assert len(cases) >= 25
    for name, d in cases.items():
        assert d["ok"], name
        assert d["engine_verification"], name
        assert d["checks"] and all(d["checks"].values()), name
        if name != "d6_effect_negated_no_witch":
            assert d["unused_script"] == [], name


def test_case_negation_classification():
    c = _case_dicts()
    assert c["d6_summon_negated"]["negations"]["summon_negated"]
    assert not c["d6_summon_negated"]["negations"]["activation_negated"]
    assert not c["d6_activation_negated_spell"]["negations"]["summon_negated"]
    assert c["d6_activation_negated_spell"]["negations"]["activation_negated"]
    assert c["d6_effect_negated_no_witch"]["negations"]["effect_negated"]
    assert not c["d6_effect_negated_no_witch"]["negations"]["activation_negated"]
    assert c["d6_red_reboot_negates_witch"]["checks"]["witch_activation_negated"]
    assert c["d6_solemn_strike_triggers_witch"]["checks"]["opp_hand_destroyed"]


def test_case_key_state_facts():
    c = _case_dicts()
    mz = c["d4_super_factorial"]["final_state"]["zones"]["0"]["mzone"]
    lap = next(e for e in mz if e["code"] == 88021907)
    assert [o.get("code") if isinstance(o, dict) else o
            for o in lap["overlays"]] == [17946349, 16360142]
    assert c["d3_heatsoul_lp1000_selfloss"]["final_state"]["lp"][0] == 0
    atk = c["d5_nekroz_decisive_armor"]["final_state"]["atkdef"]["0"][0]["atk"]
    assert atk == 4300
    assert 63899465 in c["d7_rescue_ace_combo"]["final_state"]["zones"]["0"]["hand"]
    assert 13173832 in c["d7_salamangreat_combo"]["final_state"]["zones"]["0"]["hand"]
    assert c["d2_field_empty_lp8000"]["final_state"]["lp"][1] == -1000


def test_live_engine_dead_hand_actions():
    res = EL.run_scenario(C.make_deck([14025912]), [14025912] * 5,
                          opp_hand=[89631139] * 5, opp_deck=[38339996] * 40,
                          script=[{"name": "SELECT_IDLECMD", "player": 0,
                                   "pass": True}], max_prompts=2,
                          label="live_d1_dead5")
    assert res["ok"], res.get("error")
    labels = res["trace"][0]["labels"]
    assert sum(1 for x in labels if x.startswith("sset:c14025912")) == 5
    assert not any(x.split(":")[0] in ("activate", "summon") for x in labels)
