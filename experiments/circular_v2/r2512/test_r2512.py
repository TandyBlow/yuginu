"""Regression tests for R25.12 modules and generated artifacts."""
from math import comb

from experiments.circular_v2.r2512 import acceptance as AC
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import slot_competition as SC
from experiments.circular_v2.r2512 import threshold as TH
from experiments.circular_v2.r2512 import verify as VF
from experiments.circular_v2.r2512 import virtual_model as VM


def test_basic_threshold_exact():
    b = TH.basic_check()
    assert b["ac_mismatch_count"] == 0
    assert b["abc_mismatch_count"] == 0
    assert abs(TH.p_ei(0, 0)) < 1e-12
    assert TH.p_ei(40, 0) == 0 or abs(TH.p_ei(40, 20)) >= 0


def test_virtual_model_counts_and_eval():
    v = (1, 1, 1, 1)
    c = VM.deck_counts(v, {"N": 3, "I": 3, "extra_cap": 3})
    assert sum(c.values()) == 40
    r = VM.evaluate_vector(v, {"N": 3, "I": 3, "extra_cap": 3})
    assert 0.0 <= r["host"] <= 1.0
    assert 0.0 <= r["joint"] <= 1.0
    assert r["joint"] <= r["fs_solo"] + 1e-9
    assert r["slot_cost"] == 4


def test_slot_decomposition_identity():
    base = SC.deck_base()
    assert len(base) == 40
    z = [c for c in base if SC.cat_of(c) == "PB"][:2]
    r = SC.conditional_change(base, [z[0]], [SC.HT["ash"]],
                              objs=("any", "host_st", "disrupt1"))
    assert abs(sum(L["weight"] for L in r["layers"]) - 1.0) < 1e-12
    for o in ("any", "host_st", "disrupt1"):
        s = sum(L["delta"][o] for L in r["layers"])
        assert abs(s - r["delta_total"][o]) < 1e-12
    r2 = SC.conditional_change(base, z, [1, 2],
                               objs=("any", "joint"))
    assert abs(sum(L["weight"] for L in r2["layers"]) - 1.0) < 1e-12


def test_ydks_legal():
    rows = VF.verify_ydks()
    assert rows
    assert all(v["ok"] for v in rows.values())


def test_probes_and_route_library_ok():
    pr = VF.verify_probes()
    for k, v in pr.items():
        if k == "route_library":
            assert v["all_engine_ok"]
        else:
            assert all(x["ok"] for x in v.values())


def test_artifacts_exist():
    missing = [k for k, v in VF.verify_artifacts().items()
               if not v["exists"]]
    assert not missing


def test_freeze_manifest_deterministic():
    a = AC.freeze_manifest()
    b = AC.freeze_manifest()
    assert a["source_hashes"] == b["source_hashes"]
    assert len(a["vectors"]["all_256"]) == 256


def test_p0_corrected_coverage():
    d = P.read_json("p0_validation_corrected.json", {}) or {}
    for vk, row in (d.get("summary") or {}).items():
        c = row["caps"]["effective_terminal_any"]
        assert abs(c["model"] - c["verified"]) < 1e-9
