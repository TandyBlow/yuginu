"""Deterministic empty-deck seed construction with hashed tie-breaks."""
import hashlib
from collections import Counter

from experiments.circular_v2.r253 import tactic as T
from experiments.circular_v2.r256 import deckspace as DS


def _h(*parts):
    raw = ":".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _slot_cid(s):
    return int(s["cid"]) if s.get("k") == "named" else (
        int(s["source_cid"]) if s.get("source_cid") is not None else None)


def make_seed(pool, tactics, sem, rules, seed=258):
    """Fill an empty deck via tactic slots and hashed tie-breaks."""
    mains = [int(c) for c in DS.main_cids(pool)]
    extras = [int(c) for c in DS.extra_cids(pool)]
    main, extra = Counter(), Counter()
    cap = lambda c: DS.cap_for(rules, c)
    limit = int(rules.get("main_size", 40))
    emax = int(rules.get("extra_max", 15))
    def add(cnt, c, n, lim):
        c = int(c)
        room = min(cap(c) - cnt.get(c, 0), lim - sum(cnt.values()))
        if room > 0:
            cnt[c] += min(int(n), room)
    part = Counter()
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                for c in mains:
                    if T.slot_matches(s, c):
                        part[c] += 1
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                c = _slot_cid(s)
                if c is not None and c in mains:
                    add(main, c, 1, limit)
        for s in t.get("E") or ():
            c = _slot_cid(s)
            if c is not None and c in extras and extra.get(c, 0) == 0:
                add(extra, c, 1, emax)
    ranking = sorted(mains, key=lambda c: (
        -part[c], 0 if (sem.get(c) or {}).get("hand_trap") else 1,
        0 if (sem.get(c) or {}).get("has_actions") else 1,
        _h(seed, "rank", c)))
    while sum(main.values()) < limit:
        best, best_key = None, None
        for c in ranking:
            if main.get(c, 0) >= cap(c):
                continue
            before = sum(1 for t in tactics if DS.tactic_support(main, t))
            main[c] += 1
            after = sum(1 for t in tactics if DS.tactic_support(main, t))
            main[c] -= 1
            fl = sem.get(c) or {}
            key = (-(after - before), 0 if fl.get("hand_trap") else 1,
                   0 if fl.get("has_actions") else 1, _h(seed, "fill", c))
            if best_key is None or key < best_key:
                best, best_key = c, key
        if best is None:
            break
        main[best] += 1
    et_count = Counter()
    for t in tactics:
        if not DS.tactic_support(main, t):
            continue
        for s in t.get("E") or ():
            c = _slot_cid(s)
            if c is not None and c in extras:
                et_count[c] += 1
    for c, _ in sorted(et_count.items(),
                       key=lambda kv: (-kv[1], _h(seed, "extra", kv[0]))):
        if sum(extra.values()) >= emax:
            break
        if extra.get(c, 0) == 0:
            add(extra, c, 1, emax)
    return {"main": dict(main), "extra": dict(extra)}
