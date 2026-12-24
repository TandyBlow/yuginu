"""R23.1 regression tests for corrected roles, virtuals, engine, hand API."""
import json

from experiments.circular_v2.r231 import acceptance_eval as AE
from experiments.circular_v2.r231 import audit_r23 as AU
from experiments.circular_v2.r231 import decks as DK
from experiments.circular_v2.r231 import eval_helpers as EH
from experiments.circular_v2.r231 import hand_api as HA
from experiments.circular_v2.r231 import paths
from experiments.circular_v2.r231 import role_v2 as R
from experiments.circular_v2.r231 import starter_env as SE
from experiments.circular_v2.r231 import starter_quality as SQ
from experiments.circular_v2.r231 import virtual_env as VE
from experiments.circular_v2.r231 import visual_r231 as VR


def test_acceptance_metrics():
    res = AE.run()
    s = res["summary"]
    assert s["user"]["passed"] >= 30
    assert s["user"]["cards_all_pass"] >= 20
    assert s["heldout_non_disputed"]["passed"] >= 66
    rows = {(r["cid"], r["deck"], r["context"]): r for r in res["user"]}
    assert "starter_indirect" in rows[(32807846, "hero", "S0_lone")]["roles"]
    assert "starter_direct" in rows[(9396662, "d_icebarrier_link",
                                     "S0_lone")]["roles"]
    assert "extender_pre" in rows[(9396662, "d_icebarrier_link",
                                   "S2_field_body")]["roles"]
    assert "support" in rows[(92895501, "vs", "S2_field_body")]["roles"]
    assert "starter_extender" in rows[(85106525, "d_snake_eye",
                                        "S0_lone")]["roles"]


def test_role_conflicts_direct():
    a = R.analyze_card(9396662, DK.load_deck("d_icebarrier_link"),
                       depth=3, budget=120)
    assert "starter_direct" in a["roles"]
    assert "extender_any" in a["roles"]
    b = R.analyze_card(92895501, DK.load_deck("vs"), depth=3, budget=120)
    assert "support" in b["roles"]
    assert "extender_any" not in b["roles"]
    c = R.analyze_card(32807846, DK.load_deck("hero"), depth=3, budget=120)
    assert "starter_indirect" in c["roles"]
    assert "starter_direct" not in c["roles"]
    d = R.analyze_card(85106525, DK.load_deck("d_snake_eye"), depth=3,
                       budget=120)
    assert "starter_extender" in d["roles"]


def test_virtual_f_l():
    VE.register_all()
    try:
        roles = {}
        for k in "FGHIJKL":
            a = R.analyze_card(VE.VIDS[k], VE.deck_for(k), depth=3, budget=120)
            roles[k] = set(a["roles"])
        assert "starter_direct" in roles["F"]
        assert "random_gain" in roles["G"]
        assert "terminal_resource" in roles["H"]
        assert "starter_conditional" in roles["I"]
        assert "hand_brick" in roles["J"]
        assert "starter_direct" in roles["K"]
        assert "starter_indirect" in roles["L"]
    finally:
        VE.cleanup()
    out = json.loads((paths.OUT / "virtual_cards_r231.json").read_text(
        encoding="utf-8"))
    assert len(out["rows"]) == 7


def test_virtual_identity():
    p = paths.OUT / "virtual_identity_r231.json"
    assert p.exists()
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["K_identity"]["extra_deck_present"]["lock_changed_actions"]
    assert d["F_identity"]["rank4_material_actions"] >= 1
    assert d["H_identity"]["no_suitable_trap"]["roles"] != d["H_identity"][
        "normal_terminal_trap"]["roles"]


def test_starter_quality():
    d = SQ.run()
    assert len(d["matrix"]) == 8
    assert set(d["matrix"]["pure_archetype"]) == set("ABCD")
    assert d["no_weighted_sum"] is True
    assert d["matrix"]["pure_archetype"]["A"]["missing"]


def test_engine_outputs():
    p = paths.OUT / "engine_validation_r231.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["stats"]["probes"] >= 16
    assert d["stats"]["errors"] == 0
    assert d["arena_available"] is True


def test_hand_api():
    d = HA.run()
    assert len(d["sample_envs"]) == 6
    assert len(d["r24_cases"]) == 10
    rows = {r["case"]: r for r in d["r24_cases"]}
    assert rows["h05_starter_two_same_name"]["conflicts"]["hopt_duplicates"]
    assert rows["h09_deck_targets_in_hand"]["effective"] is False
    q = d["query_examples"]
    assert q["compare_card_identity"]["base_roles"] != q[
        "compare_card_identity"]["variant_roles"]


def test_audit_r23():
    d = AU.run()
    s = d["summary"]
    assert s["r23_reported"]["user"]["matched"] == 21
    assert s["r23_original_recomputed"]["user_cards_matched"] == 21
    assert s["r23_true_acceptance_with_corrected_expectations"][
        "user_cards_matched"] <= 18
    assert set(s["conflict_cards"]) == {9396662, 92895501, 32807846, 85106525}
    by = {x["cid"]: x for x in d["user_cards"]}
    assert "user_provided_card_evaluation" in by[9396662]["source"]


def test_visual_api():
    a = VR.analyze(DK.load_deck("zhanji"), 36521307)
    assert a["name"] == "斩机 圆武"
    assert "starter_direct" in a["roles"]
    assert a["contexts"]
    text = (paths.R23_DECKS / "zhanji.ydk").read_text(encoding="utf-8")
    parsed = VR._parse_text(text)
    assert len(parsed["main"]) == 40
