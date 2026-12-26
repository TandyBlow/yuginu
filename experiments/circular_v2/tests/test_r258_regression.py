import json

from experiments.circular_v2.r257 import audit_helpers as AH
from experiments.circular_v2.r256 import paths as P256
from experiments.circular_v2.r258 import handtrap as HT


def test_r256_counterfactual_indistinguishable_frozen():
    pool, sem, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    base_r, base_v = AH.eval_counts(main, extra, tactics, sem, groups)
    alt = type(main)(main)
    alt.pop(87988305, None)
    alt.pop(88240999, None)
    alt[14558127] = alt.get(14558127, 0) + 3
    alt[23434538] = alt.get(23434538, 0) + 1
    alt_r, alt_v = AH.eval_counts(alt, extra, tactics, sem, groups)
    keys = ("target", "startup", "handtrap", "robust", "routes", "caps",
            "extra_used")
    for k in keys:
        assert abs(base_v[k] - alt_v[k]) < 1e-12
    assert abs(alt_v["startup"] - 0.426861) < 1e-4
    assert abs(alt_v["handtrap"] - 0.639311) < 1e-4
    assert abs(alt_v["robust"] - 0.068985) < 1e-4
    assert abs(alt_v["routes"] - 4.270237) < 1e-4
    assert abs(alt_v["caps"] - 2.721961) < 1e-4
    assert abs(alt_v["extra_used"] - 3.115635) < 1e-4
    assert base_r["D"]["prob_at_least_one"] == alt_r["D"]["prob_at_least_one"]


def test_r258_generic_semantics_distinguish_cards():
    ash = HT.capability(14558127)
    g = HT.capability(23434538)
    grudge = HT.capability(87988305)
    armor = HT.capability(88240999)
    assert ash["interference_effect"] is True
    assert ash["categories"] != grudge["categories"]
    assert g["interference_effect"] is False
    assert armor["interference_effect"] is False
    assert grudge["needed_other_hand"] or grudge["resource_requirements"]
