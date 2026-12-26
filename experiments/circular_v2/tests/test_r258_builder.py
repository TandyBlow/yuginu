from math import comb

from experiments.circular_v2.r258 import builder_metrics as BM
from experiments.circular_v2.r258 import builder_search as BS
from experiments.circular_v2.r258.builder_seed import make_seed
from experiments.circular_v2.r258.stats_util import mean_ci, wilson
from experiments.circular_v2.r256 import constraints as K
from experiments.circular_v2.r257 import audit_helpers as AH


def test_seed_is_legal_and_deterministic():
    pool, sem, tactics, rules = AH.load_small()
    a = make_seed(pool, tactics, sem, rules, seed=258)
    b = make_seed(pool, tactics, sem, rules, seed=258)
    assert a == b
    assert sum(a["main"].values()) == 40
    assert sum(a["extra"].values()) <= 15
    arr = [c for c, n in a["main"].items() for _ in range(n)]
    ext = [c for c, n in a["extra"].items() for _ in range(n)]
    assert K.validate_deck(arr, ext, rules)["ok"]


def test_generic_metrics_uses_capability_and_resources():
    counts = {14558127: 3, 23434538: 1, 89631139: 36}
    g = BM.generic_metrics(counts)
    want = (comb(40, 5) - comb(37, 5)) / comb(40, 5)
    assert abs(g["usable_ht"]["probability"] - want) < 1e-12
    assert g["usable_ht2"]["probability"] > 0
    assert g["n_usable_copies"] == 3
    assert g["n_handtrap_copies"] == 4


def test_keys_and_stats_helpers():
    for mode in "ABCDE":
        assert mode in BS.KEYS and BS.KEYS[mode]
    w = wilson(3, 10)
    assert w["lo"] <= w["rate"] <= w["hi"]
    m = mean_ci([1, 2, 3])
    assert m["mean"] == 2.0 and m["lo"] <= 2.0 <= m["hi"]


def test_neighbor_priority_uses_env_probe():
    from types import SimpleNamespace
    from experiments.circular_v2.r258 import builder_neighbors as BN
    rules = K.default_rules(copy_limit=3, main_size=40, extra_max=15)
    table = {"envs": {"e": {"cards": {
        "2": {"P_legal_route": 1.0, "impact_rate": 1.0},
        "3": {"P_legal_route": 0.1, "impact_rate": 0.1}}}}}
    s = SimpleNamespace(seed=258, envs=["e"], table=table, sem={}, part={},
                        rules=rules, mains=[1, 2, 3], extras=[],
                        donor_k=1)
    n = BN.make_neighbors(s, {"main": {1: 3}, "extra": {}})
    assert len(n) == 2 and n[0][1].get(2) == 1 and n[1][1].get(3) == 1
