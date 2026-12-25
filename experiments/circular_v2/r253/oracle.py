"""Independent entity-subset brute-force oracle for small and full decks."""
import itertools
from collections import Counter
from math import comb

from . import tactic as T


def _alloc_named(slot_cands, counts):
    if not slot_cands:
        return True
    avail = {c: int(n) for c, n in counts.items() if int(n) > 0}
    order = sorted(slot_cands,
                   key=lambda cs: sum(1 for c in cs if avail.get(c, 0)))

    def bt(k):
        if k == len(order):
            return True
        for c in order[k]:
            if avail.get(c, 0) > 0:
                avail[c] -= 1
                if bt(k + 1):
                    return True
                avail[c] += 1
        return False
    return bt(0)


def brute_force(deck_list, extra_c, tactics, hand_size=5, state=None):
    """Enumerate all C(N, hand_size) physical-card subsets."""
    cards = [int(c) for c in deck_list]
    deck_c = Counter(cards)
    denom = comb(len(cards), hand_size)
    act = []
    for t in tactics:
        if T._state_ok(t, state):
            continue
        if any((extra_c or Counter()).get(int(s["cid"]), 0) < 1
               for s in t.get("E") or []):
            continue
        act.append(t)
    cids = sorted(deck_c)
    tables = []
    for t in act:
        tables.append({
            "H": [[c for c in cids if T.slot_matches(s, c)]
                  for s in t.get("H") or []],
            "D": [[c for c in cids if T.slot_matches(s, c)]
                  for s in t.get("D") or []],
        })
    fav = 0
    for combo in itertools.combinations(cards, hand_size):
        hc = Counter(combo)
        ok = False
        for tb in tables:
            if _alloc_named(tb["H"], hc):
                rem = {c: deck_c[c] - hc.get(c, 0) for c in cids}
                if _alloc_named(tb["D"], rem):
                    ok = True
                    break
        if ok:
            fav += 1
    return {"favorable": fav, "total": denom,
            "probability": fav / denom if denom else 0.0,
            "favorable_weight": fav, "weight_sum": denom}
