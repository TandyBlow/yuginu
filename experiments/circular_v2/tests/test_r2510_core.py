"""R25.10 core regression tests: semantics, extra rules, P4, plans, engine."""
import json

from experiments.circular_v2.r2510 import virtual_cases as VC
from experiments.circular_v2.r2510 import paths as P, pool as PL, semantics as SM
from experiments.circular_v2.r2510 import extra as EX, deck_build as DB
from experiments.circular_v2.r2510 import engine_verify as EV, providers as PV


def test_virtual_six_cases_pruning_preserves_optimum():
    r = VC.run(max_depth=6)
    v = r["_verification"]
    assert v["all_equal"] is True
    assert v["positive_cases_positive"] is True
    assert v["no_gain_cycle_not_profitable"] is True
    assert v["path_valid"] is True
    assert r["1_lose_1_gain_3"]["exhaustive"]["best"] == 3
    assert r["5_profitable_cycle"]["exhaustive"]["best"] > 1
    assert r["6_cycle_no_gain"]["exhaustive"]["best"] == 1


def test_target_actions_semantics():
    acts = SM.build_actions(98567237)
    e1 = next(a for a in acts if a.get("eid") == "e1")
    e2 = next(a for a in acts if a.get("eid") == "e2")
    assert "HAND" in e1["zones"] and "SZONE" in e1["zones"]
    ops = [m["op"] for m in e1["moves"]]
    assert ops[:2] == ["search", "discard_effect"]
    assert e2["zones"] == ["GRAVE"]
    assert e2["costs"][0]["kind"] == "banish_self"
    assert e2["fusion"]["material_zones"] == ["HAND", "FIELD"]
    assert e1["hopt"] != e2["hopt"]


def test_extra_link_and_fusion_rules():
    pool = PL.load_pool("all")
    assert EX.parse_link_desc(2463794)["mode"] == "each"
    assert EX.parse_link_desc(49867899)["count_min"] == 2
    assert EX.parse_link_desc(1482001).get("blocked")
    assert EX.parse_link_desc(60303245).get("blocked")
    assert EX.summon_blocked(76821171)
    parts = EX._enrich_fusion_parts(28143384, [{"filter": {}}])
    assert parts and parts[0]["filter"].get("race_groups")
    assert "same_attr" in EX._fusion_desc_constraints(28143384)
    cons = EX._fusion_desc_constraints(69601012)
    assert "diff_race" in cons
    fiends = [{"cid": 2463794}, {"cid": 28803166}]
    assert EX._constraint_ok(pool, fiends, cons) is False


def test_filter_match_type_guards():
    assert SM.filter_match(2463794, {"level_eq": 1}) is False
    assert SM.filter_match(28803166, {"level_eq": 4}) is True
    assert SM.filter_match(2463794, {"race_groups": [
        {"names": [], "bits": 8}], "attr_groups": [{"names": [], "bits": 16}]})


def test_deck_build_coverage_and_plans():
    assert DB.hypergeom_at_least(3, 3) > DB.hypergeom_at_least(1, 1)
    assert DB.hypergeom_three(3, 6, 3) > 0
    p = P.OUT / "analysis.json"
    if not p.exists():
        return
    doc = json.load(open(p, encoding="utf-8"))
    plans = doc["plans"]["plans"]
    assert len(plans) == 5
    assert {x["plan"] for x in plans} == {
        "紧凑型", "多动点型", "高上限型", "抗干扰型", "跨主题型"}
    for plan in plans:
        assert plan["legality"]["total_le_40"] is True
        assert plan["legality"]["copy_limits_ok"] is True
    res = next(x for x in plans if x["plan"] == "抗干扰型")
    assert res.get("resilience_opening_coverage_3card", 0) > 0


def test_provider_demands_has_nodes():
    pool = PL.load_pool("all")
    doc = PV.derive_demands(pool, 98567237, max_depth=1, node_cap=30)
    assert doc["n_nodes"] >= 2
    roles = {n["role"] for n in doc["nodes"]}
    assert "search_target" in roles
    assert "discard_fodder" in roles


def test_saved_verified_route_replays_in_engine():
    p = P.OUT / "verified_routes.json"
    if not p.exists():
        return
    vr = json.load(open(p, encoding="utf-8"))
    ok = [r for r in vr if (r.get("engine_verify") or {}).get("ok")]
    assert ok
    pool = PL.load_pool("all")
    v = EV.verify_route(pool, ok[0])
    assert v["ok"] is True
    assert v["filler_independent"] is True
