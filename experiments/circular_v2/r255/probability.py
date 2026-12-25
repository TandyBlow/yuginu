"""Exact 5-card opening-hand probabilities with event-class compression."""
from collections import Counter
from functools import lru_cache
from math import comb


@lru_cache(maxsize=512)
def _dist_key(class_counts, hand_size):
    counts = list(class_counts)
    n = len(counts)
    out = []

    def rec(i, left, acc, w):
        if i == n:
            if left == 0:
                out.append((tuple(acc), w))
            return
        cnt = counts[i]
        for k in range(0, min(cnt, left) + 1):
            acc.append(k)
            rec(i + 1, left - k, acc, w * comb(cnt, k))
            acc.pop()
    rec(0, hand_size, [], 1)
    return tuple(out)


def _classes(deck_counts, hand_size, tracked):
    dc = Counter({int(k): int(v) for k, v in (deck_counts or {}).items()
                  if int(v) > 0})
    total = sum(dc.values())
    tracked = [int(x) for x in (tracked or ())]
    seen, cids = set(), []
    for c in tracked:
        if c not in seen:
            seen.add(c)
            cids.append(c)
    counts, names = [], []
    other = 0
    for c in cids:
        counts.append(dc.get(c, 0))
        names.append(c)
    for c, n in dc.items():
        if c not in seen:
            other += n
    if other > 0:
        counts.append(other)
        names.append(None)
    denom = comb(total, hand_size)
    hands = _dist_key(tuple(counts), hand_size)
    return {"cids": names, "counts": counts, "hands": hands,
            "denom": denom, "total": total, "hand_size": hand_size}


def _hand_dict(d, counts):
    hc = {}
    other = 0
    for i, name in enumerate(d["cids"]):
        if name is None:
            other += counts[i]
        else:
            hc[name] = counts[i]
    hc["__other__"] = other
    return hc


def distribution(deck_counts, hand_size=5, tracked=None):
    dc = Counter({int(k): int(v) for k, v in (deck_counts or {}).items() if int(v) > 0})
    return _classes(dc, hand_size, list(dc) if tracked is None else tracked)


def _req_counter(req):
    if isinstance(req, dict):
        return Counter({int(k): int(v) for k, v in req.items() if int(v) > 0})
    return Counter(int(x) for x in (req or ()))


def _event_tactic(hand, totals, hand_req, deck_need, extra_ok):
    if not extra_ok or any(hand.get(cid, 0) < n for cid, n in hand_req.items()):
        return False
    for cid, n in deck_need.items():
        if totals.get(cid, 0) - hand.get(cid, 0) < n:
            return False
    return True


def _prep_tactic(required_main, hand_req, required_extra, extra_counts):
    rm = _req_counter(required_main)
    hr = _req_counter(hand_req)
    dn = Counter()
    for cid, n in rm.items():
        need = n - hr.get(cid, 0)
        if need > 0:
            dn[cid] = need
    extra_ok = True
    for cid, n in _req_counter(required_extra).items():
        if int((extra_counts or {}).get(cid, 0)) < n and \
                int((extra_counts or {}).get(str(cid), 0)) < n:
            extra_ok = False
    return hr, dn, extra_ok


def prob_tactic(deck_counts, required_main, hand_req, required_extra=None,
                extra_counts=None, hand_size=5, dist=None):
    hr, dn, exok = _prep_tactic(required_main, hand_req, required_extra,
                                extra_counts)
    tracked = set(hr) | set(dn) | set(_req_counter(required_main))
    d = dist or distribution(deck_counts, hand_size, tracked)
    totals = Counter({int(k): int(v) for k, v in deck_counts.items()})
    num = 0
    for counts, w in d["hands"]:
        hc = _hand_dict(d, counts)
        if _event_tactic(hc, totals, hr, dn, exok):
            num += w
    return {"numerator": num, "denominator": d["denom"],
            "probability": num / d["denom"] if d["denom"] else 0.0,
            "extra_ok": exok, "hand_req": dict(hr), "deck_need": dict(dn),
            "n_classes": len(d["counts"]), "n_hands": len(d["hands"])}


def prob_any(deck_counts, tactic_specs, extra_counts=None, hand_size=5):
    preps, tracked = [], set()
    for t in tactic_specs:
        hr, dn, exok = _prep_tactic(t.get("required_main") or {},
                                    t.get("hand_req") or (),
                                    t.get("required_extra") or {},
                                    extra_counts)
        preps.append((t.get("id") or "", hr, dn, exok))
        tracked |= set(hr) | set(dn) | \
            set(_req_counter(t.get("required_main") or {}))
    d = distribution(deck_counts, hand_size, tracked)
    totals = Counter({int(k): int(v) for k, v in deck_counts.items()})
    num, both, per = 0, 0, Counter()
    for counts, w in d["hands"]:
        hc = _hand_dict(d, counts)
        hits = []
        for tid, hr, dn, exok in preps:
            if _event_tactic(hc, totals, hr, dn, exok):
                hits.append(tid)
                per[tid] += w
        if hits:
            num += w
            if len(hits) == 2:
                both += w
    return {"numerator": num, "denominator": d["denom"],
            "probability": num / d["denom"] if d["denom"] else 0.0,
            "per_tactic": {k: v / d["denom"] if d["denom"] else 0.0
                           for k, v in per.items()},
            "joint_both": both / d["denom"] if d["denom"] else 0.0}


def eval_events(deck_counts, events, tracked, hand_size=5):
    d = distribution(deck_counts, hand_size, tracked)
    totals = Counter({int(k): int(v) for k, v in deck_counts.items()})
    num = {name: 0 for name in events}
    for counts, w in d["hands"]:
        hc = _hand_dict(d, counts)
        for name, pred in events.items():
            if pred(hc, totals):
                num[name] += w
    return {name: {"numerator": num[name], "denominator": d["denom"],
                   "probability": num[name] / d["denom"] if d["denom"] else 0.0}
            for name in events}, d


def prob_req(deck_counts, predicate, hand_size=5, dist=None, tracked=None):
    d = dist or distribution(deck_counts, hand_size, tracked)
    totals = Counter({int(k): int(v) for k, v in deck_counts.items()})
    num = 0
    for counts, w in d["hands"]:
        hc = _hand_dict(d, counts)
        if predicate(hc, totals):
            num += w
    return {"numerator": num, "denominator": d["denom"],
            "probability": num / d["denom"] if d["denom"] else 0.0}


def prob_has_any(deck_counts, cids, hand_size=5):
    cs = set(int(c) for c in cids)
    return prob_req(deck_counts, lambda h, t: any(h.get(c, 0) > 0 for c in cs),
                    hand_size, tracked=cs)


def prob_has_all(deck_counts, cids, hand_size=5):
    cs = [int(c) for c in cids]
    return prob_req(deck_counts, lambda h, t: all(h.get(c, 0) > 0 for c in cs),
                    hand_size, tracked=set(cs))


def prob_target_in_deck(deck_counts, cid, hand_size=5):
    cid = int(cid)
    return prob_req(deck_counts, lambda h, t: t.get(cid, 0) - h.get(cid, 0) >= 1,
                    hand_size, tracked={cid})


def prob_target_in_hand(deck_counts, cid, hand_size=5):
    cid = int(cid)
    return prob_req(deck_counts, lambda h, t: h.get(cid, 0) >= 1,
                    hand_size, tracked={cid})
