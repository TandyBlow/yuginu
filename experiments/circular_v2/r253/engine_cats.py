"""Representative decks, paired natural hands and A-F category hands."""
import random
from collections import Counter

from . import deck as D
from . import discover as DI
from . import paths as P
from . import tactic as T

CFG5 = {
    "low_8": [2, 3, 0, 0, 3, 0, 0],
    "med_12": [3, 1, 2, 2, 3, 1, 0],
    "high_16": [3, 3, 3, 3, 3, 1, 0],
    "copy1_7": [1, 1, 1, 1, 1, 1, 1],
    "max_21": [3, 3, 3, 3, 3, 3, 3],
}


def deck_from_cfg(cfg):
    nx = 6 if len(cfg) == 8 else 5
    xd = {c: int(cfg[i]) for i, c in enumerate(D.CANDIDATES_5)}
    if nx == 6:
        xd[D.ADDON] = int(cfg[5])
    sup = {D.EQUATION: int(cfg[-2]), D.MAGE: int(cfg[-1])}
    return D.build_deck(xd, sup)


def addon_cfg():
    try:
        r = P.read_json(P.ensure() / "results_exp_e.json")
        return r["six_candidate"]["budgets"]["12"]["best6"]["cfg"]
    except Exception:
        return [3, 1, 2, 2, 3, 3, 1, 0]


def build_rep_decks():
    base = D.load_base_deck()
    decks = [{"name": "base_original", "kind": "original", "deck": base,
              "cfg": None}]
    for name, cfg in CFG5.items():
        decks.append({"name": name, "kind": "budget/copy/model",
                      "deck": deck_from_cfg(cfg), "cfg": cfg})
    cfg = addon_cfg()
    decks.append({"name": "addon_12", "kind": "addon",
                  "deck": deck_from_cfg(cfg), "cfg": cfg})
    return decks


def special_exhausted():
    deck = deck_from_cfg([3, 1, 1, 0, 0, 1, 0])
    fills = deck["fillers"].most_common()
    hand = [16360142, 36521307, 17946349, 14025912, fills[0][0]]
    return {"deck": deck, "hand": hand,
            "cfg": [3, 1, 1, 0, 0, 1, 0]}


def sample_idx(seed, n=100):
    rng = random.Random(int(seed))
    return [tuple(sorted(rng.sample(range(40), 5))) for _ in range(n)]


def natural_hands(deck, idxs):
    main = sorted(int(c) for c in deck["main"])
    return [[main[i] for i in idx] for idx in idxs]


def _counts(deck):
    return Counter(int(c) for c in deck["main"]), \
        Counter(int(c) for c in deck["extra"])


def _pad(deck, cards, n=5):
    cnt, _ = _counts(deck)
    h = Counter(int(c) for c in cards)
    if any(v > cnt[c] for c, v in h.items()) or len(cards) > n:
        return None
    out = list(cards)
    fills = sorted(cnt, key=lambda c: (0 if c in D.FILLER_POOL else 1,
                                       -cnt[c], c))
    for c in fills:
        while len(out) < n and h[c] < cnt[c]:
            out.append(c)
            h[c] += 1
    return out if len(out) == n else None


def known_success(db, deck):
    cnt, ex = _counts(deck)
    fills = list(D.FILLER_POOL)
    for t in db["tactics"]:
        hand = DI._witness_hand(t, cnt, fills)
        if hand is None:
            continue
        r = T.feasible(t, cnt, hand, extra=ex)
        if r["status"] in (T.SATISFIED, T.SATISFIED_ASSUMED):
            return hand, t["id"]
    return None, None


def uncovered(deck):
    cnt, _ = _counts(deck)
    tactic_cids = set(D.CANDIDATES_5) | {D.ADDON, D.EQUATION, D.MAGE}
    order = sorted(cnt, key=lambda c: (0 if c not in tactic_cids else 1,
                                       0 if c in D.FILLER_POOL else 1, c))
    return _first_mix(order, cnt)


def _first_mix(order, cnt):
    out = []
    for c in order:
        if c in (set(D.CANDIDATES_5) | {D.ADDON, D.EQUATION, D.MAGE}):
            continue
        for _ in range(min(cnt[c], 5 - len(out))):
            out.append(c)
        if len(out) == 5:
            break
    return out if len(out) == 5 else None


def duplicate_hand(deck):
    cnt, _ = _counts(deck)
    cand = [c for c in list(D.CANDIDATES_5) + [D.EQUATION, D.MAGE]
            if cnt.get(c, 0) >= 2]
    if not cand:
        cand = [c for c in sorted(cnt) if cnt[c] >= 2]
    if not cand:
        return None
    c0 = cand[0]
    others = [c for c in sorted(cnt) if c != c0 and cnt[c] > 0]
    if len(others) < 3:
        return None
    return [c0, c0, others[0], others[1], others[2]]


def support_hand(deck):
    cnt, _ = _counts(deck)
    for sup in (D.EQUATION, D.MAGE):
        if cnt.get(sup, 0) > 0 and cnt.get(36521307, 0) > 0 and \
                cnt.get(17946349, 0) > 0:
            fills = [c for c in sorted(cnt) if c not in
                     {sup, 36521307, 17946349} and cnt[c] > 0]
            if len(fills) >= 2:
                return [sup, 36521307, 17946349, fills[0], fills[1]]
    return None
