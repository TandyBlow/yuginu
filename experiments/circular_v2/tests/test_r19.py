"""R19 tests: validation, fairness, tactics, coverage, optimizer, acceptance."""
import copy
import json
import math
from collections import Counter

import pytest

from experiments.circular_v2.r16 import decks
from experiments.circular_v2.r19 import (acceptance, baseline_core,
                                         constraint_validate, coverage,
                                         coverage_incremental, fairness,
                                         fairness_experiment, optimizer,
                                         paths, substitutes, tactic_db,
                                         validate_r18_core)
from experiments.circular_v2.r19.coverage_match import hand_clause_ok


def test_r19_r18_freeze_and_matrix():
    names = set(validate_r18_core.CONFIGS)
    assert {"raw_dfs", "H1_v2_order", "H1_no_v2_order_r16"} <= names
    assert (80, 2.0) in validate_r18_core.BUDGET_STEPS
    assert paths.read_json(paths.OUT / "r18_freeze.json")


def test_r19_fairness_canonical_labels_and_masking():
    assert fairness.canonical_label("chain:1:c123:d9:2:3") == \
        "chain:c123:d9:2:3"
    assert fairness.canonical_label("chain:0:c123:d9:2:3") == \
        "chain:c123:d9:2:3"
    assert fairness.canonical_label("select:c123@p1:2:4") == \
        "select:c123@p1:2"
    assert fairness.canonical_label("activate:c123:2:1:d9") == \
        "activate:c123:2:*:d9"
    prompt = {"cards": [{"code": 123, "player": 1, "location": 1,
                         "sequence": 0},
                        {"code": 999, "player": 0, "location": 2,
                         "sequence": 0}]}
    legal = [{"label": "select:c123@p1:1:0",
              "cards": [{"code": 123, "player": 1, "location": 1,
                         "sequence": 0}]}]
    _sp, views, orig = fairness.sanitize_prompt_legal(prompt, legal, 1)
    assert views[0]["label"].endswith(":1:*")
    assert orig == [0]


def test_r19_fairness_hidden_surface_audit():
    a = fairness_experiment.hidden_surface_audit()
    assert a["opponent_facedown_szone_code_visible_r18"] is True
    assert a["opponent_facedown_szone_code_visible_strict"] is False
    assert a["own_deck_sequence_in_legal_r18"] != a["own_deck_sequence_after_mask"]
    assert "strict" in a["verdict"].lower()


def test_r19_baseline_classification_and_stats():
    base = {"search": {"found": False, "replay_ok": False,
                       "replay_win": None, "status": "BUDGET_EXHAUSTED"}}
    assert baseline_core.classify(base) == "budget_exhausted"
    win = {"search": {"found": True, "replay_ok": True,
                      "replay_win": {"status": "WIN_SELF"},
                      "status": "FOUND_LETHAL"}}
    assert baseline_core.classify(win) == "win_confirmed"
    lo, hi = paths.wilson(3, 10)
    assert 0 <= lo <= 0.3 <= hi <= 1
    d = paths.paired_diff_ci([1, 0, 1], [0, 0, 1])
    assert d["a_only"] == 1 and d["b_only"] == 0 and d["n"] == 3


def test_r19_tactic_db_schema_and_provenance():
    db = paths.read_json(paths.OUT / "tactics_db.json")
    assert db["n"] == 21 and db["ok"] == 21
    t = db["tactics"][0]
    for key in ("tactic_id", "clauses", "hand_min", "deck_min", "extra_min",
                "random_required", "provenance", "dependencies", "plan"):
        assert key in t
    assert t["dependencies"]["operated_initial_hand"] is not None
    assert t["dependencies"]["indispensable_to_order"] == t["hand_min"]
    assert any(p["atom"] == "hand_min" for p in t["provenance"])


def test_r19_subset_minimal_and_alternatives():
    from experiments.circular_v2.r19.subset_experiment import _minimal_masks
    assert _minimal_masks([0b111, 0b101, 0b011, 0b001]) == [0b001]
    p = paths.OUT / "subsets_D1_A_zhanji_vs_yaosheng_seed7.json"
    if p.exists():
        d = paths.read_json(p)
        assert d["summary"]["subsets"] == 64
        assert d["summary"]["verified_upper_bound_semantic"] is True
        assert d["summary"]["minimal"]["semantic"]
    alt = paths.OUT / "tactics_replanned.json"
    if alt.exists():
        ad = paths.read_json(alt)
        assert ad["n"] >= 2


def test_r19_substitutes_similarity_and_relation():
    assert substitutes.similarity(36521307, 36521307) == \
        substitutes.similarity(36521307, 36521307)
    assert substitutes.similarity(36521307, 16360142) > 0
    rec = {"old": 1, "candidate": 1, "semantic_ok": False,
           "local_replan": None}
    assert substitutes.relation_class(rec, 5.0) == "same_code"
    rec2 = {"old": 1, "candidate": 2, "semantic_ok": True,
            "local_replan": None}
    assert substitutes.relation_class(rec2, 1.0) == "equivalent_in_route"
    rec3 = {"old": 1, "candidate": 2, "semantic_ok": False,
            "local_replan": {"win": True}}
    assert substitutes.relation_class(rec3, 1.0) == \
        "substitute_after_local_replan"


def test_r19_constraint_validation_classes():
    t = {"tactic_id": "T", "hand_min": {}}
    assert constraint_validate._classify(True, True, {}, t) == "TP"
    assert constraint_validate._classify(False, True, {}, t) == "FN"
    assert constraint_validate._classify(False, False, {}, t) == "TN"
    assert constraint_validate._classify(
        True, False, {"reason": "no match for select:c123@p1:2:0"},
        t) == "FP_missing_hand_card"
    assert constraint_validate._classify(
        True, False, {"reason": "no match for select:c123@p1:16:3"},
        t) == "FP_route_or_other"
    assert constraint_validate._classify(
        True, False, {"reason": "x", "full_win": True},
        t) == "FP_route_failure"


def test_r19_exact_coverage_union_and_roles():
    deck = Counter({1: 4, 2: 4, 3: 32})
    ts = [{"tactic_id": "a", "hand_min": {1: 1}, "clauses": [
              {"hand_min": {1: 1}}]},
          {"tactic_id": "b", "hand_min": {2: 1}, "clauses": [
              {"hand_min": {2: 1}}]}]
    r = coverage.coverage_for_deck(ts, deck, per_tactic=True)
    assert r["numerator"] == math.comb(40, 6) - math.comb(32, 6)
    assert sum(v["numerator"] for v in r["per_tactic"].values()) > \
        r["numerator"]
    dm = [{"tactic_id": "d", "clauses": [
        {"hand_min": {}, "deck_min": {1: 1}}]}]
    r2 = coverage.coverage_for_deck(dm, deck)
    assert r2["numerator"] == math.comb(40, 6) - math.comb(36, 2)
    role = [{"tactic_id": "r", "clauses": [
        {"hand_min": {}, "hand_roles": [{"need": 1, "eligible": [1]}]}]}]
    r3 = coverage.coverage_for_deck(role, deck)
    assert r3["numerator"] == math.comb(40, 6) - math.comb(36, 6)
    rnd = [{"tactic_id": "x", "random_required": True,
            "clauses": [{"hand_min": {1: 1}}]}]
    assert coverage.coverage_for_deck(rnd, deck)["numerator"] == 0
    assert coverage.coverage_for_deck(rnd, deck, include_random=True)[
        "numerator"] > 0


def test_r19_incremental_coverage_and_stale():
    deck = Counter({1: 4, 2: 4, 3: 32})
    ts = [{"tactic_id": "a", "clauses": [{"hand_min": {1: 1}}]}]
    inc = coverage_incremental.IncrementalCoverage(ts, deck)
    base_num = inc.result["numerator"]
    out = inc.replace(1, 2)
    assert out["numerator"] == coverage.coverage_for_deck(
        ts, inc.deck)["numerator"]
    assert out["numerator"] != base_num
    with pytest.raises(coverage_incremental.StaleCacheError):
        inc.deck = Counter({2: 4, 3: 36})
        inc.replace(2, 1)
    inc.deck = Counter({1: 1, 2: 39})
    ts2 = [{"tactic_id": "d", "clauses": [
        {"hand_min": {}, "deck_min": {1: 1}}]}]
    inc2 = coverage_incremental.IncrementalCoverage(ts2, inc.deck)
    r = inc2.replace(1, 3)
    assert r["fallback"] == "full"
    assert r["numerator"] == coverage.coverage_for_deck(ts2, inc2.deck)[
        "numerator"]


def test_r19_optimizer_decks_and_vtable():
    od = paths.read_json(paths.OUT / "deck_optimization.json")["results"]
    names = {"zhanji": "zhanji", "yaosheng": "yaosheng"}
    for prof in names:
        for cap, suffix in ((3, "free"), (2, "cap2"), (1, "singleton")):
            p = paths.OUT / "decks" / f"{prof}_r19_{suffix}.ydk"
            assert p.exists()
            yd = decks.parse_ydk(str(p))
            cnt = Counter(yd["main"])
            assert len(yd["main"]) == 40
            assert max(cnt.values()) <= cap
            assert len(yd["extra"]) > 0
            assert f"{prof}_cap{cap}" in od
    vt = paths.read_json(paths.OUT / "v_table.json")
    for prof, v in vt.items():
        assert v["rows"]
        assert all(r["partition_matches_total"] for r in v["rows"])
    assert od["zhanji_cap3"]["best"]["numerator"] >= \
        od["zhanji_cap3"]["base"]["numerator"]
    assert od["yaosheng_cap3"]["best"]["numerator"] >= \
        od["yaosheng_cap3"]["base"]["numerator"]
    assert "branch_bound" in od["zhanji_cap3"]
    ts = [{"tactic_id": "r", "clauses": [{
        "hand_min": {1: 1}, "hand_roles": [{"need": 1, "eligible": [2]}]}]}]
    d = Counter({1: 4, 2: 4, 3: 32})
    exact = coverage.coverage_for_deck(ts, d)["numerator"]
    assert optimizer.coverage_upper_bound_numerator(ts, d) >= exact


def test_r19_acceptance_manifest_and_cli():
    m = paths.read_json(paths.OUT / "acceptance_frozen_manifest.json")
    assert m["n_samples"] >= 100
    assert m["seed_end"] - m["seed_start"] + 1 == m["n_samples"]
    assert m["files"]
    from experiments.circular_v2.r19 import run_r19
    p = run_r19.build_parser()
    a = p.parse_args(["optimize_deck", "--ydk", "x.ydk",
                      "--cap", "2", "--forbid", "1", "2",
                      "--fixed", "3:1", "--out-json", "o.json"])
    assert a.cap == 2 and a.forbid == ["1", "2"] and a.fixed == ["3:1"]
    a2 = p.parse_args(["discover_tactics", "--budget", "80"])
    assert a2.budget == 80
    if (paths.OUT / "acceptance.json").exists():
        ac = paths.read_json(paths.OUT / "acceptance.json")
        for prof in ("zhanji", "yaosheng"):
            assert "base" in ac["summary"][prof]["variants"]
            assert "paired" in ac["summary"][prof]
