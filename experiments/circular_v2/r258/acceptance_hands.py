"""Independent natural opening-hand acceptance per representative deck."""
import time
from collections import Counter
from functools import lru_cache

from experiments.circular_v2.r256 import eval_sem as ESEM, eval_slots as ES
from experiments.circular_v2.r256 import pipeline as PIPE, tactics_db as TDB
from experiments.circular_v2.r256.validate_helpers import sample_hands

from experiments.circular_v2.r258 import handtrap as HT, pool as PL
from experiments.circular_v2.r258 import sem_cache as SC
from experiments.circular_v2.r258.stats_util import wilson


@lru_cache(maxsize=1)
def _pool_tactics():
    pool = PL.build_pool()
    tactics = PIPE._filter_pool_tactics(pool, TDB.ensure(pool)["tactics"])
    sem = SC.build_sem(pool["main_cids"] + pool["extra_cids"])
    return pool, tactics, sem


def _static_hand_hits(hand, classes, counts, pre, cid_cls):
    h = [0] * len(classes)
    for c in hand:
        idx = cid_cls.get(int(c))
        if idx is None:
            return []
        h[idx] += 1
    rem = tuple(counts[i] - h[i] for i in range(len(classes)))
    return [ti for ti, p in enumerate(pre)
            if ES.alloc(p["H"], h) and ES.alloc(p["D"], rem)]


def deck_hands_report(main_arr, extra_arr, n_hands=200, seed=91000):
    t0 = time.perf_counter()
    pool, tactics, sem = _pool_tactics()
    mc, ec = Counter(main_arr), Counter(extra_arr)
    active = ES.active_tactics(tactics, ec)
    classes, pre, cid_cls = ES.build_classes(mc, active, sem=sem)
    counts = [c["count"] for c in classes]
    hands = sample_hands(list(main_arr), n_hands, seed)
    supported_ht = set()
    for cid in mc:
        cap = HT.capability(cid)
        if cap.get("handtrap_like") and (
                cap.get("interference_effect") or
                cap.get("indirect_interference")):
            supported_ht.add(int(cid))
    rows = []
    n_start = n_ht = n_both = n_none = 0
    for i, hand in enumerate(hands):
        hits = _static_hand_hits(hand, classes, counts, pre, cid_cls)
        startup = any(pre[ti]["startup"] for ti in hits)
        ht_cards = sorted(set(hand) & supported_ht)
        has_ht = bool(ht_cards)
        n_start += int(startup)
        n_ht += int(has_ht)
        n_both += int(startup and has_ht)
        n_none += int(not startup and not has_ht)
        if i < 10:
            rows.append({"i": i, "hand": list(hand), "startup": startup,
                         "handtrap_cards": ht_cards,
                         "tactic_hits": [pre[ti]["tactic"]["id"]
                                         for ti in hits[:4]]})
    return {
        "schema": "r258_accept_hands_v1", "n_hands": n_hands,
        "seed": seed, "denominator": n_hands,
        "startup_rate": wilson(n_start, n_hands),
        "usable_handtrap_rate": wilson(n_ht, n_hands),
        "both_rate": wilson(n_both, n_hands),
        "neither_rate": wilson(n_none, n_hands),
        "example_hands": rows,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
