"""Route model, equivalence, virtual oracle and endpoint answer tests."""
from experiments.circular_v2.r25101 import endpoint as EP
from experiments.circular_v2.r25101 import route_match as RM
from experiments.circular_v2.r25101 import route_model as RO
from experiments.circular_v2.r25101 import virtual_oracle as VO


def _route(rid, rv, caps, zones=None, steps=None):
    base = {"opening_slots": 1, "typed_slots": 0, "fixed_opening_cards": 1,
            "normal_used": False, "discard_count": 0,
            "deck_component_cards": 3, "extra_component_distinct": 2,
            "lock_count": 0, "external_steps": 0, "hand_remaining": 1,
            "field_count": 1, "grave_count": 0, "banished_count": 0}
    base.update(rv)
    return {"route_id": rid, "resource_vector": base,
            "capability_predicates": sorted(caps),
            "final_zones": zones or {"field": {"1": 1}},
            "steps": steps or []}


def test_dominance_and_tradeoff():
    a = _route("a", {"normal_used": True, "opening_slots": 2},
               ["field:1", "grave:2"])
    b = _route("b", {"normal_used": False, "opening_slots": 1},
               ["field:1"])
    assert not RO.dominates(b, a)
    assert not RO.dominates(a, b)
    c = _route("c", {"normal_used": False, "opening_slots": 1},
               ["field:1", "grave:2"])
    assert RO.dominates(c, a)
    assert RO.dominates(c, b)
    pd = RO.pareto_front([a, b, c])
    assert [r["route_id"] for r in pd["front"]] == ["c"]


def test_equivalence_levels():
    e0 = _route("e0", {}, ["field:1"], {"field": {"1": 1}})
    assert RO.equivalence_level(e0, e0)["level"] == "E0"
    e1 = _route("e1", {}, ["field:1"],
                {"field": {"1": 1}, "banished": {"9": 1}})
    assert RO.equivalence_level(e0, e1)["level"] == "E1"
    e5 = _route("e5", {}, ["field:1", "field:2"],
                {"field": {"1": 1, "2": 1}})
    assert RO.equivalence_level(e0, e5)["level"] == "E5"
    miss = _route("miss", {}, ["field:1", "grave:2"],
                  {"field": {"1": 1}, "grave": {"2": 1}})
    assert RO.equivalence_level(miss, e0)["level"] == "NONE"


def test_compare_axes_and_caps():
    orig = _route("orig", {"normal_used": True, "opening_slots": 2},
                  ["field:1", "grave:2"])
    new = _route("new", {"normal_used": False, "opening_slots": 1},
                 ["field:1", "discarded:9"])
    c = RO.compare_routes(orig, new)
    assert "opening_slots" in c["axes_better"]
    assert "normal_used" in c["axes_better"]
    assert "grave:2" in c["caps_lost"]
    assert "discarded:9" in c["caps_gained"]


def test_route_match_identity_mapping():
    assert RM.map_cid(1, {1: 2}) == 2
    assert RM.map_cid(2, {1: 2}) == 2
    assert RM.map_cid(None, {1: 2}) is None
    assert RM.map_list([1, None, 3], {1: 4}) == [4, None, 3]


def test_virtual_oracle_all_pass():
    res = VO.run()
    assert res["n_cases"] == 15
    assert res["passed"] == 15
    for c in res["cases"]:
        assert c["match"], c


def test_endpoint_answers_count():
    ans = EP.answer_15(None, {}, {})
    assert len(ans) == 15
    assert [a["q"] for a in ans] == list(range(1, 16))
