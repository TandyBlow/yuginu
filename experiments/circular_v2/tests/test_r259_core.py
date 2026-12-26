"""R25.9 core tests: composition math, pools, hand metrics, builder, engine."""
import json
from collections import Counter
from math import comb

from experiments.circular_v2.r259 import build_core as BC
from experiments.circular_v2.r259 import composition_rel as CR
from experiments.circular_v2.r259 import counterfactual_set as CF
from experiments.circular_v2.r259 import engine_play as EP
from experiments.circular_v2.r259 import handeval as HE, mixed_pools as MP
from experiments.circular_v2.r259 import oracle as OR, poolindex as PI
from experiments.circular_v2.r259 import poolpatch as PP, recipes as RC
from experiments.circular_v2.r258 import paths as P258


def test_oracle_all_match():
    o = OR.run_oracle()
    s = o["summary"]
    assert s["all_oracle_match"] is True
    assert s["three_way_only"] is True
    assert o["cases"]["independent_strong"]["has_joint_gain"] is False
    assert o["cases"]["supply_chain"]["has_joint_gain"] is True
    assert o["cases"]["normal_conflict"]["has_joint_gain"] is False


def test_false_synergy_excluded():
    E = OR.toy_world()
    r = CF.compare_pair(E, "A_ind", "B_ind", (1, 2))
    assert r["verdict"] == "independent_strong"
    assert r["new_payoff"] == []
    r2 = CF.compare_pair(E, "A_sup", "B_sup", (1,))
    assert r2["new_payoff"] == [("field", 5)]


def test_relations_classifier():
    a = {"id": "a", "starter": 1, "hand_need": [1], "deck_need": [],
         "zone_need": [], "consumes": [], "produces": [
             {"op": "search", "cid": 4, "zone": "HAND"}],
         "events_listen": set(), "events_produce": {"search", "to_hand"},
         "named": [1], "extra_need": [], "generic_hand": [], "locks": [],
         "normal": 0, "payoffs": [], "evidence": "S4", "title": "",
         "costs": []}
    b = {"id": "b", "starter": 4, "hand_need": [4], "deck_need": [],
         "zone_need": [], "consumes": [], "produces": [
             {"op": "send_to_grave", "cid": 5, "zone": "GRAVE"}],
         "events_listen": {"search", "to_hand"}, "events_produce": {"to_grave"},
         "named": [4], "extra_need": [], "generic_hand": [], "locks": [],
         "normal": 0, "payoffs": [], "evidence": "S4", "title": "",
         "costs": []}
    rel = CR.relations(a, b)
    kinds = {r["kind"] for r in rel}
    assert "A_supply" in kinds
    assert "C_event" in kinds
    c = dict(a)
    c["consumes"] = [{"cid": 6, "zone": "HAND"}]
    d = dict(b)
    d["zone_need"] = [{"cid": 5, "zone": "GRAVE"}]
    kinds2 = {r["kind"] for r in CR.relations(a, d)}
    assert "A_supply" in kinds2
    assert "K_relay" in kinds2 or "C_event" in kinds2


def test_pool_isolation_and_determinism():
    for n in ("mixed_50", "heldout", "all"):
        assert MP.isolation_check(n)["ok"]
    doc, _prov = MP.build_pool(50, seed=259)
    loaded = MP.load_pool("mixed_50")
    assert doc["main_cids"] == loaded["main_cids"]
    assert doc["extra_cids"] == loaded["extra_cids"]
    assert doc["sha256"] == loaded["sha256"]


def test_support_patch_pool_only():
    doc = MP.load_pool("mixed_50")
    idx = PI.PoolIndex("mixed_50", doc["main_cids"], doc["extra_cids"])
    PP.patch_support(idx)
    from experiments.circular_v2.r255 import support_index as SI
    allp = set(idx.cids)
    probe = 89631139
    out = SI.first_support({"codes": [probe]}, limit=1, zone="DECK")
    assert all(c in allp for c in out)
    if probe not in allp:
        assert out == []
    out2 = SI.first_support({"type_groups": [{"mask": 1,
                                             "names": ["TYPE_MONSTER"],
                                             "all": False}]},
                            limit=3, zone="DECK")
    assert out2 and all(c in allp for c in out2)
    assert out2 == SI.first_support(
        {"type_groups": [{"mask": 1, "names": ["TYPE_MONSTER"],
                          "all": False}]}, limit=3, zone="DECK")


def test_hand_metrics_exact():
    counts = Counter({1: 3, 2: 3, 89631139: 34})
    tactic = {"id": "t1", "slots": {
        "H": [{"k": "named", "cid": 1, "zone": "HAND", "source_cid": 1}],
        "D": [], "E": []}}
    m = HE.exact_metrics(counts, {}, [tactic], index=None)
    want = 1.0 - comb(37, 5) / comb(40, 5)
    assert abs(m["p_combo"] - want) < 1e-9
    assert abs(m["p_one_card"] - want) < 1e-9
    hands = HE.sample_hands(sorted(counts.elements()), n=50, seed=7)
    for h in hands:
        assert sum(h.values()) == 5
        assert all(counts[c] >= n for c, n in h.items())


def test_builder_deterministic_legal():
    doc = MP.load_pool("mixed_50")
    idx = PI.PoolIndex("mixed_50", doc["main_cids"], doc["extra_cids"])
    cid = next(c for c in idx.main if idx.feat[c]["normal_summonable"])
    tactic = {"id": "synth", "evidence": "S3", "starter": cid,
              "slots": {"H": [{"k": "named", "cid": cid, "zone": "HAND",
                               "source_cid": cid}], "D": [], "E": []},
              "slots_info": {"H": [{"k": "named", "cid": cid, "zone": "HAND",
                                    "source_cid": cid}], "D": [], "E": [],
                             "required_main": {str(cid): 1},
                             "required_extra": {}},
              "required_main": {str(cid): 1}, "required_extra": {},
              "plan": {"hand_init": [cid], "steps": [{"op": "normal_summon",
                                                     "card": cid}],
                       "outcomes": [], "payoffs": [], "external": []},
              "P": {"opponent_play_required": False}, "cards": {"named": [cid]}}
    r1 = BC.build_deck(idx, [tactic], "t_det", variant="primary", seed=259,
                       verify_lines=False, n_hands=20, write=False)
    r2 = BC.build_deck(idx, [tactic], "t_det", variant="primary", seed=259,
                       verify_lines=False, n_hands=20, write=False)
    assert r1["ok"] and r2["ok"]
    assert len(r1["deck"]["main"]) == 40
    assert r1["deck"]["main"] == r2["deck"]["main"]
    assert all(v <= 3 for v in r1["main_counts"].values())
    assert r1["pareto"]


def test_engine_replay_foolish_chain():
    from experiments.circular_v2.r255 import deckbuild as DB
    deck, _ = DB.build_deck({81439173: 1, 30328508: 2, 4939890: 1}, {})
    hand, _ = DB.deal_hand(deck, [81439173])
    steps = [
        {"op": "activate", "card": 81439173, "effect": "e1",
         "search": [30328508]},
        {"op": "trigger", "card": 30328508, "effect": "e2",
         "search": [4939890]},
        {"op": "trigger", "card": 4939890, "effect": "e2",
         "search": [30328508]},
    ]
    checks = [
        {"id": "c1", "kind": "chain_activated", "cid": 81439173},
        {"id": "c2", "kind": "in_grave", "cid": 4939890},
        {"id": "c3", "kind": "in_hand", "cid": 30328508},
        {"id": "c4", "kind": "not_in_initial_hand", "cid": 4939890},
    ]
    out = EP.verify_steps(deck, hand, steps, checks=checks, seed=7)
    assert out["ok"], out.get("mismatch") or out.get("checks")
    assert all(out["checks"].values())
