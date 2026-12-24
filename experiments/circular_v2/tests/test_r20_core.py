"""R20 core regression tests: probability, plans, execution, interference."""
import json
import math
from collections import Counter

from experiments.circular_v2.r19 import coverage as CV
from experiments.circular_v2.r19 import paths as P19
from experiments.circular_v2.r19 import validate_r18_core as V
from experiments.circular_v2.r20 import audit_common as AC
from experiments.circular_v2.r20 import v_contribution as VC
from experiments.circular_v2.r20 import paths
from experiments.circular_v2.r20 import plan_model, plan_runner, probability
from experiments.circular_v2.r20 import taxonomy as T


def _out(name):
    p = paths.OUT / name
    assert p.exists(), f"missing artifact {name}"
    return json.loads(p.read_text(encoding="utf-8"))


def test_probability_toy_and_denominators():
    toy = probability.toy_validation()
    assert toy["union_equals_bruteforce"] is True
    assert toy["exact_union_numerator"] == toy["brute_force_union"] == 22
    assert toy["p_static"] == round(22 / 28, 6)
    assert toy["p_policy_ordered"]["rate"] != toy["p_static"]
    assert toy["hidden_route_static"] < 1
    deck = Counter({c: 1 for c in range(1, 41)})
    t = {"tactic_id": "X", "clauses": [{"hand_min": {1: 1}}]}
    r = CV.CoverageEngine([t]).evaluate(deck)
    assert r["denominator"] == math.comb(40, 6)
    assert r["numerator"] == math.comb(39, 5)
    t2 = {"tactic_id": "Y", "clauses": [{"hand_min": {2: 1}}]}
    r2 = CV.CoverageEngine([t, t2]).evaluate(deck, per_tactic=True)
    assert r2["numerator"] < (r2["per_tactic"]["X"]["numerator"] +
                              r2["per_tactic"]["Y"]["numerator"])


def test_same_name_allocation_and_plan_object_dependencies():
    base = [c for c in range(1, 41)]
    pool = list(base) + [41, 42]
    for k in (0, 1, 2, 3):
        c = VC.adjust_exact(base, 1, k, pool, cap=3)
        assert sum(c.values()) == 40
        assert c.get(1, 0) == k
        assert all(v <= 3 for v in c.values())
    plans = _out("plans_db.json")["plans"]
    p = next(x for x in plans if x["tactic_id"] == "T_c337582ddf8d12bd")
    assert p["ops"] and p["variables"] and p["milestones"]
    assert len({o["route_index"] for o in p["ops"]}) == len(p["ops"])
    for op in p["ops"][:20]:
        assert "preconditions" in op and "refs" in op
        assert "provenance" in op and "future_vars" in op
        assert op["provenance"]["prompt_hash"] is None
    assert plan_model.plan_sha(p) == p["plan_sha256"]
    parsed = plan_model.parse_label("select:c42141493@p1:2:3", 1)
    assert parsed["cards"][0]["code"] == 42141493
    assert parsed["cards"][0]["loc"] == 2
    assert parsed["cards"][0]["seq"] == 3


def test_live_parametric_execution_and_cross_build_evidence():
    d = _out("cross_build_audit.json")
    s = d["summary"]
    assert s["n"] == 6 and s["raw_fail"] == 6 and s["raw_matches_r19"] == 6
    assert s["root_T1_win"] == 6 and s["root_T2_win"] == 6
    assert s["root_T3_win"] == 6 and s["instance_remap_win"] == 6
    assert all(c["variants"]["root_T1"]["verified"] for c in d["cases"])
    assert all(c["raw_semantic"]["ok"] is False for c in d["cases"])
    AC.init_worker()
    st = AC.state()
    cases = {c["case_id"]: c for c in V.load_cases()}
    tactic = next(t for t in st["tactics"]
                  if t["tactic_id"] == "T_c337582ddf8d12bd")
    spec, _meta, root = V.prepare(cases[tactic["case_id"]], st["corpus"])
    plan = st["plans"]["T_c337582ddf8d12bd"]
    r = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                             tier="T1", corpus=st["corpus"])
    assert r["ok"] and r["status"] == "WIN_CONFIRMED"
    assert (r["verified"] or {}).get("ok") is True


def test_validation_fp_are_winning_hands():
    d = _out("validation_fp_audit.json")
    assert d["summary"]["reconstructed"] == 6
    assert d["summary"]["plan_T1_win"] == 6
    assert d["summary"]["constraint_true_winning_hands"] == 6


def test_local_repair_budget_artifact():
    d = _out("repair_budget_study.json")
    assert d["n_cases"] == 6
    assert set(d["summary"]) == {"10", "30", "100", "400", "1500"}
    for k, s in d["summary"].items():
        assert s["n"] == 6
        assert 0 <= s["wins_via_repair"] <= 6
    for c in d["cases"]:
        assert "runs" in c and len(c["runs"]) == 5
        for run in c["runs"].values():
            assert "status" in run and "elapsed_sec" in run


def test_interference_artifact():
    d = _out("interference_r20.json")
    assert d["summary"]["n_scenarios"] == 7
    for sc in d["scenarios"]:
        for key in ("fixed_route", "parametric", "parametric_repair",
                    "full_search"):
            assert key in sc
            assert isinstance(sc[key]["win"], bool)
        assert "activations" in sc["parametric"]
        assert "divergence" in sc["fixed_route"]


def test_hidden_information_masking_live():
    from experiments.circular_v2.r16.turns import prefix_to_turn
    from experiments.circular_v2.r17.arena import ArenaRunner
    from experiments.circular_v2.r17.backend import shared_corpus_instance
    from experiments.circular_v2.r19 import fairness as F
    from experiments.circular_v2.r16 import decks
    corpus = shared_corpus_instance()
    spec, _ = decks.build_initial_state(
        str(P19.DECKS["user_yaosheng"]), str(P19.DECKS["user_zhanji"]),
        seed=5001, self_player=1)
    root = prefix_to_turn(spec, player=1, corpus=corpus)["prefix"]
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    try:
        obs = F.public_observation_strict(r.snapshot2(), 1)
        assert all(c.get("code") == 0 for c in obs["zones"]["0"]["hand"])
        assert len(obs.get("sm_digest", "")) == 40
        p = r.prompt()
        legal, _ = r.legal(p)
        _sp, views, orig = F.sanitize_prompt_legal(p, legal, 1)
        assert len(views) == len(legal)
        assert orig == list(range(len(legal)))
    finally:
        r.close()


def test_taxonomy_classes_and_evidence_layers():
    rec = {"matched": True, "direct": {"ok": True}}
    assert T.classify(rec) == "A"
    rec = {"matched": True, "direct": {"ok": False},
           "semantic": {"ok": True}}
    assert T.classify(rec) == "B"
    assert T.classify({"matched": True, "direct": {}, "semantic": {},
                       "local_replan": {"win": True, "verified_ok": True}}) \
        == "C"
    assert T.classify({"matched": True, "direct": {}, "semantic": {},
                       "plan_guided": {"win": True, "verified_ok": True}}) \
        == "D"
    assert T.classify({"matched": True, "direct": {}, "semantic": {},
                       "wrong_condition_confirmed": True}) == "E"
    assert T.classify({"matched": False, "search": {
        "win": True, "verified_ok": True}}) == "H"
    assert T.classify({"matched": False, "search": {}}) == "J"
    ev = _out("evidence.json")
    allowed = {"verified_instance", "verified_transfer",
               "verified_substitution", "empirical_generalization",
               "proven_domain", "invalidated", "unknown"}
    assert ev["n"] == 21
    for e in ev["evidence"]:
        assert e["status"] in allowed
        assert "score" not in e and "reliability_score" not in e
        assert "counts" in e and "rates" in e and "claims" in e
