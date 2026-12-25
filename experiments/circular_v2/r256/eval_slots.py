"""Class compression and slot-allocation helpers for exact hand sweep."""
from collections import Counter
from math import comb

from experiments.circular_v2.r253 import tactic as T

STARTUP_TAGS = ("search", "xyz_summon", "revive", "summon_deck", "destroy",
                "draw", "set_szone", "negate", "removal", "granted_negate")


def is_startup(tactic):
    return any(x in STARTUP_TAGS for x in tactic.get("tags") or ())


def active_tactics(tactics, extra_c):
    out = []
    for t in tactics:
        if not t.get("engine_verified", True):
            continue
        E = t.get("E") or []
        if E and T.assign_slots(E, extra_c)[0] is None:
            continue
        out.append(t)
    return out


def build_classes(main_c, tactics, sem=None):
    sem = sem or {}
    clauses = []
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                clauses.append((z, s))
    groups = {}
    for cid, n in sorted(main_c.items()):
        cid, n = int(cid), int(n)
        if n <= 0:
            continue
        fl = sem.get(cid) or {}
        sig = tuple(bool(T.slot_matches(s, cid)) for _, s in clauses) +             (bool(fl.get("compromise")), bool(fl.get("brick")),
             bool(fl.get("hand_trap")))
        groups.setdefault(sig, []).append((cid, n))
    classes = []
    for sig, items in sorted(groups.items(),
                             key=lambda kv: (-sum(n for _, n in kv[1]),
                                             kv[1][0][0])):
        classes.append({"cids": sorted(c for c, _ in items),
                        "count": sum(n for _, n in items), "sig": sig,
                        "compromise": sig[-3], "brick": sig[-2],
                        "hand_trap": sig[-1]})
    cid_cls = {}
    for i, cl in enumerate(classes):
        for c in cl["cids"]:
            cid_cls[c] = i
    pre = []
    for t in tactics:
        hm, dm = [], []
        for z, dst in (("H", hm), ("D", dm)):
            for s in t.get(z) or ():
                mask = 0
                for i, cl in enumerate(classes):
                    cid = cl["cids"][0]
                    if T.slot_matches(s, cid):
                        mask |= (1 << i)
                dst.append(mask)
        et = []
        for s in t.get("E") or ():
            c = s.get("cid") if s.get("k") == "named" else \
                s.get("source_cid")
            if c is not None:
                et.append(int(c))
        pre.append({
            "tactic": t, "H": tuple(hm), "D": tuple(dm),
            "h_len": len(hm), "d_len": len(dm),
            "category": t.get("category"), "startup": is_startup(t),
            "tags": tuple(t.get("tags") or ()),
            "e_targets": tuple(et),
            "normal_summons": int(t.get("normal_summons") or 0),
            "h_any": 0 if not hm else sum(hm),
        })
    return classes, pre, cid_cls


def alloc(masks, counts):
    if not masks:
        return True
    n = len(counts)
    avail = list(counts)
    ms = sorted(masks, key=lambda m: bin(m).count("1"))

    def bt(k):
        if k == len(ms):
            return True
        m = ms[k]
        while m:
            lb = m & -m
            i = lb.bit_length() - 1
            if avail[i] > 0:
                avail[i] -= 1
                if bt(k + 1):
                    return True
                avail[i] += 1
            m -= lb
        return False
    return bt(0)


def enumerate_hands(counts, hand_size=5):
    n = len(counts)
    out = []
    h = [0] * n

    def rec(i, left, w):
        if i == n:
            if left == 0:
                out.append((tuple(h), w))
            return
        c = counts[i]
        for k in range(0, min(c, left) + 1):
            h[i] = k
            rec(i + 1, left - k, w * comb(c, k))
        h[i] = 0
    rec(0, hand_size, 1)
    return out


def deck_counts(deck):
    main = deck.get("main")
    extra = deck.get("extra")
    mc = Counter(int(x) for x in main) if not isinstance(main, dict) else         Counter({int(k): int(v) for k, v in main.items()})
    ec = Counter(int(x) for x in extra) if not isinstance(extra, dict) else         Counter({int(k): int(v) for k, v in extra.items()})
    return mc, ec
