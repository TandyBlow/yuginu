import json

from experiments.circular_v2.r257 import paths as P


def _rj(name):
    return json.loads((P.OUT / name).read_text(encoding="utf-8"))


def test_audit_handtrap_ranking():
    a = _rj("audit_r256.json")
    cards = a["handtraps"]["cards"]
    assert cards["14558127"]["pos"] == 21 and cards["14558127"]["part"] == 1
    assert cards["23434538"]["pos"] == 22 and cards["23434538"]["part"] == 1
    assert cards["67750322"]["pos"] == 9 and cards["67750322"]["part"] == 9
    assert cards["87988305"]["pos"] == 19 and cards["87988305"]["has_actions"]
    ctr = a["handtraps"]["counterfactual_replace_87988305_88240999_by_14558127_23434538"]
    assert ctr["ranked_keys_equal"] is True
    assert a["handtraps"]["top_k"] == 10
    top10 = [row[0] for row in a["handtraps"]["first10_recipients_non_capped"]]
    assert 14558127 not in top10 and 23434538 not in top10


def test_audit_single_search_startup_and_bricks():
    a = _rj("audit_r256.json")
    s = a["single_search_startup"]
    assert s["A_startup"] == 0.426861
    assert s["A_startup_without_search_tag"] == 0.337231
    assert s["search_only_contribution"] == 0.08963
    assert "search" in s["startup_tags"]
    b = a["bricks"]
    assert b["A_prob_any_brick"] == 0.0
    assert b["A_prob_no_tactic"] == 0.572979


def test_audit_part_b():
    a = _rj("audit_r256.json")["part_b"]
    assert a["route_duplicates"]["ratio"] == 1.1729
    assert a["route_duplicates"]["prob_hands_with_same_endpoint_repeat"] == 0.279831
    cc = a["copy_counts"]
    eq_rows = cc["equation"]["rows"]
    assert eq_rows[0]["vec"]["target"] == 0.097978
    assert eq_rows[3]["vec"]["target"] == 0.319806
    assert a["coverage_bias"]["human_main_copies_in_pool"] == 26
    assert a["coverage_bias"]["reported_handtrap_prob"] != \
        a["coverage_bias"]["handtrap_prob_if_impermanence_counted"]
    assert a["lexicographic"]["base"]["target"] == 0.319806


def test_compare_and_related_cards():
    c = _rj("compare_r256.json")
    assert c["agreements"]["A_B_C_handtrap_is_hypergeometric_over_sem_flag"]
    assert c["agreements"]["human_handtrap_undercounts_imperm"]
    assert c["decks"]["program_A"]["r257_physical"]["main_cards"] == 40
    rc = _rj("related_cards.json")
    b = rc["buckets"]
    assert b["summon_negators"]["count"] == 50
    assert b["activation_negators"]["count"] == 381
    assert b["effect_only_negators"]["count"] == 308
    assert b["trap_activation_negators"]["count"] == 234
    verified = {c for k in b for c, _n, _c in b[k]["engine_verified"]}
    assert {41420027, 49010598, 73642296, 40605147, 23002292, 14558127} <= verified
    assert rc["screening"]["filters"]["trigger_rule"]


def test_counterexamples_file():
    cx = _rj("counterexamples/counterexamples.json")
    assert cx["E7_rename_preserving_rules"]["invariant_iff_rule_refs_updated"]
    assert cx["E9_no_single_scalar_fit"]["combo_s_gt_t"]
    assert cx["E9_no_single_scalar_fit"]["beatdown_t_gt_s"]
    assert cx["E3_productive_loops"]["G0_vs_G1_bisimilar"] is False
