"""R20 audit, discovery, versioning, contribution and acceptance tests."""
import json
from collections import Counter

from experiments.circular_v2.r16 import decks
from experiments.circular_v2.r19 import paths as P19
from experiments.circular_v2.r20 import paths


def _out(name):
    p = paths.OUT / name
    assert p.exists(), f"missing artifact {name}"
    return json.loads(p.read_text(encoding="utf-8"))


def test_r19_repro_audit_definitions():
    d = _out("r19_repro_audit.json")
    assert d["manifest"]["all_ok"] is True
    assert d["counts"]["tactics_ok"] == 21
    assert d["counts"]["unique_route_digests"] == 21
    assert d["counts"]["constraint_clusters"] == 19
    assert d["cluster_id_determinism"]["deterministic"] is False
    assert d["validation_audit"]["n_rows"] == 312
    assert d["validation_audit"]["n_unique_inputs"] == 299
    assert d["validation_audit"]["duplicate_input_extra_rows"] == 13
    assert "conditional" in d["v_table_audit"]["zhanji"]["definition"]
    assert d["extraction_audit"]["affected_count"] == 2
    assert d["budget"]["expansions_max"] < 400


def test_paired_audit_predictions_and_diagnosis():
    d = _out("audit_predictions.json")
    assert d["n"] == 800 and d["n"] == len(d["records"])
    keys = {"matched", "direct", "semantic", "local_replan",
            "plan_guided", "search", "taxonomy", "win_confirmed",
            "per_tactic", "openings", "resources"}
    for r in d["records"]:
        assert keys <= set(r)
        assert r["openings"]["acceptance_matches_meta"] is True
        assert len(r["openings"]["acceptance_opening_6"]) == 6
        assert r["taxonomy"] in "ABCDEFGHIJKLM"
        if r.get("win_confirmed"):
            assert (r.get("H") or {}).get("n_verified_wins", 0) > 0
        assert r["resources"]["main_remaining_total"] + 6 == 40
    assert d["by_variant"]["yaosheng:free"]["corrected_matched"] == 33
    assert d["by_variant"]["zhanji:base"]["corrected_matched"] == 1
    assert d["higher_budget"]["selected"] == 16
    assert d["higher_budget"]["completed"] == 16
    assert d["b_reproducibility"]["n"] == 16
    assert d["b_reproducibility"]["category_match"] == 16
    assert d["b_reproducibility"]["status_match"] == 16
    diag = _out("diagnosis.json")
    assert len(diag["variants"]) == 8
    assert diag["zhanji_zero_summary"]["r19_wins_all_variants"] == 0
    assert "singleton_study" in diag["variants"]["yaosheng:singleton"]


def test_db_fix_discovery_and_versioning():
    diff = _out("db_fix_diff.json")
    assert diff["n_changed"] == 8
    disc = _out("discovery.json")
    assert disc["new_tactics_count"] == 15
    assert disc["compression"]["kept"] == 7
    assert disc["coverage"]["independent_new_pool_hands"] > 0
    assert disc["coverage"]["acceptance_yaosheng_free_matched_with_new"] > \
        disc["coverage"]["acceptance_yaosheng_free_matched_fixed"]
    for t in disc["new_tactics"]:
        assert sum(t["hand_min"].values()) <= 6
        assert t["plan"].get("ops")
    db1 = _out("tactics_db_fixed.json")
    db2 = _out("tactics_db_fixed_v2.json")
    db_final = _out("db_snapshots/db_final.json")
    ids1 = {t["tactic_id"] for t in db1["tactics"] if t.get("ok")}
    ids2 = {t["tactic_id"] for t in db2["tactics"] if t.get("ok")}
    assert len(ids1) == 21 and len(ids2) == 28
    assert len(db2["added_tactics"]) == 7
    assert {t["tactic_id"] for t in db_final["tactics"] if t.get("ok")}
    assert len(db_final["tactics"]) >= len(db2["tactics"])
    r19 = _out("optimization_rounds.json")
    assert len(r19["rounds"]) == 3
    for rnd in r19["rounds"]:
        assert rnd["db_start_sha256"] != rnd["db_end_sha256"] or \
            rnd["round"] > 1
        assert set(rnd["optimizer"]) == {
            "yaosheng_cap1", "yaosheng_cap2", "yaosheng_cap3",
            "zhanji_cap1", "zhanji_cap2", "zhanji_cap3"}
        for prof in ("yaosheng", "zhanji"):
            assert {"A_human", "B_r19", "C_r20", "D_ablate_top_tactic",
                    "E_old_r19_db"} <= set(rnd["controls"][prof])


def test_draw_randomness_seed_isolation_and_manifest():
    a, ma = decks.build_initial_state(
        str(paths.ROOT / paths.DECKS["user_yaosheng"]),
        str(paths.ROOT / paths.DECKS["user_zhanji"]), seed=5001,
        self_player=1)
    b, mb = decks.build_initial_state(
        str(paths.ROOT / paths.DECKS["user_yaosheng"]),
        str(paths.ROOT / paths.DECKS["user_zhanji"]), seed=5001,
        self_player=1)
    assert ma["expected_self_opening"] == mb["expected_self_opening"]
    openings = {tuple(
        decks.build_initial_state(
            str(paths.ROOT / paths.DECKS["user_yaosheng"]),
            str(paths.ROOT / paths.DECKS["user_zhanji"]), seed=s,
            self_player=1)[1]["expected_self_opening"])
        for s in range(5001, 5011)}
    assert len(openings) > 1
    r18 = {c["seed"] for c in json.loads(
        (P19.R18_OUT / "testset_queries.json").read_text(
            encoding="utf-8"))["cases"]}
    manifest = _out("acceptance_r20_frozen_manifest.json")
    r20_seeds = set()
    for row in manifest["variants"]:
        r20_seeds |= set(range(row["seed_start"], row["seed_end"] + 1))
    assert not (r20_seeds & set(range(5001, 5101)))
    assert not (r20_seeds & set(range(7101, 7401)))
    assert not (r20_seeds & set(range(9001, 9401)))
    assert not (r20_seeds & r18)
    man_r19 = json.loads(
        (P19.OUT / "acceptance_frozen_manifest.json").read_text(
            encoding="utf-8"))
    assert man_r19["seed_start"] == 5001


def test_per_card_contribution_v_ik():
    d = _out("v_contribution.json")
    assert d["cap"] == 3 and len(d["rows"]) >= 6
    for row in d["rows"]:
        assert set(row["v_by_k"]) == {"0", "1", "2", "3"}
        assert row["best_k"] in {0, 1, 2, 3}
        assert row["p_policy"] is not None and 0 <= row["p_policy"] <= 1
        assert row["p_found"] is not None and 0 <= row["p_found"] <= 1
        assert row["explanation_zh"]
        assert row["name"] in row["explanation_zh"]
        assert "delta1_pp" in row and "delta2_pp" in row and "delta3_pp" in row
        assert sum(row["v_static_counts"].values()) == 40
    assert "not a global proof" in d["domain"]


def test_r20_independent_acceptance_isolation():
    d = _out("validate_r20.json")
    man = d["manifest"]
    declared = sum(r["n_samples"] for r in man["variants"])
    assert d["n_total"] == declared == len(d["records"])
    assert d["n_total"] == 1000
    keys = {r["key"] for r in d["records"]}
    assert len(keys) == 14
    for row in man["variants"]:
        rs = [r for r in d["records"] if r["key"] == row["key"]]
        assert len(rs) == row["n_samples"]
        assert len({r["seed"] for r in rs}) == row["n_samples"]
    cats = Counter(r["category"] for r in d["records"])
    assert set(cats) <= {"win_confirmed", "proven_no_win",
                         "budget_exhausted", "protocol_unsupported",
                         "engine_error", "other_unknown"}
    assert "r20_free_vs_r19_free_yaosheng" in d["paired"]
    assert "r20_free_vs_human_yaosheng" in d["paired"]
    assert d["budget_sensitivity"] is not None
