"""Fast exact probability sweep over fixed candidate copy vectors."""
from collections import Counter
from math import comb

from . import tactic as T

_COMB = [[comb(n, k) if k <= n else 0 for k in range(6)]
         for n in range(41)]


def _compositions(total, k):
    out = []

    def rec(i, left, cur):
        if i == k - 1:
            out.append(tuple(cur + [left]))
            return
        for v in range(left + 1):
            rec(i + 1, left - v, cur + [v])
    rec(0, total, [])
    return out


def _alloc_idx(slots, counts):
    if not slots:
        return True
    order = sorted(slots, key=len)
    avail = list(counts)

    def bt(k):
        if k == len(order):
            return True
        for i in order[k]:
            if avail[i] > 0:
                avail[i] -= 1
                if bt(k + 1):
                    return True
                avail[i] += 1
        return False
    return bt(0)


class Sweep:
    def __init__(self, tactics, class_cids, hand_size=5,
                 extra_c=None, state=None, dup_idx=None):
        self.hand_size = hand_size
        self.class_cids = [int(c) for c in class_cids]
        self.dup_idx = (list(range(len(self.class_cids)))
                        if dup_idx is None else list(dup_idx))
        check_extra = extra_c is not None
        extra_c = extra_c or Counter()
        self.tactics = []
        for t in tactics:
            if T._state_ok(t, state):
                continue
            if check_extra and any(extra_c.get(int(s["cid"]), 0) < 1
                                   for s in t.get("E") or []):
                continue
            self.tactics.append(t)
        K = len(self.class_cids)
        self.pre = []
        for t in self.tactics:
            H, D = [], []
            for s in t.get("H") or []:
                H.append([i for i, c in enumerate(self.class_cids)
                          if T.slot_matches(s, c)])
            for s in t.get("D") or []:
                D.append([i for i, c in enumerate(self.class_cids)
                          if T.slot_matches(s, c)])
            self.pre.append({"H": H, "D": D})
        self.hands = []
        for h in _compositions(hand_size, K):
            hm = 0
            for idx, p in enumerate(self.pre):
                if _alloc_idx(p["H"], h):
                    hm |= 1 << idx
            self.hands.append((h, hm))

    def evaluate(self, x_counts, per_tactic=False):
        x = [int(v) for v in x_counts]
        denom = comb(sum(x), self.hand_size)
        K = len(x)
        hit_w = [0] * len(self.pre)
        uniq_w = [0] * len(self.pre)
        overlap = total_w = covered = 0
        dup_all = dup_cov = 0
        fail = Counter()
        for h, hm in self.hands:
            skip = False
            w = 1
            for i in range(K):
                hi = h[i]
                if hi > x[i]:
                    skip = True
                    break
                if hi:
                    w *= _COMB[x[i]][hi]
            if skip:
                continue
            total_w += w
            is_dup = any(h[i] >= 2 for i in self.dup_idx)
            if is_dup:
                dup_all += w
            if hm == 0:
                fail["hand_pattern_miss"] += w
                continue
            r = [x[i] - h[i] for i in range(K)]
            hits = []
            m = hm
            while m:
                low = m & -m
                idx = low.bit_length() - 1
                if _alloc_idx(self.pre[idx]["D"], r):
                    hits.append(idx)
                m ^= low
            if hits:
                covered += w
                if is_dup:
                    dup_cov += w
                for idx in hits:
                    hit_w[idx] += w
                if len(hits) == 1:
                    uniq_w[hits[0]] += w
                else:
                    overlap += w
            else:
                fail["hand_satisfied_deck_missing"] += w
        out = {
            "denominator": denom, "numerator": covered,
            "probability": covered / denom if denom else 0.0,
            "fraction": f"{covered}/{denom}",
            "weight_sum": total_w, "weight_sum_ok": total_w == denom,
            "overlap_weight": overlap, "unique_weight": covered - overlap,
            "failure_breakdown": dict(fail),
            "n_multisets": len(self.hands),
            "dup_all_weight": dup_all, "dup_covered_weight": dup_cov,
            "active_tactics": [self.tactics[i].get("id")
                               for i in range(len(self.pre)) if hit_w[i]],
            "n_active_tactics": sum(1 for i in range(len(self.pre))
                                    if hit_w[i]),
        }
        if per_tactic:
            out["per_tactic"] = [
                {"tactic_id": self.tactics[i].get("id"),
                 "covered_weight": hit_w[i], "unique_weight": uniq_w[i],
                 "active": hit_w[i] > 0}
                for i in range(len(self.pre))]
        return out
