"""Hypergeometric hand probability helpers, sampling and CI."""
import math
import random
from itertools import combinations


"""5-card hand probability: exact hypergeometric enumeration + sampling."""
import math
import random
from itertools import combinations

from experiments.circular_v2.r231 import patches, static_roles as SR

from . import capability_set as CS
from . import paths
from . import routes as RT
from .virtual_scenarios import USER_HAND_SPECS

DECKS = ("zhanji", "yaosheng", "hero", "icebarrier_built", "fiendsmith",
         "labrynth", "floowandereeze_built", "dogmatika", "vs")


def comb(n, k):
    if k < 0 or k > n:
        return 0
    return math.comb(int(n), int(k))


def p_hand(counts, hand):
    n = sum(int(v) for v in counts.values())
    w = 1
    for c, h in hand.items():
        w *= comb(counts.get(c, 0), h)
    return w / comb(n, sum(hand.values()))


def multiset_iter(counts, k=5):
    cids = sorted(counts)

    def rec(i, left, cur):
        if i == len(cids):
            if left == 0:
                yield dict(cur)
            return
        c = cids[i]
        for h in range(0, min(int(counts[c]), left) + 1):
            if h:
                cur[c] = h
            yield from rec(i + 1, left - h, cur)
            if h:
                del cur[c]
    yield from rec(0, k, {})


def verify_small():
    counts = {1: 2, 2: 2, 3: 2, 4: 2}
    pool = [c for c, n in counts.items() for _ in range(n)]
    brute = {}
    for idx in combinations(range(len(pool)), 5):
        h = {}
        for i in idx:
            h[pool[i]] = h.get(pool[i], 0) + 1
        key = tuple(sorted(h.items()))
        brute[key] = brute.get(key, 0) + 1
    total = comb(len(pool), 5)
    enum = {}
    wsum = 0
    for h in multiset_iter(counts, 5):
        key = tuple(sorted(h.items()))
        w = 1
        for c, k in h.items():
            w *= comb(counts[c], k)
        enum[key] = w
        wsum += w
        assert abs(p_hand(counts, h) - w / total) < 1e-12
    ok = (enum == brute) and wsum == total
    return {"ok": ok, "N": len(pool), "entity_combos": total,
            "multisets": len(enum), "weight_sum": wsum,
            "sum_prob": round(wsum / total, 12)}


def wilson_ci(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, mid - half), 4), round(min(1.0, mid + half), 4))


def sample_hands(main, n, seed=20241224):
    rng = random.Random(seed)
    pool = list(main)
    return [rng.sample(pool, 5) for _ in range(n)]


def sampler_check(main, roles, n=400, seed=20241224):
    S = set(roles["starter"])
    HT = set(roles["handtrap"])
    hands = sample_hands(main, n, seed)
    k_s = sum(1 for h in hands if any(c in S for c in h))
    k_h = sum(1 for h in hands if any(c in HT for c in h))
    return {"n": n, "seed": seed,
            "p_any_starter": round(k_s / n, 4),
            "ci_any_starter": wilson_ci(k_s, n),
            "p_any_handtrap": round(k_h / n, 4),
            "ci_any_handtrap": wilson_ci(k_h, n)}


def alpha_beta_model():
    """Best-fit hypergeometric counts for the user's alpha/beta comparison."""
    targets = {"alpha": (0.95, 0.60, 1.5), "beta": (0.85, 0.75, 2.5)}
    out = {}

    def probs(ns, ne, nht):
        N = 40
        cnt = {1: ns, 2: ne, 3: nht, 4: N - ns - ne - nht}
        cnt = {k: v for k, v in cnt.items() if v > 0}
        tot = comb(N, 5)
        pc = pcont = eht = 0.0
        for h in multiset_iter(cnt, 5):
            w = 1
            for c, k in h.items():
                w *= comb(cnt[c], k)
            pr = w / tot
            st, ex, ht = h.get(1, 0), h.get(2, 0), h.get(3, 0)
            pc += pr * (st >= 1)
            pcont += pr * (st >= 2 or (st >= 1 and ex >= 1))
            eht += pr * ht
        return pc, pcont, eht
    for name, (t_clean, t_cont, t_ht) in targets.items():
        nht = int(round(t_ht * 8))
        best = None
        for ns in range(1, 24):
            for ne in range(0, 13):
                if ns + ne + nht > 40:
                    continue
                pc, pcont, eht = probs(ns, ne, nht)
                err = (pc - t_clean) ** 2 + (pcont - t_cont) ** 2 +                     ((eht - t_ht) / 5) ** 2
                if best is None or err < best[0]:
                    best = (err, ns, ne, nht, pc, pcont, eht)
        _, ns, ne, nht, pc, pcont, eht = best
        out[name] = {
            "single_card_starters": ns, "extenders": ne,
            "handtraps": nht, "p_clean_start": round(pc, 4),
            "p_continue_after_one_interruption": round(pcont, 4),
            "expected_handtraps_in_hand": round(eht, 3),
            "target": [t_clean, t_cont, t_ht],
            "squared_error": round(best[0], 5)}
    out["note"] = ("best-fit hypergeometric illustration for the user's "
                   "alpha/beta numbers; not a score, not real lists")
    return out
