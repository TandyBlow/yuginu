"""Regression tests for R25.3 tactic compilation, probability and results."""
import json
from collections import Counter

from experiments.circular_v2.r253 import audit as AU
from experiments.circular_v2.r253 import common as CM
from experiments.circular_v2.r253 import correctness as CO
from experiments.circular_v2.r253 import deck as D
from experiments.circular_v2.r253 import paths as P
from experiments.circular_v2.r253 import sweep as SW
from experiments.circular_v2.r253 import tactic as T


def test_oracle_agreement():
    o = CO.oracle_checks()
    assert o["all_agree"]
    assert len(o["rows"]) >= 5
    assert all(r["weight_ok"] for r in o["rows"])


def test_edge_cases():
    e = CO.edge_checks()
    assert e["extra_none_status"] == T.UNKNOWN
    assert e["extra_empty_status"] == T.VIOLATED
    assert e["normal_ok_status"] == T.SATISFIED
    assert e["exhausted_status"] == T.VIOLATED
    assert e["support_missing_plan"] == 0
    assert e["support_missing_pattern"] == 91
    assert e["overlap_generic_specific"] > 0
    assert e["dup_t5_only_num"] == 120
    assert e["deck41_denominator"] == 749398
    assert e["zero_copy_num"] == 0
    assert e["db_unverified"] == []


def test_cache_count_change():
    db = CM.load_db()
    sw = CM.get_sweep(db["tactics"], CM.CLASS5, db["version"])
    a = sw.evaluate([3, 1, 2, 2, 3, 1, 0, 28])["numerator"]
    b = sw.evaluate([2, 3, 0, 0, 3, 0, 0, 32])["numerator"]
    assert a != b
    assert sw.evaluate([3, 1, 2, 2, 3, 1, 0, 28])["numerator"] == a
    assert a == 227619 and b == 133070


def test_grids_complete():
    g5 = P.read_json(P.ensure() / "grid5.json")
    g6 = P.read_json(P.ensure() / "grid6.json")
    assert g5["meta"]["n_rows"] == 16384
    assert g6["meta"]["n_rows"] == 65536
    xs5 = {tuple(r[f"x{i}"] for i in range(5)) for r in g5["rows"]}
    xs6 = {tuple(r[f"x{i}"] for i in range(6)) for r in g6["rows"]}
    assert len(xs5) == 1024 and len(xs6) == 4096
    assert all(int(r["denominator"]) == 658008 for r in g5["rows"])


def test_tactics_db():
    db = CM.load_db()
    assert len(db["tactics"]) == 31
    assert db["n_engine_verified"] == 31
    assert all(t["meta"]["engine_verified"] for t in db["tactics"])
    v0 = P.read_json(P.ensure() / "tactics_db_v0.json")
    it = P.read_json(P.ensure() / "tactics_db_iter_final.json")
    assert len(v0["tactics"]) == 4
    assert len(it["tactics"]) == 24
    assert all(t["meta"]["engine_verified"] for t in it["tactics"])


def test_exp_a_and_b():
    ea = P.read_json(P.ensure() / "results_exp_a.json")
    assert ea["n_configs"] == 1024
    assert ea["monotonicity"]["a1"]["decrease"] == 0
    assert ea["monotonicity"]["a2"]["decrease"] == 0
    assert ea["best_a2"]["num_a2"] == 318837
    assert ea["best_a2"]["slots_a2"] == 21
    assert ea["best_a1"]["num_a1"] == 308473
    eb = P.read_json(P.ensure() / "results_exp_b.json")
    le12 = next(e for e in eb["budgets"]
                if e["budget"] == 12 and e["mode"] == "le")
    assert le12["numerator"] == 227619 and le12["slots"] == 12
    assert le12["x"] == [3, 1, 2, 2, 3]
    assert le12["s_eq"] == 1 and le12["s_m"] == 0
    le8 = next(e for e in eb["budgets"]
               if e["budget"] == 8 and e["mode"] == "le")
    assert le8["numerator"] == 133070


def test_exp_c_local_nonnegative():
    ec = P.read_json(P.ensure() / "results_exp_c.json")
    assert ec["negative_local_deltas"] == []
    assert ec["interaction_count_feasible"] == 63
    assert ec["interaction_count_infeasible"] == 0
    # negative budget-constrained deltas demonstrate opportunity cost
    assert len(ec["negative_budget_deltas"]) > 0


def test_exp_d_three_rounds():
    ed = P.read_json(P.ensure() / "results_exp_d.json")
    assert len(ed["rounds"]) == 3
    assert ed["rounds"][0]["n_new_verified"] > 0
    assert ed["rounds"][1]["n_new_verified"] == 0
    assert ed["rounds"][2]["n_new_verified"] == 0
    assert ed["final_n_tactics"] == 24
    assert ed["overlap_iter_vs_full31"]["shared"] == 24
    for B in ("8", "12", "16", "20"):
        c = ed["compare"][B]
        assert c["p_iter"] == c["p_full31_independent"]
        assert c["p_iter"] >= c["p_v0_fixed"]


def test_exp_e_six_and_limits():
    ee = P.read_json(P.ensure() / "results_exp_e.json")
    sc = ee["six_candidate"]
    assert sc["budgets"]["12"]["best6"]["numerator"] == 228460
    assert sc["budgets"]["12"]["addon_selected"] is True
    assert sc["budgets"]["99"]["best6"]["numerator"] == 366291
    assert ee["lflist"]["lflist"]["pool"]["36521307"]["limit"] == 1
    assert ee["lflist"]["lflist"]["pool"]["17946349"]["limit"] == 3


def test_audit_and_correctness():
    a = P.read_json(P.ensure() / "results_audit.json")
    for name, r in a["enumeration"]["pairs"].items():
        assert r["total_ok"]
        assert r["fail_uncovered"] == 0
        assert r["total"] == r["orig_ok"] + r["fail_alt"]
    assert all(x["ok"] for x in a["engine"]["control_pair_plans"])
    assert all(x["ok"] for x in a["engine"]["counterexamples"])
    assert a["engine"]["reordered"][0]["ok"]
    c = P.read_json(P.ensure() / "results_correctness.json")
    assert c["all_ok"] is True


def test_engine_eval_present():
    p = P.ensure() / "results_engine_eval.json"
    assert p.exists()
    e = P.read_json(p)
    assert set(e["seeds"]) == {"calibration", "final_validation"}
    assert e["frozen_versions"]["full31"] == CM.load_db()["version"]
    assert e["engine_calls"] > 0
    for label, rec in e["seeds"].items():
        assert rec["n_per_deck"] == 100
        for name, s in rec["summary"].items():
            assert s["n"] == 100
            assert s["bounds"]["lower"] <= s["bounds"]["upper"]
