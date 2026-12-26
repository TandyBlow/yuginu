"""R25.11 regressions: hand probabilities, model DP, semantics fixes."""
import math

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import handprob as HP


def test_hand_weight_normalization_and_marginals():
    for x in ((3, 3, 3, 3, 3, 3, 3), (0, 0, 0, 0, 0, 0, 0),
              (1, 0, 2, 3, 0, 1, 0), (2, 2, 0, 0, 0, 0, 0)):
        assert HP.check_norm(x)
    # P(at least 1 of 3 copies in 5-card hand) = 1 - C(37,5)/C(40,5)
    m = HP.marginal_two_copies((3, 0, 0, 0, 0, 0, 0), 0)
    assert abs(m[1] - (1 - math.comb(37, 5) / HP.C40_5)) < 1e-12
    assert abs(m[2] - ((3 * math.comb(37, 3) + math.comb(37, 2)) /
                       HP.C40_5)) < 1e-12


def test_semantics_self_summon_from_hand_and_cost():
    from experiments.circular_v2.r25101 import formal_patch as FP
    from experiments.circular_v2.r2510 import semantics as SM
    FP.patch_formal()
    acts = SM.build_actions(19000848)
    e1 = [a for a in acts if a.get("eid") == "e1"][0]
    assert e1["moves"][0]["from"] == ["HAND"]
    assert "negate_target" in (e1.get("unmodeled") or ())
    wei = [a for a in SM.build_actions(96576187)
           if a.get("eid") == "e1"][0]
    cost = wei["costs"][0]
    assert cost["kind"] == "return_to_deck"
    assert cost["zones"] == ["HAND"]
    assert 56 in (cost.get("filter") or {}).get("setcards", [])


def test_spell_activation_does_not_consume_extra_copy():
    from experiments.circular_v2.r25102 import decks as DK
    from experiments.circular_v2.r25102 import experiment_util as EU
    from experiments.circular_v2.r25102 import hand_search as HS
    from experiments.circular_v2.r25101 import formal_patch as FP
    FP.patch_formal()
    pool = DK.fresh_pool()
    deck = DK.build_component_deck(pool, counts={71593652: 2},
                                   extra=[], size=40)
    hand = [71593652, 71593652] + list(deck.get("fillers", []))[:3]
    res = HS.solve_hand(pool, deck, hand, opts={"inert_cids":
                                                deck.get("fillers", []),
                                                "inert_mode": "strict"},
                        max_expansions=40, time_limit=5, max_depth=2,
                        route_cap=1, compute_capabilities="none",
                        return_states=True)
    for st in res.get("_states") or []:
        tot = sum(int(st[z].get(71593652, 0))
                  for z in ("hand", "field", "grave", "banished", "szone"))
        assert tot == 2


def _toy_doc():
    # condition 0: reach t1; condition 1: legal t2 (rich only)
    tpls = []
    for i, (r, d, mr, mp) in enumerate([
            ((1, 0, 0, 0, 0, 0, 0), (0,) * 7, 1, 1),
            ((0, 1, 0, 0, 0, 0, 0), (1, 0, 0, 0, 0, 0, 0), 2, 0)]):
        tpls.append({"tid": "t%d" % i, "r": r, "f": 0, "d": d,
                     "e": (0, 0, 0, 0), "mr": mr, "mp": mp, "depth": 1})
    return {"meta": {"conditions": ["reach:t1", "legal:t2"]},
            "templates": tpls}


def test_count_model_matches_bruteforce():
    from experiments.circular_v2.r2511 import model as M
    doc = _toy_doc()
    m = M.CountModel(doc)
    PU, PL = m.evaluate()
    for x in ((0, 0, 0, 0, 0, 0, 0), (1, 2, 0, 0, 0, 0, 0),
              (3, 0, 1, 0, 0, 0, 0), (0, 3, 0, 0, 0, 0, 0)):
        code = sum(x[i] * (4 ** i) for i in range(7))
        p0 = p1u = p1l = 0.0
        for h in HP.HANDS:
            w = HP.weight(x, h)
            if not w:
                continue
            if h[0] >= 1:
                p0 += w
            # t2: h[1]>=1 and remaining deck has comp0 >= 1
            if h[1] >= 1 and x[0] - h[0] >= 1:
                p1u += w
        p0 /= HP.C40_5
        p1u /= HP.C40_5
        assert abs(PU[code, 0] - p0) < 1e-12
        assert abs(PL[code, 0] - p0) < 1e-12
        assert abs(PU[code, 1] - p1u) < 1e-12
        assert PL[code, 1] == 0.0
        assert np.all(PU >= PL - 1e-12)


def test_replacement_identity_and_dominance():
    from experiments.circular_v2.r2511 import probability_validation as PV
    from experiments.circular_v2.r2511 import prune as PR
    assert PV.replacement_identity()["ok"]
    a = {"f": 0, "r": (1, 0, 0, 0, 0, 0, 0), "d": (0,) * 7,
         "e": (0,) * 4, "mr": 0b11, "mp": 0b01}
    b = {"f": 0, "r": (1, 0, 0, 0, 0, 0, 0), "d": (1,) + (0,) * 6,
         "e": (0,) * 4, "mr": 0b01, "mp": 0b01}
    assert PR.dominates(a, b) and not PR.dominates(b, a)
