"""R24 engine-level tests: V0-V5 probe, negative control, interference."""
import hashlib

import pytest

from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r231 import decks as DK, patches

from experiments.circular_v2.r24 import engine_drive as ED
from experiments.circular_v2.r24 import engine_grade as EG
from experiments.circular_v2.r24 import engine_lab_v2 as EL2
from experiments.circular_v2.r24 import interference_ops as IO
from experiments.circular_v2.r24 import model as MD
from experiments.circular_v2.r24 import paths
from experiments.circular_v2.r24 import probe_data as PD
from experiments.circular_v2.r24 import transition as TR
from experiments.circular_v2.r24 import virtual_base as VB
from experiments.circular_v2.r24 import virtual_cards as VC
from experiments.circular_v2.r24 import visual_r24_ops as VOP

C = VC.CIDS


def test_heavy_probe_reaches_v5():
    probe = next(p for p in PD.PROBES if p.get("card") == 92895501)
    run = ED.run_steps(probe, max_steps=30)
    g = EG.grade(probe, run)
    assert g["levels"]["level"] == "V5"
    assert g["levels"]["V1"] and g["levels"]["V2"] and g["levels"]["V3"]
    assert g["levels"]["V4"] and g["levels"]["V5"]
    assert g["divergence"] is None
    assert g["levels"]["v5_hits"]


def test_negative_control_has_no_forbidden_label():
    neg = EL2.run_negative(PD.NEGATIVE_CONTROLS[0])
    assert neg["passed"] and neg["hits"] == []


def test_engine_validation_result_and_frozen_manifest():
    ev = paths.read_json(paths.OUT / "engine_validation_r24.json")
    assert ev and ev["stats"]["probes"] == 17
    assert ev["stats"]["targets_met"] == 17
    assert ev["stats"]["negative_controls_passed"] == 3
    assert set(ev["stats"]["level_distribution"]) <= {"V4", "V5"}
    spec = paths.read_json(paths.FROZEN / "acceptance_spec.json")
    man = paths.read_json(paths.FROZEN / "manifest.json")
    assert spec and man
    assert len(spec["engine_probes"]) == 17
    sha = hashlib.sha256(
        (paths.FROZEN / "acceptance_spec.json").read_bytes()).hexdigest()
    assert man["spec"]["sha256"] == sha


@pytest.fixture()
def _virtual():
    VC.register()
    yield
    VC.cleanup()


def test_interference_negate_step_restores_semantics(_virtual):
    deck = VB.deck([C["S_SS_FREE"], C["BODY"], C["BODY"]])
    st = MD.build_state(deck, [C["S_SS_FREE"], C["BODY"], C["BODY"]])
    act = next(a for a in AC.enumerate_actions(st)
               if a.get("cid") == C["S_SS_FREE"])
    before = patches._VIRTUAL_SEMANTICS.get(C["S_SS_FREE"])
    base = TR.step(st, act)
    assert any(any(x["cid"] == C["S_SS_FREE"] for x in o["state"].mzone)
               for o in base)
    neg = IO.negate_step(st, act)
    assert all(not any(x["cid"] == C["S_SS_FREE"] for x in o["state"].mzone)
               for o in neg)
    assert patches._VIRTUAL_SEMANTICS.get(C["S_SS_FREE"]) == before


def test_visual_analyze_zh_deterministic():
    deck = DK.load_deck("zhanji")
    hand = [36521307, 14558127, 23434538, 14025912, 30118811]
    a = VOP.analyze(deck, hand, depth=2, budget=60)
    b = VOP.analyze(deck, hand, depth=2, budget=60)
    assert a["zh"] == b["zh"]
    assert a["zh"].startswith("手牌：")
    assert "http" not in a["zh"]
    assert a["hand_names"] and a["outcome_summary"]
    rd = VOP.disable_effect(deck, hand, 36521307, "e1")
    assert "对比" in rd["zh"] and "before" in rd and "after" in rd
