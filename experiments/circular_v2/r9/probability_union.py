"""Exact union coverage over multiple tactic routes (grouped hand states)."""
import math
from collections import Counter, defaultdict

from .probability import (_denom, _match_generic, _norm_deck, coverage_single_gf,
                          route_deck_min, route_generic, route_hand_min)


def coverage_union(routes, deck_counts):
    d = _norm_deck(deck_counts)
    routes = [r for r in routes
              if not r.get("unknown") and not r.get("impossible")]
    if not routes:
        return 0, _denom(d)
    if len(routes) == 1 and not route_generic(routes[0]):
        return coverage_single_gf(routes[0], d)
    indiv = set()
    for r in routes:
        indiv |= set(route_hand_min(r)) | set(route_deck_min(r))
    indiv = sorted(c for c in indiv if d.get(c, 0) > 0)
    conds = []
    route_cond_ids = []
    for r in routes:
        ids = []
        for g in route_generic(r):
            ids.append(len(conds))
            conds.append(set(int(x) for x in g.get("eligible", ())))
        route_cond_ids.append(ids)
    others = [c for c in sorted(d) if c not in set(indiv)]
    buckets = defaultdict(list)
    for c in others:
        sig = tuple(i for i, elig in enumerate(conds) if c in elig)
        buckets[sig].append(c)
    bucket_sigs = sorted(buckets)
    bucket_totals = {sig: sum(d[c] for c in buckets[sig])
                     for sig in bucket_sigs}
    remapped = []
    for r, ids in zip(routes, route_cond_ids):
        gl = []
        for gi in ids:
            elig = conds[gi]
            elig_indiv = [c for c in indiv if c in elig]
            gl.append({"gi": gi, "eligible_indiv": elig_indiv})
        remapped.append({
            "hand_min": route_hand_min(r), "deck_min": route_deck_min(r),
            "generic_ids": ids, "generic": gl,
        })

    def route_ok(rr, h_ind, h_buck):
        for c, n in rr["hand_min"].items():
            if h_ind.get(c, 0) < n:
                return False
        for c, n in rr["deck_min"].items():
            if d.get(c, 0) - h_ind.get(c, 0) < n:
                return False
        if rr["generic"]:
            avail = Counter()
            for c, n in h_ind.items():
                left = int(n) - int(rr["hand_min"].get(c, 0))
                if left > 0:
                    avail[c] = left
            for sig, n in h_buck.items():
                if n > 0:
                    avail[("b", sig)] = n
            need = []
            for g in rr["generic"]:
                gi = g["gi"]
                elig = list(g["eligible_indiv"])
                for sig in bucket_sigs:
                    if gi in sig and h_buck.get(sig, 0) > 0:
                        elig.append(("b", sig))
                need.append({"eligible": elig})
            if not _match_generic(need, avail):
                return False
        return True

    def rec(i, left, h_ind, h_buck, weight):
        if i == len(indiv) + len(bucket_sigs):
            if left != 0:
                return 0
            return weight if any(route_ok(rr, h_ind, h_buck)
                                 for rr in remapped) else 0
        if i < len(indiv):
            c = indiv[i]
            x = d[c]
            total = 0
            for h in range(min(x, left) + 1):
                if h:
                    h_ind[c] = h
                total += rec(i + 1, left - h, h_ind, h_buck,
                             weight * math.comb(x, h))
                if h:
                    del h_ind[c]
            return total
        sig = bucket_sigs[i - len(indiv)]
        x = bucket_totals[sig]
        total = 0
        for h in range(min(x, left) + 1):
            if h:
                h_buck[sig] = h
            total += rec(i + 1, left - h, h_ind, h_buck,
                         weight * math.comb(x, h))
            if h:
                del h_buck[sig]
        return total

    num = rec(0, 5, {}, {}, 1)
    return num, _denom(d)
