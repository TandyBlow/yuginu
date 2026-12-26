"""Regression tests for R25.11.2 fixtures and frozen results."""
import csv
import json
from pathlib import Path

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS

OUT = Path(__file__).resolve().parents[1] / "r25112_results"


def _j(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_handspace_exact():
    v = HS.verify_hand_space()
    assert v["brute"] == v["generating_function"] == 106
    assert v["n_vectors"] == 256
    assert v["weight_sum_ok"] is True
    assert v["by_total"] == {0: 1, 1: 4, 2: 10, 3: 20, 4: 31, 5: 40}


def test_identity_and_extra_pool():
    assert K.COMPONENTS == (60764609, 98567237, 97651498, 28803166)
    assert 82135803 in K.EXTRA_BASE and 11464648 in K.EXTRA_BASE
    names = K.EXTRA_NAMES_ZH
    assert "震怒" in names[82135803]
    assert "赫赫" in names[11464648]
    audit = _j("identity_audit.json")
    assert audit["all_ok"] is True


def test_enumeration_all_vectors():
    s = _j("count_enumeration_summary.json")
    assert s["validation"]["n_vectors"] == 256
    assert s["validation"]["weight_sum_ok"] is True
    for key in ("strict_base", "strict_loose", "cost_only_base",
                "cost_only_loose"):
        assert s["summary"][key]["n_vectors"] == 256
        assert s["summary"][key]["n_hands"] == 106
    with open(OUT / "FOUR_CARD_GRID.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1024
    assert all(len(r["vector"]) == 4 for r in rows)


def test_engine_verification_and_probes():
    doc = _j("engine_verified_routes.json")
    for key in ("strict|base|main|A", "strict|loose|main|A"):
        hands = doc[key]
        assert len(hands) == 106
        ok_term = sum(1 for hk, caps in hands.items()
                      if (caps.get("effective_terminal_any") or {}).get("ok"))
        assert ok_term >= 105
    assert _j("probe_caesar.json")["summary"]["negated_flags"] == [
        True, True, False]
    assert _j("probe_caesar.json")["summary"][
        "dark_hole_caesar_offered"] is False
    ds = _j("probe_desirae.json")["summary"]
    assert ds["sequence_combined_two_offered"] is True
    assert ds["requiem_combined_two_offered"] is False
    assert ds["no_equip_offered"] is False
    assert ds["offered_after_equip_removed"] is False
    dg = _j("probe_desirae_grave.json")["summary"]
    assert dg["insufficient_offered"] is False
    assert dg["sufficient_used"] is True
    rx = _j("probe_rex.json")["summary"]
    assert rx["equipped_targets_rex"] is False
    assert rx["removed_targets_rex"] is True
    assert rx["dark_hole_equipped_rex_alive"] is True
    assert rx["dark_hole_no_equip_rex_alive"] is False
    assert rx["mill_discard"]["discard_ok"] is True
    assert rx["mill_discard"]["mill_ok"] is True
    lc = _j("probe_lacrima.json")["summary"]
    assert lc["revive_field"] is True and lc["to_hand"] is True
    assert lc["atk_delta"] == -600 and lc["burn_delta"] == -1200


def test_budget_copy_replacement_bounds():
    b = _j("budget_sweep.json")
    for key in ("strict_loose", "cost_only_loose"):
        budgets = {r["budget"] for r in b[key]["sweep"]
                   if r["kind"] == "le"}
        assert budgets == set(range(13))
    rep = _j("replacement_identity.json")
    for key in ("strict_loose", "cost_only_loose"):
        assert rep[key]["identity_ok"] is True
        assert rep[key]["n_edges"] == 1728
        assert rep[key]["max_abs_err_identity"] < 1e-12
    bd = _j("bounds_mass.json")
    for key in ("strict_loose", "cost_only_loose"):
        c = bd[key]["caps"]["effective_terminal_any"]
        assert c["violations_verified_gt_model"] == 0
        assert c["violations_model_gt_upper"] == 0
        assert c["mean_L"] <= c["mean_U"] + 1e-12
    co = _j("copy_contribution.json")
    for lab in K.LABELS:
        for k in ("1", "2", "3"):
            st = co["strict_loose"]["cards"][lab]["steps"][k]
            assert "deltas" in st
            assert st["engine_evidence"]["n_marginal_hands"] >= 0


def test_p0_single_starts():
    p = _j("p0_single_starts.json")
    for lab in ("A_duanzao", "B_yongsheng"):
        r = p[lab + "|strict"]
        assert r["with_normal_allowed"]["present_targets"][
            "effective_terminal_any"] is True
        assert r["without_normal_summon"]["present_targets"][
            "effective_terminal_any"] is True
    for lab in ("C_lurrie", "D_luolei"):
        r = p[lab + "|strict"]
        assert r["with_normal_allowed"]["present_targets"][
            "effective_terminal_any"] is True
        assert r["without_normal_summon"]["present_targets"][
            "effective_terminal_any"] is False
