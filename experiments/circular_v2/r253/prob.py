"""Exact 5-card hand probabilities: multiset compression over card classes."""
import json
from collections import Counter
from math import comb

from . import tactic as T


def _clauses(tactics):
    seen, out = {}, []
    for t in tactics:
        for z in ("H", "D", "E"):
            for s in t.get(z) or []:
                key = (z, json.dumps(T.slot_key(s), sort_keys=True,
                                     ensure_ascii=False))
                if key not in seen:
                    seen[key] = len(out)
                    out.append((z, s))
    return out


def build_classes(deck_c, tactics):
    clauses = _clauses(tactics)
    groups = {}
    for cid, n in deck_c.items():
        cid, n = int(cid), int(n)
        if n <= 0:
            continue
        sig = tuple(T.slot_matches(s, cid) for _, s in clauses)
        groups.setdefault(sig, []).append((cid, n))
    classes = []
    for sig, items in sorted(groups.items(),
                             key=lambda kv: (-sum(n for _, n in kv[1]),
                                             kv[1][0][0])):
        classes.append({"cids": sorted(c for c, _ in items),
                        "count": sum(n for _, n in items), "sig": sig})
    pre = []
    for t in tactics:
        e = {"tactic": t, "H": [], "D": []}
        for z in ("H", "D"):
            for s in t.get(z) or []:
                mask = tuple(bool(T.slot_matches(s, cl["cids"][0]))
                             for cl in classes)
                e[z].append(mask)
        pre.append(e)
    return classes, pre


def enumerate_hands(classes, hand_size=5):
    counts = [c["count"] for c in classes]
    out = []

    def rec(i, left, h, w):
        if i == len(counts):
            if left == 0:
                out.append((tuple(h), w))
            return
        for k in range(0, min(counts[i], left) + 1):
            h.append(k)
            rec(i + 1, left - k, h, w * comb(counts[i], k))
            h.pop()
    rec(0, hand_size, [], 1)
    out.sort(key=lambda x: x[0])
    return out


def alloc(slots, counts):
    if not slots:
        return True
    n = len(counts)
    order = sorted(slots, key=lambda m: sum(m))
    avail = list(counts)

    def bt(k):
        if k == len(order):
            return True
        m = order[k]
        for i in range(n):
            if m[i] and avail[i] > 0:
                avail[i] -= 1
                if bt(k + 1):
                    return True
                avail[i] += 1
        return False
    return bt(0)


def _extra_ok(t, extra_c):
    for s in t.get("E") or []:
        if extra_c.get(int(s["cid"]), 0) < 1:
            return False
    return True


def evaluate(deck_c, extra_c, tactics, hand_size=5, state=None,
             per_tactic=False):
    deck_c = Counter({int(k): int(v) for k, v in deck_c.items() if int(v) > 0})
    total = sum(deck_c.values())
    denom = comb(total, hand_size)
    classes, pre = build_classes(deck_c, tactics)
    counts_vec = [c["count"] for c in classes]
    hands = enumerate_hands(classes, hand_size)
    active = []
    for p in pre:
        t = p["tactic"]
        if T._state_ok(t, state):
            continue
        if not _extra_ok(t, extra_c or Counter()):
            continue
        active.append(p)
    hit_w = [0] * len(active)
    uniq_w = [0] * len(active)
    overlap_w = total_w = covered_w = 0
    fail = Counter()
    for h, w in hands:
        total_w += w
        r = tuple(counts_vec[i] - h[i] for i in range(len(classes)))
        hits = []
        any_h = False
        for idx, p in enumerate(active):
            hok = alloc(p["H"], h)
            if hok:
                any_h = True
                if alloc(p["D"], r):
                    hits.append(idx)
        if hits:
            covered_w += w
            for idx in hits:
                hit_w[idx] += w
            if len(hits) == 1:
                uniq_w[hits[0]] += w
            else:
                overlap_w += w
        else:
            fail["hand_satisfied_deck_missing" if any_h
                 else "hand_pattern_miss"] += w
    out = {
        "deck_size": total, "hand_size": hand_size,
        "denominator": denom, "numerator": covered_w,
        "probability": covered_w / denom if denom else 0.0,
        "fraction": f"{covered_w}/{denom}",
        "overlap_weight": overlap_w,
        "unique_weight": covered_w - overlap_w,
        "covered_weight": covered_w,
        "failure_breakdown": dict(fail),
        "weight_sum": total_w, "weight_sum_ok": total_w == denom,
        "n_classes": len(classes), "n_multisets": len(hands),
        "n_active_tactics": len(active),
        "class_cids": [c["cids"] for c in classes],
    }
    if per_tactic:
        out["per_tactic"] = [
            {"tactic_id": active[i]["tactic"].get("id"),
             "covered_weight": hit_w[i],
             "unique_weight": uniq_w[i]}
            for i in range(len(active))]
    return out
