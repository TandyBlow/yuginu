"""Exact hand probability checks (section XV)."""
import time
from collections import Counter

from . import cards as C
from . import paths as P
from . import probability as PR


def run():
    t0 = time.time()
    deck = P.read_ydk(P.R25_OUT / "decks" / "zhanji_r25_40_15.ydk")
    main = deck["main"]
    counts = Counter(main)
    yuuwu = 36521307
    mathmech_lv4 = [cid for cid, n in counts.items()
                    if C.is_monster(cid) and not C.is_extra(cid)
                    and C.in_setcode(cid, 0x132) and C.level(cid) == 4
                    and cid != yuuwu]

    def comp(rel_ids):
        rel = Counter()
        for cid in rel_ids:
            rel[cid] = counts[cid]
        rel[0] = len(main) - sum(rel.values())
        return rel

    p_a = PR.condition_probability(comp([yuuwu]),
                                   lambda c: c.get(yuuwu, 0) >= 1, 5)
    rel_b = [yuuwu] + mathmech_lv4
    cid_set = set(mathmech_lv4)
    p_b = PR.condition_probability(
        comp(rel_b),
        lambda c: c.get(yuuwu, 0) >= 1
        and sum(c.get(x, 0) for x in cid_set) >= 1, 5)
    sf = 87804365
    p_c = PR.named_groups_probability(
        comp([yuuwu, sf]), [({yuuwu}, 1), ({sf}, 1)], 5)
    small = {1: 2, 2: 3, 0: 5}
    cond = lambda c: c.get(1, 0) >= 1 and c.get(2, 0) >= 1
    exact = PR.condition_probability(small, cond, 3)
    brute = PR.exhaustive_probability(small, cond, 3)
    return {
        "schema": "r251_probability_v1",
        "deck_size": len(main), "hand_size": 5,
        "mathmech_lv4_others": {str(c): C.name(c) for c in mathmech_lv4},
        "p_at_least_one_circular": p_a,
        "p_circular_plus_other_lv4_mathmech": p_b,
        "p_circular_plus_superfactorial": p_c,
        "small_pool_check": {"exact": exact, "exhaustive": brute,
                             "match": abs(exact["probability"]
                                          - brute["probability"]) < 1e-12},
        "labels": PR.coverage_labels(
            abstract_prob=p_b["probability"],
            lower_bound=None, sampled=None, solver_rate=None,
            undecided=None),
        "elapsed_s": round(time.time() - t0, 2),
    }
