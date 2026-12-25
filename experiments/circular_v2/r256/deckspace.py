"""Deck space helpers: legal seeds, proxy scoring, neighbors and Pareto."""
import random
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r253 import tactic as T

from . import constraints as K, eval_slots as ES, paths as P


def main_cids(pool):
    return [int(c) for c in pool.get("main_cids") or ()]


def extra_cids(pool):
    return [int(c) for c in pool.get("extra_cids") or ()]


def cap_for(rules, cid):
    return K.card_cap(rules, int(cid))


def tactic_named_need(t):
    need = Counter()
    for z in ("H", "D"):
        for s in t.get(z) or ():
            if s.get("k") == "named":
                need[int(s["cid"])] += 1
    return need


def tactic_support(main_counts, t):
    need = tactic_named_need(t)
    for c, n in need.items():
        if main_counts.get(c, 0) < n:
            return False
    for z in ("H", "D"):
        for s in t.get(z) or ():
            if s.get("k") == "match":
                if not any(main_counts.get(c, 0) > 0 and T.slot_matches(s, c)
                           for c in main_counts):
                    return False
    return True


def priority_pool(tactics, pool, sem):
    ids = main_cids(pool)
    part = {c: 0 for c in ids}
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                for c in ids:
                    if T.slot_matches(s, c):
                        part[c] += 1
    def key(c):
        fl = sem.get(c) or {}
        return (-part[c], 0 if fl.get("hand_trap") else 1,
                0 if fl.get("has_actions") else 1, int(c))
    return sorted(ids, key=key), part


def make_seed(pool, tactics, sem, rules, seed_tactics=None, mode="tactic",
              rng=None):
    rng = rng or random.Random(256)
    mains = main_cids(pool)
    extras = extra_cids(pool)
    main, extra = Counter(), Counter()
    ranking, part = priority_pool(tactics, pool, sem)
    def add_main(cid, n=1):
        cid = int(cid)
        if cid not in mains:
            return
        room = min(cap_for(rules, cid) - main.get(cid, 0),
                   int(rules.get("main_size", 40)) - sum(main.values()))
        if room > 0:
            main[cid] += min(int(n), room)
    def add_extra(cid, n=1):
        cid = int(cid)
        if cid not in extras:
            return
        room = min(cap_for(rules, cid) - extra.get(cid, 0),
                   int(rules.get("extra_max", 15)) - sum(extra.values()))
        if room > 0:
            extra[cid] += min(int(n), room)
    seeds = list(seed_tactics or tactics)
    if mode == "random":
        while sum(main.values()) < int(rules.get("main_size", 40)):
            c = rng.choice(mains)
            add_main(c, 1)
        for c in extras:
            if sum(extra.values()) >= int(rules.get("extra_max", 15)):
                break
            if rng.random() < 0.3:
                add_extra(c, 1)
        return {"main": dict(main), "extra": dict(extra)}
    seeds = sorted(seeds, key=lambda t: (len(t.get("H") or ()),
                                          -len(t.get("tags") or ()),
                                          t.get("id") or ""))
    if mode == "handtrap":
        seeds = []
    for t in seeds:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                if s.get("k") == "named":
                    add_main(s["cid"], 1)
                elif s.get("source_cid") is not None:
                    add_main(s["source_cid"], 1)
        for s in t.get("E") or ():
            c = s.get("cid") if s.get("k") == "named" else s.get("source_cid")
            if c is not None and extra.get(int(c), 0) == 0:
                add_extra(c, 1)
    target_main = int(rules.get("main_size", 40))
    if mode == "handtrap":
        ht = [c for c in ranking if (sem.get(c) or {}).get("hand_trap")]
        for c in ht[:max(1, len(ht) // 2)]:
            add_main(c, 1)
    while sum(main.values()) < target_main:
        best, best_key = None, None
        for c in ranking:
            if main.get(c, 0) >= cap_for(rules, c):
                continue
            before = sum(1 for t in tactics
                         if tactic_support(main, t))
            main[c] += 1
            after = sum(1 for t in tactics if tactic_support(main, t))
            main[c] -= 1
            fl = sem.get(c) or {}
            key = (-(after - before), 0 if fl.get("hand_trap") else 1,
                   0 if fl.get("has_actions") else 1,
                   main.get(c, 0), int(c))
            if best_key is None or key < best_key:
                best, best_key = c, key
        if best is None:
            break
        add_main(best, 1)
    # extra: targets of supported tactics, highest tactic count first
    et_count = Counter()
    for t in tactics:
        if not tactic_support(main, t):
            continue
        for s in t.get("E") or ():
            c = s.get("cid") if s.get("k") == "named" else s.get("source_cid")
            if c is not None and int(c) in extras:
                et_count[int(c)] += 1
    for c, _ in sorted(et_count.items(), key=lambda kv: (-kv[1], kv[0])):
        if sum(extra.values()) >= int(rules.get("extra_max", 15)):
            break
        if extra.get(c, 0) == 0:
            add_extra(c, 1)
    return {"main": dict(main), "extra": dict(extra)}


def normalize(main_c, extra_c, rules, pool):
    mset, eset = set(main_cids(pool)), set(extra_cids(pool))
    main = {int(k): int(v) for k, v in main_c.items()
            if int(v) > 0 and int(k) in mset}
    extra = {int(k): int(v) for k, v in extra_c.items()
             if int(v) > 0 and int(k) in eset}
    ok = K.validate_deck([c for c, n in main.items() for _ in range(n)],
                         [c for c, n in extra.items() for _ in range(n)],
                         rules)
    return main, extra, ok


def to_arrays(main_c, extra_c):
    return ([c for c, n in sorted(main_c.items()) for _ in range(n)],
            [c for c, n in sorted(extra_c.items()) for _ in range(n)])


def pareto(items, keys):
    """items: list of dicts with 'vec' list; return non-dominated indices."""
    out = []
    for i, a in enumerate(items):
        va = [a["vec"][k] for k in keys]
        dom = False
        for j, b in enumerate(items):
            if i == j:
                continue
            vb = [b["vec"][k] for k in keys]
            if all(y >= x for x, y in zip(va, vb)) and \
                    any(y > x for x, y in zip(va, vb)):
                dom = True
                break
        if not dom:
            out.append(i)
    return out
