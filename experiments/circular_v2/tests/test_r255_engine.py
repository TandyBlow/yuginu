from experiments.circular_v2.r255 import counterfactual as CF
from experiments.circular_v2.r255 import planner as PL, synthesize as SY


def test_foolish_to_shaddoll_engine_and_counterfactual():
    uni = [81439173, 30328508, 4939890]
    r = PL.plan_from_start([81439173], uni, {
        "max_depth": 3, "max_states": 120, "max_plans": 4, "target_cap": 3})
    hits = []
    for p in r["plans"]:
        if len(p["steps"]) < 2:
            continue
        v = SY.verify_plan(p)
        if v["ok"]:
            hits.append(v)
    assert hits, "no engine-verified two-step Foolish line"
    v = hits[0]
    assert v["level"] == "T5" and v["status"] == "engine_verified"
    checks = v["tactic"]["engine"]["checks"]
    assert checks and all(checks.values())
    assert len(v["compile"]["deck"]["main"]) == 40
    assert max(v["compile"]["deck"]["main"].count(c)
               for c in set(v["compile"]["deck"]["main"])) <= 3
    cf = CF.counterfactual_suite(v)
    assert cf["removal"]["confirmed"] is True


def test_firefighter_chain_engine_verified():
    uni = [38339996, 64612053, 85087012]
    r = PL.plan_from_start([38339996], uni, {
        "max_depth": 4, "max_states": 260, "max_plans": 14, "target_cap": 2})
    verified = []
    for p in r["plans"]:
        if len(p["steps"]) < 2:
            continue
        v = SY.verify_plan(p)
        if v["ok"]:
            verified.append(v)
    assert verified, "no engine-verified Firefighter line"
    ok = [v for v in verified
          if 64612053 in (v["tactic"]["cards"] or ())]
    assert ok, "verified lines never used the Fighter component"
    cf = CF.counterfactual_suite(ok[0])
    assert cf["removal"]["confirmed"] is True


def test_engine_failure_is_classified_not_success():
    p = {"cards": [81439173, 30328508], "steps": [
        {"op": "activate", "card": 81439173, "effect": 1,
         "search": [], "targets": [], "costs": []}],
         "outcomes": [], "payoffs": ["send_to_grave"], "deps": [],
         "external": [], "support": [], "support_log": [], "hand_init": [],
         "zones": {}}
    v = SY.verify_plan(p, run_engine=False)
    assert v["ok"] is False and v["status"] == "plan"
