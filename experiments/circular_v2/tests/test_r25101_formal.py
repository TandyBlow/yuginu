"""Formal first-layer completeness and no-score/no-dedup tests (P2/P3)."""
import pytest

from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r2510 import forward_move_common as FMC
from experiments.circular_v2.r2510 import pool as PL
from experiments.circular_v2.r2510 import search as S

YONGSHENG = 98567237
FLT = {"type_groups": [{"mask": 1, "names": [], "all": False}],
       "race_groups": [{"names": ["RACE_FIEND"], "bits": 8}],
       "attr_groups": [{"names": ["ATTRIBUTE_LIGHT"], "bits": 16}],
       "abilities": ["IsAbleToHand"]}


@pytest.fixture(scope="module")
def pool():
    FP.patch_formal()
    return PL.load_pool("all")


def test_enumerate_targets_complete_sorted(pool):
    res = FP.enumerate_targets(pool, FLT, S.make_state(YONGSHENG),
                               FP.formal_opts(), zone="DECK")
    assert res["n_total"] == 61
    assert res["chosen"] == sorted(res["all"])
    assert len(res["chosen"]) == 61
    assert 97651498 in res["chosen"] and 97651499 in res["chosen"]
    assert res["truncated"] == 0


def test_formal_caps_unlimited():
    for k, v in FP.FORMAL_CAPS.items():
        assert v >= 10 ** 9, k
    assert FP.formal_opts()["search_cap"] >= 10 ** 9


def test_artificial_score_removed(pool):
    assert FMC.useful_score(pool, 97651498) == 0
    r = FMC.candidate_targets(pool, FLT, S.make_state(YONGSHENG),
                              FP.formal_opts(), cap=10 ** 9)
    assert len(r["chosen"]) == 61
    assert 97651498 in r["chosen"] and 97651499 in r["chosen"]


def test_formal_first_layer_122_contains_lurrie(pool):
    st0 = FS.make_initial(YONGSHENG)
    opts = FP.formal_opts()
    mvs = FM.expand_formal(st0, pool, opts)
    states = []
    for mv in mvs:
        states.extend(FM.apply_move_formal(st0, pool, mv, opts))
    uniq = {}
    for st in states:
        uniq[FK.state_key(st)] = st
    assert len(uniq) == 122
    lur = [st for st in uniq.values() if any(
        97651498 in (s.get("search") or []) for s in st["steps"])]
    assert lur
    pend = FM._legal_pending(lur[0], pool, opts)
    assert any(p["cid"] == 97651498 and p["eid"] == "e1" and p["forced"]
               for _, p, _, _ in pend)
    assert any(any(97651499 in (s.get("search") or [])
                   for s in st["steps"]) for st in uniq.values())
