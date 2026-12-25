"""Random legal deck baseline and exact restricted-core enumeration."""
import itertools
import random
from collections import Counter

from . import deckspace as DS, evaluate as EV, search as SR


def random_deck(pool, rules, rng):
    mains = DS.main_cids(pool)
    main = Counter()
    pool_cards = []
    for c in mains:
        pool_cards += [c] * DS.cap_for(rules, c)
    rng.shuffle(pool_cards)
    for c in pool_cards:
        if sum(main.values()) >= int(rules.get("main_size", 40)):
            break
        main[c] += 1
    extras = DS.extra_cids(pool)
    extra = Counter()
    ecards = []
    for c in extras:
        ecards += [c] * DS.cap_for(rules, c)
    rng.shuffle(ecards)
    for c in ecards:
        if sum(extra.values()) >= int(rules.get("extra_max", 15)):
            break
        extra[c] += 1
    ok = DS.K.validate_deck([c for c, n in main.items() for _ in range(n)],
                            [c for c, n in extra.items() for _ in range(n)],
                            rules)
    return {"main": dict(main), "extra": dict(extra)}, ok


def random_baseline(pool, tactics, sem, rules, n=20, seed=256, groups=None):
    rng = random.Random(int(seed))
    s = SR.Search(pool, tactics, sem, rules, groups=groups, deep=True,
                  max_evals=n * 2 + 10)
    out, seeds = [], []
    for i in range(int(n)):
        sd, ok = random_deck(pool, rules, rng)
        if not ok["ok"]:
            continue
        rec = s.evaluate(Counter(sd["main"]), Counter(sd["extra"]))
        if rec is not None:
            rec["seed_index"] = i
            out.append(rec)
            seeds.append({"index": i, "seed": int(seed) + i})
    return {"decks": out, "seeds": seeds, "n": len(out)}


def select_core(pool, tactics, k=5):
    cnt = Counter()
    for t in tactics:
        for z in ("H", "D"):
            for s in t.get(z) or ():
                if s.get("k") == "named":
                    cnt[int(s["cid"])] += 1
                elif s.get("source_cid") is not None:
                    cnt[int(s["source_cid"])] += 1
    mains = set(DS.main_cids(pool))
    ranked = [c for c, _ in cnt.most_common() if c in mains]
    for c in DS.priority_pool(tactics, pool, {})[0]:
        if len(ranked) >= k:
            break
        if c not in ranked:
            ranked.append(c)
    return ranked[:k]


def _fillers(pool, rules, core, tactics):
    ranking, part = DS.priority_pool(tactics, pool, {})
    rev = sorted([c for c in DS.main_cids(pool) if c not in set(core)],
                 key=lambda c: (part.get(c, 0), c))
    out = []
    for c in rev:
        cap = DS.cap_for(rules, c)
        out += [c] * cap
        if len(out) >= int(rules.get("main_size", 40)):
            break
    return out


def exact_core_enum(pool, tactics, sem, rules, core_cids=None, k=4,
                    extra_cids=None, groups=None, max_results=15,
                    max_combos=None):
    core = list(core_cids or select_core(pool, tactics, k=k))[:k]
    cap = int(rules.get("copy_limit", 3))
    fillers = _fillers(pool, rules, core, tactics)
    if len(fillers) + len(core) * cap < int(rules.get("main_size", 40)):
        return {"ok": False, "error": "pool_too_small_for_fillers",
                "core": core}
    if extra_cids is None:
        ec = set()
        for t in tactics:
            for s in t.get("E") or ():
                c = s.get("cid") if s.get("k") == "named" else \
                    s.get("source_cid")
                if c is not None and int(c) in set(DS.extra_cids(pool)):
                    ec.add(int(c))
        extra_cids = sorted(ec)[:int(rules.get("extra_max", 15))]
    extra_arr = list(extra_cids)
    s = SR.Search(pool, tactics, sem, rules, groups=groups, deep=True,
                  max_evals=10 ** 9)
    combos = list(itertools.product(range(cap + 1), repeat=len(core)))
    if max_combos is not None:
        combos = combos[:int(max_combos)]
    evaluated, skipped = [], 0
    for vec in combos:
        need = int(rules.get("main_size", 40)) - sum(vec)
        if need < 0 or need > len(fillers):
            skipped += 1
            continue
        main = Counter({c: n for c, n in zip(core, vec) if n > 0})
        for c in fillers[:need]:
            main[c] += 1
        rec = s.evaluate(main, Counter(extra_arr))
        if rec is None:
            skipped += 1
            continue
        rec["core_vec"] = dict(zip(core, vec))
        evaluated.append(rec)
    keys = SR.AXES["target"] if groups and "target" in groups else \
        SR.AXES["free"]
    def vec_of(r):
        return tuple(r["vec"].get(x, 0.0) for x in keys)
    best = max(evaluated, key=vec_of) if evaluated else None
    pidx = DS.pareto([{"vec": r["vec"]} for r in evaluated], keys)
    top = sorted(evaluated, key=vec_of, reverse=True)[:max_results]
    return {
        "ok": True, "core_cids": core, "copy_limit": cap,
        "fillers_sample": fillers[:8], "extra_cids": extra_arr,
        "space_size": len(combos), "n_evaluated": len(evaluated),
        "n_skipped": skipped, "keys": keys,
        "best": {"main": best["main"], "extra": best["extra"],
                 "vec": best["vec"], "core_vec": best["core_vec"]}
        if best else None,
        "top": [{"main": r["main"], "extra": r["extra"], "vec": r["vec"],
                 "core_vec": r["core_vec"]} for r in top],
        "n_pareto": len(pidx),
        "pareto_core_vecs": [evaluated[i]["core_vec"] for i in pidx[:20]],
        "note": "exhaustive over core card counts; other cards fixed fillers",
    }
