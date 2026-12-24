"""R22 P0 regressions: exact paired stats and attack restriction rules."""
import json
import math
from pathlib import Path

from experiments.circular_v2 import attack_rules as AR
from experiments.circular_v2.r22 import stats as ST

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/circular_v2/r22_results"


def _load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_mcnemar_exact_small_values():
    assert ST.mcnemar_exact_two_sided(14, 0) == 2 * 0.5 ** 14
    assert ST.mcnemar_exact_two_sided(0, 14) == 2 * 0.5 ** 14
    assert abs(ST.mcnemar_exact_two_sided(14, 0) - 0.0001220703125) < 1e-12
    assert ST.mcnemar_exact_two_sided(5, 5) == 1.0
    assert ST.mcnemar_exact_two_sided(0, 0) == 1.0
    assert ST.mcnemar_exact_two_sided(8, 0) == 0.0078125
    assert ST.mcnemar_exact_two_sided(3, 2) == 1.0
    assert ST.mcnemar_exact_two_sided(1, 1) == 1.0
    assert ST.mcnemar_exact_two_sided(0, 9) == 2 * 0.5 ** 9
    ms = ST.mcnemar_from_sets({1, 2, 3}, {2, 3, 4})
    assert (ms["a_only"], ms["b_only"]) == (1, 1)
    assert ms["mcnemar_exact_p"] == ST.mcnemar_exact_two_sided(1, 1)


def test_holm_and_zero_denominator():
    adj = ST.holm_adjust([("a", 0.01), ("b", 0.04), ("c", 0.2)])
    assert abs(adj["a"] - 0.03) < 1e-12
    assert abs(adj["b"] - 0.08) < 1e-12
    assert abs(adj["c"] - 0.2) < 1e-12
    assert ST.mcnemar_exact_two_sided(0, 0) == 1.0


def test_r21_audit_reproduces_bug_and_corrects_key_row():
    d = _load("r21_statistics_corrected.json")
    acc, rev = d["acceptance"], d["revaluation"]
    assert acc["audit"]["n_pairs"] == 168
    assert rev["n_pairs"] == 318
    assert acc["audit"]["n_bug_matches_stored"] == 168
    assert rev["n_bug_matches_stored"] == 318
    assert all(v == 0 for v in acc["audit"]["duplicates"].values())
    assert acc["audit"]["pairing_mismatch"] == []
    for r in acc["rows"] + rev["rows"]:
        assert r["bug_matches_stored"] is True
        bug = ST.mcnemar_exact_two_sided(r["a_only"],
                                         r["a_only"] + r["b_only"])
        assert abs(bug - r["reproduced_bug_p"]) < 1e-9
        corr = ST.mcnemar_exact_two_sided(r["a_only"], r["b_only"])
        assert abs(corr - r["correct_p"]) < 1e-9
    row = next(r for r in acc["rows"]
               if r["pair"] ==
               "yaosheng_r19_free__vs__yaosheng_r20_free"
               and r["mode"] == "P5_online")
    assert (row["a_wins"], row["b_wins"]) == (88, 102)
    assert (row["a_only"], row["b_only"]) == (54, 68)
    assert row["stored_p"] == 0.0
    assert abs(row["correct_p"] - 0.2390888124769147) < 1e-9
    assert row["holm_correct_p_family_mode"] > 0.9
    man = d["manual_checks"]
    assert man["is_two_sided"] is True
    assert man["repeat_records_duplicate_count"] == 0
    assert man["seed_unit_is_paired_seed_not_engine_action"] is True


def test_attack_restriction_counterexample_artifact():
    a = _load("attack_restriction_counterexample.json")
    assert a["ok"] is True
    assert a["opp_lp"] == 1200
    assert a["attack_options"] == ["attack:c36521307:2"]
    assert a["old_field_attack"] == 1500 and a["old_verified"] is True
    ns = a["new_attack_summary"]
    assert ns["cap"] == 500 and ns["safe"] == 0
    assert ns["player_announce"] is True
    assert ns["n_attackers"] == 1
    assert ns["attackers"][0]["code"] == 36521307
    assert ns["attackers"][0]["atk"] == 500
    assert ns["attackers"][1]["can_attack"] is False
    assert a["new_goal"]["verified"] is False
    assert a["new_goal"]["verified_lower_bound"] == 0
    assert a["new_goal"]["basis"]["field_atk"] == 500
    assert a["public_attack_state"] == ns


def test_attack_summary_engine_codes_and_safe_cap():
    base = {
        "zones": {"1": {"mzone": [
            {"code": 1, "sequence": 0, "fid": 10},
            {"code": 2, "sequence": 1, "fid": 11},
        ]}},
        "atkdef": {"1": [
            {"sequence": 0, "atk": 1000, "defense": 1000, "position": 1},
            {"sequence": 1, "atk": 1500, "defense": 1500, "position": 1},
        ]},
        "player_effects": {"1": []},
        "dyn_effects": {},
    }
    s = AR.attack_summary(base, 1)
    assert s["cap"] == 2500 and s["safe"] == 2500
    assert s["n_attackers"] == 2
    pe = json.loads(json.dumps(base))
    pe["player_effects"]["1"] = [[85, 2, 2]]
    s = AR.attack_summary(pe, 1)
    assert s["player_blocked"] is True and s["cap"] == 0
    ann = json.loads(json.dumps(base))
    ann["player_effects"]["1"] = [[86, 2, 2]]
    s = AR.attack_summary(ann, 1)
    assert s["player_announce"] is True
    assert s["cap"] == 1500 and s["safe"] == 0
    nd = json.loads(json.dumps(base))
    nd["dyn_effects"] = {"11": [[73, 2, 4, 0, 2], [194, 2, 4, 0, 2]]}
    s = AR.attack_summary(nd, 1)
    a1 = next(x for x in s["attackers"] if x["fid"] == 11)
    assert a1["can_direct"] is False and a1["can_attack"] is True
    assert a1["extra_attack"] == 1
    assert s["cap"] == 1000 and s["safe"] == 1000
    # Direct-attack-only restriction still leaves non-direct attack possible.
    assert AR.field_attack_cap(nd, 1) == (1000, 2)
    assert AR.field_safe_attack(nd, 1) == 1000
