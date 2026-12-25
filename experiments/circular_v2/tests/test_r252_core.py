"""R25.2 regressions: backward solver, L5 inference, G3 probe, repair, CLI."""
import json

from experiments.circular_v2.r252 import audit as AU
from experiments.circular_v2.r252 import backward as B
from experiments.circular_v2.r252 import backward_setup as BS
from experiments.circular_v2.r252 import cli as CLI
from experiments.circular_v2.r252 import goals as G
from experiments.circular_v2.r252 import heldout as H
from experiments.circular_v2.r252 import paths as P
from experiments.circular_v2.r252 import repair as RP
from experiments.circular_v2.r252 import verify as V
from experiments.circular_v2.r252.runner_util import (deck_path, load_deck,
                                                      select_plan)

GOAL = {"target": 88021907, "goal_level": "G3", "granted_by": 17946349,
        "material_card": 17946349}


def _solve(deck, goal, **kw):
    kw.setdefault("budget", 30000)
    kw.setdefault("max_solutions", 10)
    return B.solve(deck, goal, **kw)


def test_l1_l4_abstract_backward_solutions():
    deck = load_deck()
    l1 = _solve(deck, GOAL, hand=[], field=[36521307, 27182739, 17946349],
                max_hand=0)
    assert l1["ok"] and l1["solutions"]
    p1 = select_plan(l1["solutions"])
    assert p1["steps"][-1]["op"] == "xyz_summon"
    assert 17946349 in p1["steps"][-1]["materials"]
    l2 = _solve(deck, GOAL, hand=[17946349], field=[36521307, 27182739],
                max_hand=1)
    assert l2["ok"]
    p2 = select_plan(l2["solutions"])
    assert any(s.get("op") == "normal_summon" and s.get("card") == 17946349
               for s in p2["steps"])
    l3 = _solve(deck, GOAL, hand=[16360142], field=[36521307],
                grave=[17946349], max_hand=1)
    assert l3["ok"] and len(select_plan(l3["solutions"])["steps"]) >= 3
    hand5 = [36521307, 27182739, 17946349, 87804365, 14025912]
    l4 = _solve(deck, GOAL, hand=hand5, field=[], grave=[], max_hand=5)
    p4 = select_plan(l4["solutions"])
    assert sum((p4.get("hand_req") or {}).values()) == 2
    assert {int(k) for k in p4["hand_req"]} == {36521307, 17946349}
    assert p4["plan_hash"] == BS._plan_hash(p4["steps"])
    l4b = _solve(deck, GOAL, hand=hand5, field=[], grave=[], max_hand=5)
    assert select_plan(l4b["solutions"])["plan_hash"] == p4["plan_hash"]


def test_l5_inferred_hands_and_five_card_completion():
    deck = load_deck()
    k1 = _solve(deck, GOAL, hand=None, field=[], grave=[], max_hand=1,
                budget=60000, max_solutions=20)
    assert not k1["ok"] and not k1["solutions"]
    assert not k1["stats"]["budget_exhausted"]
    k2 = _solve(deck, GOAL, hand=None, field=[], grave=[], max_hand=2,
                budget=150000, max_solutions=200)
    hands = {tuple(sorted((s.get("hand_req") or {}).items()))
             for s in k2["solutions"]}
    # R25.4: same-name distinct entities are legal Xyz materials -> 6 hands/12 solutions.
    assert len(hands) == 6 and len(k2["solutions"]) == 12
    assert not k2["stats"]["budget_exhausted"]
    saved = json.loads((P.OUT / "results_l5.json").read_text(encoding="utf-8"))
    c = saved["k5_completion"]
    assert c["fillers_absent_from_hand_req"]
    assert c["fillers_absent_from_steps"] and c["fillers_remain_in_hand"]
    assert c["minimal_verify"]["g3"] and c["five_card_verify"]["g3"]


def test_generic_goal_inference_from_deck():
    deck = load_deck()
    gs = G.infer_goals(deck, capability="negate", scope="omni")
    assert {g["target"] for g in gs} == {85692042, 88021907}
    assert all(g["granted_by"] == 17946349 for g in gs)
    assert all(g["goal_level"] == "G3" for g in gs)


def test_engine_g3_positive_detach_and_negative_controls():
    deck = load_deck()
    hand = [36521307, 17946349]
    r = _solve(deck, GOAL, hand=hand, field=[], grave=[], max_hand=2)
    p = select_plan(r["solutions"])
    pos = V.verify_plan(deck, p, hand=hand, field=[], grave=[],
                        material_card=17946349)
    assert pos["ok"] and pos["g1_legal_xyz"] and pos["g2_material_condition"]
    assert pos["g3_granted_negate"] and pos["target_survived_probe"]
    assert pos["probe"]["offered"] and pos["probe"]["used"]
    assert pos["probe"]["negated"]
    assert pos["g3_grant_chain_link"]["desc_code"] == 17946349
    det = V.verify_plan(deck, p, hand=hand, field=[], grave=[],
                        material_card=17946349, probe_detach_cid=17946349)
    assert det["g3_granted_negate"] and det["target_survived_probe"]
    g2 = {"target": 88021907, "goal_level": "G2"}
    f3 = [36521307, 27182739, 16360142]
    rn = _solve(deck, g2, hand=[], field=f3, grave=[], max_hand=0)
    pn = select_plan(rn["solutions"])
    neg = V.verify_plan(deck, pn, hand=[], field=f3, grave=[],
                        material_card=None)
    assert neg["ok"] and not neg["probe"]["offered"]
    assert not neg["g3_granted_negate"] and not neg["target_survived_probe"]


def test_unmodeled_predicate_repair_is_generic():
    deck = load_deck()
    probes = RP._probe_specs(deck)
    assert probes
    p = probes[0]
    before = RP._check_probe(deck, p, True)
    after = RP._check_probe(deck, p, False)
    assert before["abstract_ok"] and not after["abstract_ok"]
    for vp in RP._valid_probes(deck):
        assert RP._check_probe(deck, vp, False)["abstract_ok"]
    saved = json.loads((P.OUT / "results_repair.json").read_text(
        encoding="utf-8"))
    assert saved["after_agreement_rate"] >= saved["before_agreement_rate"]
    assert saved["engine_rejected"] >= 1


def test_freeze_audit_and_file_line_limit():
    aud = AU.run_audit()
    assert aud["isolated"], aud["hits"]
    for path in P.R252.glob("*.py"):
        assert len(path.read_text(encoding="utf-8").splitlines()) <= 200, path


def test_heldout_utopia_two_field_materials_and_replan():
    deck = H.build_deck(load_deck())
    goal = {"target": H.HELDOUT, "goal_level": "G2"}
    two = H._run_case(deck, goal, [], [36521307, 27182739])
    assert two["ok"] and two["selected"]["g1_legal_xyz"]
    assert two["selected"]["g2_xyz_materials"]
    one = H._run_case(deck, goal, [27182739], [36521307])
    assert one["ok"] and one["attempts"] == 2 and len(one["rejected"]) == 1
    assert one["selected"]["steps"][0]["op"] == "normal_summon"


def test_cli_solves_without_engine(capsys):
    rc = CLI.main(["--deck", str(deck_path()),
                   "--target", "88021907", "--granted-by", "17946349",
                   "--hand", "36521307,17946349", "--max-hand", "2",
                   "--budget", "30000", "--no-verify", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    res = payload["results"][0]
    assert res["selected"] is not None and res["plan_hash_pre_engine"]
    assert "超量召唤" in res["route_zh"]
