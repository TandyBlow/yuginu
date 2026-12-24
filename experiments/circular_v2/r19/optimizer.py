"""40-card opening-coverage optimizer: exact tactic coverage, no card heuristics."""
import argparse
import copy
import heapq
import json
import math
import multiprocessing as mp
import random
import time
from collections import Counter

from ..r16 import decks
from . import coverage as CV
from . import paths
from . import substitutes as S

PROFILES = {
    "zhanji": {"deck_key": "user_zhanji", "groups": ["A_zhanji_vs_yaosheng"]},
    "yaosheng": {"deck_key": "user_yaosheng",
                 "groups": ["B_yaosheng_vs_zhanji", "C_r10_vs_zhanji"]},
}
PROGRAM_DECKS = {
    "zhanji": [],
    "yaosheng": ["r10_original", "r11_candidate"],
}
YDK_NAMES = {
    ("zhanji", 3): "zhanji_r19_free.ydk",
    ("zhanji", 2): "zhanji_r19_cap2.ydk",
    ("zhanji", 1): "zhanji_r19_singleton.ydk",
    ("yaosheng", 3): "yaosheng_r19_free.ydk",
    ("yaosheng", 2): "yaosheng_r19_cap2.ydk",
    ("yaosheng", 1): "yaosheng_r19_singleton.ydk",
}

_W_TACTICS = None
_W_EXTRA = None


def _init_worker(tactics, extra_counts):
    global _W_TACTICS, _W_EXTRA
    _W_TACTICS = tactics
    _W_EXTRA = extra_counts


def _worker_eval(deck_items):
    d = {int(k): int(v) for k, v in deck_items if int(v) > 0}
    r = CV.CoverageEngine(_W_TACTICS).evaluate(d, extra_counts=_W_EXTRA)
    return r["numerator"], r["denominator"], r["percent"]


def slim_tactics(tactics):
    out = []
    for t in tactics:
        clauses = []
        for cl in t.get("clauses") or [t]:
            clauses.append({
                "hand_min": dict(cl.get("hand_min") or {}),
                "hand_roles": copy.deepcopy(cl.get("hand_roles") or []),
                "generic_costs": copy.deepcopy(cl.get("generic_costs") or []),
                "deck_min": dict(cl.get("deck_min") or {}),
                "extra_min": dict(cl.get("extra_min") or {}),
                "static_false": cl.get("static_false", False)})
        out.append({"tactic_id": t.get("tactic_id"), "clauses": clauses,
                    "hand_min": dict(t.get("hand_min") or {}),
                    "random_required": bool(t.get("random_required")),
                    "extra_min": dict(t.get("extra_min") or {})})
    return out


def load_profile_tactics(profile, refined=True):
    name = "tactics_db_refined.json" if refined and (
        paths.OUT / "tactics_db_refined.json").exists() else "tactics_db.json"
    db = paths.read_json(paths.OUT / name)["tactics"]
    groups = PROFILES[profile]["groups"]
    ts = [t for t in db if t.get("ok") and t.get("deck_group") in groups
          and not t.get("random_required")]
    return slim_tactics(ts)


def deck_counts(deck_path):
    yd = decks.parse_ydk(str(deck_path))
    return Counter(int(x) for x in yd["main"]), list(yd["extra"])


def repair_cap(counts, cap, pool, total_target=40):
    c = {int(k): int(v) for k, v in counts.items() if v > 0}
    total = total_target if total_target is not None else sum(c.values())
    excess = 0
    for k in list(c):
        if c[k] > cap:
            excess += c[k] - cap
            c[k] = cap
    while sum(c.values()) < total:
        cand = [x for x in pool if c.get(x, 0) < cap]
        if not cand:
            raise ValueError(f"pool has no capacity for cap={cap}")
        cand.sort(key=lambda x: (c.get(x, 0), x))
        c[cand[0]] = c.get(cand[0], 0) + 1
    return Counter({k: v for k, v in c.items() if v > 0})


def _hypergeom_at_least(total, eligible, need, hand_size):
    if need <= 0:
        return math.comb(total, hand_size)
    out = 0
    for k in range(need, hand_size + 1):
        if k <= eligible and hand_size - k <= total - eligible:
            out += math.comb(eligible, k) * math.comb(
                total - eligible, hand_size - k)
    return out


def _clause_upper_bound(cl, deck, total, hand_size, denom):
    hm = cl.get("hand_min") or {}
    bounds = []
    if hm:
        s = sum(int(v) for v in hm.values())
        if s > hand_size:
            return 0
        prod = 1
        for c, n in hm.items():
            prod *= math.comb(int(deck.get(int(c), 0)), int(n))
        if not prod:
            return 0
        bounds.append(prod * math.comb(total - s, hand_size - s))
    for g in list(cl.get("hand_roles") or []) + list(
            cl.get("generic_costs") or []):
        need = int(g.get("need", 1))
        elig = g.get("eligible") or []
        if g.get("any") or not elig:
            bounds.append(denom)
        else:
            e = sum(int(deck.get(int(c), 0)) for c in elig)
            bounds.append(_hypergeom_at_least(total, e, need, hand_size))
    return min(bounds) if bounds else denom


def coverage_upper_bound_numerator(tactics, deck, extra_counts=None,
                                   hand_size=6):
    """Admissible union bound over hand_min and role clauses."""
    total = sum(deck.values())
    denom = math.comb(total, hand_size)
    bound = 0
    for t in tactics:
        if t.get("extra_min") and any(
                int((extra_counts or {}).get(int(c), 0)) < int(n)
                for c, n in t["extra_min"].items()):
            continue
        for cl in t.get("clauses") or [t]:
            bound += _clause_upper_bound(cl, deck, total, hand_size, denom)
    return min(bound, denom)


def hand_min_bound_numerator(tactics, deck, extra_counts=None, hand_size=6):
    """Compatibility alias for the admissible coverage union bound."""
    return coverage_upper_bound_numerator(tactics, deck, extra_counts,
                                          hand_size)


def build_classes(tactics, pool):
    hc, roles = set(), []
    seen = set()
    for t in tactics:
        for cl in t.get("clauses") or [t]:
            hc |= {int(c) for c in (cl.get("hand_min") or {})}
            hc |= {int(c) for c in (cl.get("deck_min") or {})}
            for g in list(cl.get("hand_roles") or []) + list(
                    cl.get("generic_costs") or []):
                if g.get("any"):
                    continue
                r = frozenset(int(x) for x in (g.get("eligible") or ()))
                if r and r not in seen:
                    seen.add(r)
                    roles.append(r)
    classes = []
    for c in sorted(set(int(x) for x in pool)):
        if c in hc:
            classes.append({"kind": "indiv", "codes": [c], "sig": None})
    buckets = {}
    for c in sorted(set(int(x) for x in pool)):
        if c in hc:
            continue
        sig = tuple(i for i, r in enumerate(roles) if c in r)
        buckets.setdefault(sig, []).append(c)
    for sig, codes in sorted(buckets.items(), key=lambda kv: kv[1]):
        classes.append({"kind": "bucket", "codes": sorted(codes),
                        "sig": list(sig)})
    return classes


def _class_total(counts, cls):
    return sum(counts.get(c, 0) for c in cls["codes"])


def _source_code(counts, cls):
    cs = [c for c in cls["codes"] if counts.get(c, 0) > 0]
    return sorted(cs, key=lambda c: (-counts[c], c))[0] if cs else None


def _target_code(counts, cls, cap):
    cs = [c for c in cls["codes"] if counts.get(c, 0) < cap]
    if not cs:
        return None
    cs.sort(key=lambda c: (0 if counts.get(c, 0) > 0 else 1, c))
    return cs[0]


def enumerate_class_moves(counts, classes, cap, fixed_min=None):
    fixed_min = fixed_min or {}
    moves = []
    for si, sc in enumerate(classes):
        if _class_total(counts, sc) <= 0:
            continue
        removable = [c for c in sc["codes"] if counts.get(c, 0) > 0 and
                     counts.get(c, 0) > fixed_min.get(int(c), 0)]
        if not removable:
            continue
        a = sorted(removable, key=lambda c: (-counts[c], c))[0]
        for ti, tc in enumerate(classes):
            if si == ti:
                continue
            b = _target_code(counts, tc, cap)
            if b is None:
                continue
            new = dict(counts)
            new[a] -= 1
            if new[a] <= 0:
                del new[a]
            new[b] = new.get(b, 0) + 1
            moves.append({"a": a, "b": b, "src": si, "tgt": ti,
                          "deck": new})
    return moves


def apply_move(counts, a, b):
    new = dict(counts)
    if new.get(a, 0) <= 0:
        return None
    new[a] -= 1
    if new[a] <= 0:
        del new[a]
    new[b] = new.get(b, 0) + 1
    return new


def branch_bound_from(start_counts, tactics, extra_counts, pool, cap,
                      pool_mp=None, max_depth=2, node_budget=160,
                      fixed_min=None):
    """Priority branch-and-bound over class moves from an incumbent deck."""
    classes = build_classes(tactics, pool)
    denom = math.comb(sum(start_counts.values()), 6)
    root = {int(k): int(v) for k, v in start_counts.items() if int(v) > 0}
    best_num, _r = _eval_deck(root, tactics, extra_counts)
    best_counts = dict(root)
    t0 = time.perf_counter()
    seen = {tuple(sorted(root.items()))}
    heap = []
    counter = 0
    evaluated = 1
    pruned = 0
    moves_checked = 0

    def push_children(counts, depth):
        nonlocal counter, pruned, moves_checked
        moves = enumerate_class_moves(Counter(counts), classes, cap,
                                      fixed_min=fixed_min)
        moves_checked += len(moves)
        for m in moves:
            sig = tuple(sorted((int(k), int(v))
                               for k, v in m["deck"].items() if int(v) > 0))
            if sig in seen:
                continue
            seen.add(sig)
            nd = dict(sig)
            ub = coverage_upper_bound_numerator(tactics, nd, extra_counts)
            if depth + 1 == max_depth and ub <= best_num:
                pruned += 1
                continue
            counter += 1
            heapq.heappush(heap, (-ub, depth + 1, counter, sig))

    push_children(root, 0)
    status = "BUDGET_EXHAUSTED"
    while heap and evaluated < node_budget:
        neg_ub, depth, _idx, sig = heapq.heappop(heap)
        ub = -neg_ub
        if ub <= best_num and depth == max_depth:
            pruned += 1
            continue
        counts = dict(sig)
        num, _r = _eval_deck(counts, tactics, extra_counts)
        evaluated += 1
        if num > best_num:
            best_num = num
            best_counts = dict(counts)
        if depth < max_depth:
            push_children(counts, depth)
    if not heap:
        status = "EXHAUSTED_WITHIN_DEPTH"
    return {
        "best_counts": best_counts, "numerator": best_num,
        "percent": round(100.0 * best_num / denom, 6),
        "status": status, "max_depth": max_depth,
        "node_budget": node_budget, "evaluated": evaluated,
        "pruned_leaf_bound": pruned, "moves_checked": moves_checked,
        "visited": len(seen), "global_upper_bound": denom,
        "depth_limited_local_search": True,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def _eval_deck(counts, tactics, extra_counts):
    r = CV.CoverageEngine(tactics).evaluate(
        {int(k): int(v) for k, v in counts.items() if v > 0},
        extra_counts=extra_counts)
    return r["numerator"], r


def evaluate_many(decks_list, tactics, extra_counts, pool=None):
    if pool is None:
        out = []
        for d in decks_list:
            num, r = _eval_deck(d, tactics, extra_counts)
            out.append((num, r))
        return out
    tasks = [tuple(sorted((int(k), int(v)) for k, v in d.items() if v > 0))
             for d in decks_list]
    res = pool.map(_worker_eval, tasks)
    return [(num, {"numerator": num, "denominator": den,
                   "percent": pct, "elapsed_sec": None})
            for num, den, pct in res]


def build_starts(profile, cap, pool, total_size=40, base_counts=None):
    key = PROFILES[profile]["deck_key"]
    if base_counts is None:
        base_counts, extra = deck_counts(paths.DECKS[key])
    else:
        _d, extra = deck_counts(paths.DECKS[key])
    starts = {}
    starts["human"] = repair_cap(base_counts, cap, pool, total_size)
    for pk in PROGRAM_DECKS[profile]:
        c, _e = deck_counts(paths.DECKS[pk])
        starts[pk] = repair_cap(c, cap, pool, total_size)
    for seed in (101, 202):
        rng = random.Random(seed)
        c = Counter()
        guard = 0
        while sum(c.values()) < total_size and guard < 5000:
            guard += 1
            avail = [x for x in pool if c.get(x, 0) < cap]
            if not avail:
                break
            c[rng.choice(avail)] += 1
        starts[f"random_{seed}"] = repair_cap(c, cap, pool, total_size)
    sp = Counter()
    idx = 0
    while sum(sp.values()) < total_size:
        c = pool[idx % len(pool)]
        if sp.get(c, 0) < cap:
            sp[c] += 1
        idx += 1
        if idx > len(pool) * cap * 2:
            break
    starts["spread"] = repair_cap(sp, cap, pool, total_size)
    # deliberately weak: strip clause-referenced codes, refill from pool
    hc = set()
    for t in load_profile_tactics(profile):
        for cl in t.get("clauses") or [t]:
            hc |= {int(x) for x in (cl.get("hand_min") or {})}
            hc |= {int(x) for x in (cl.get("deck_min") or {})}
    wk = Counter({k: v for k, v in base_counts.items() if k not in hc})
    need = total_size - sum(wk.values())
    cand = [x for x in pool if x not in hc]
    cand.sort(key=lambda x: (wk.get(x, 0), x))
    for _ in range(need):
        got = None
        for x in cand:
            if wk.get(x, 0) < cap:
                got = x
                break
        if got is None:
            break
        wk[got] = wk.get(got, 0) + 1
    wk = repair_cap(wk, cap, pool, total_size)
    starts["weak"] = wk
    # dedupe starts with identical counts
    uniq, seen = {}, set()
    for name, c in starts.items():
        sig = tuple(sorted(c.items()))
        if sig in seen:
            continue
        seen.add(sig)
        uniq[name] = c
    return uniq, extra


def optimize_from(start_counts, tactics, extra_counts, pool, cap, pool_mp=None,
                  max_rounds=4, use_two_card=True, fixed_min=None):
    classes = build_classes(tactics, pool)
    cur = Counter(start_counts)
    denom = math.comb(sum(cur.values()), 6)
    num0, r0 = _eval_deck(cur, tactics, extra_counts)
    history = [{"round": 0, "numerator": num0, "percent": r0["percent"],
                "move": None}]
    evals = 1
    t0 = time.perf_counter()
    last_ranked = []
    for rnd in range(1, max_rounds + 1):
        moves = enumerate_class_moves(cur, classes, cap, fixed_min=fixed_min)
        if not moves:
            break
        decks = [m["deck"] for m in moves]
        results = evaluate_many(decks, tactics, extra_counts, pool_mp)
        evals += len(moves)
        ranked = sorted(
            [(results[i][0], i, moves[i]) for i in range(len(moves))],
            key=lambda x: (-x[0], x[2]["a"], x[2]["b"]))
        last_ranked = ranked
        best_num, _bi, best_m = ranked[0]
        if best_num <= num0:
            break
        cur = Counter(best_m["deck"])
        num0 = best_num
        history.append({"round": rnd, "numerator": num0,
                        "percent": round(100.0 * num0 / denom, 6),
                        "move": {"a": best_m["a"], "b": best_m["b"]}})
    two_card = {"enabled": bool(use_two_card), "evaluated": 0,
                "improved": False}
    if use_two_card and last_ranked and not fixed_min:
        top = last_ranked[:8]
        pairs = []
        for i in range(len(top)):
            for j in range(i + 1, len(top)):
                m1, m2 = top[i][2], top[j][2]
                d1 = apply_move(cur, m1["a"], m1["b"])
                if d1 is None or d1.get(m1["b"], 0) > cap:
                    continue
                d2 = apply_move(d1, m2["a"], m2["b"])
                if d2 is None or d2.get(m2["b"], 0) > cap:
                    continue
                pairs.append((d1, d2, m1, m2))
        if pairs:
            res = evaluate_many([p[1] for p in pairs], tactics,
                                extra_counts, pool_mp)
            two_card["evaluated"] = len(pairs)
            evals += len(pairs)
            best_i = max(range(len(pairs)), key=lambda i: res[i][0])
            if res[best_i][0] > num0:
                num0 = res[best_i][0]
                cur = Counter(pairs[best_i][1])
                two_card["improved"] = True
                history.append({
                    "round": "two_card", "numerator": num0,
                    "percent": round(100.0 * num0 / denom, 6),
                    "move": [pairs[best_i][2], pairs[best_i][3]]})
    return {
        "best_counts": dict(cur), "numerator": num0,
        "percent": round(100.0 * num0 / denom, 6),
        "history": history, "evaluated": evals,
        "two_card": two_card,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "classes": len(classes)}


def v_table(tactics, deck, extra_counts, cap=3):
    rows = []
    total = CV.CoverageEngine(tactics).evaluate(deck, extra_counts)["numerator"]
    denom = math.comb(sum(deck.values()), 6)
    for code in sorted(deck):
        by_k = {}
        s = 0
        for k in range(0, min(int(deck[code]), cap) + 1):
            eng = CV.CoverageEngine(tactics, extra_codes=[code])
            r = eng.evaluate(deck, extra_counts=extra_counts,
                             fixed_hand={code: k})
            num = r["numerator"]
            by_k[str(k)] = {"numerator": num,
                            "probability": round(num / denom, 8),
                            "percent": round(100.0 * num / denom, 6)}
            s += num
        rows.append({
            "code": int(code), "name": decks.card_name(code),
            "copies": int(deck[code]),
            "v_by_k": by_k, "sum_k_numerator": s,
            "partition_matches_total": s == total})
    return {"total_numerator": total, "rows": rows}


def optimize_profile(profile, cap, workers=12, max_rounds=4,
                     use_two_card=True, branch_budget=160, branch_depth=2):
    tactics = load_profile_tactics(profile)
    key = PROFILES[profile]["deck_key"]
    base_counts, extra_list = deck_counts(paths.DECKS[key])
    extra_counts = Counter(extra_list)
    pool = S.v2_expand_pool(list(base_counts.elements()),
                            include_generic=False)
    starts, _extra = build_starts(profile, cap, pool)
    t0 = time.perf_counter()
    pool_mp = None
    if workers > 1 and len(tactics) >= 6:
        ctx = mp.get_context("spawn")
        pool_mp = ctx.Pool(processes=workers, initializer=_init_worker,
                           initargs=(tactics, dict(extra_counts)))
    results = {}
    try:
        for name, counts in starts.items():
            res = optimize_from(counts, tactics, extra_counts, pool, cap,
                                pool_mp=pool_mp, max_rounds=max_rounds,
                                use_two_card=use_two_card)
            results[name] = res
    finally:
        if pool_mp is not None:
            pool_mp.close()
            pool_mp.join()
    best_name = max(results, key=lambda n: results[n]["numerator"])
    best_counts = {int(k): int(v)
                   for k, v in results[best_name]["best_counts"].items()}
    bb = None
    if branch_budget > 0:
        bb = branch_bound_from(best_counts, tactics, extra_counts, pool, cap,
                               pool_mp=pool_mp, max_depth=branch_depth,
                               node_budget=branch_budget)
        if bb["numerator"] > results[best_name]["numerator"]:
            best_name = f"{best_name}+branch_bound"
            best_counts = {int(k): int(v)
                           for k, v in bb["best_counts"].items()}
    best_num, best_r = _eval_deck(best_counts, tactics, extra_counts)
    base_num, base_r = _eval_deck(base_counts, tactics, extra_counts)
    ydk = paths.ensure(paths.OUT / "decks") / YDK_NAMES[(profile, cap)]
    main_list = sorted(
        [c for c, n in best_counts.items() for _ in range(n)])
    decks.write_ydk(ydk, main_list, extra=extra_list)
    out = {
        "profile": profile, "cap": cap, "deck_key": key,
        "pool_size": len(pool), "tactics": len(tactics),
        "base": {"numerator": base_num, "percent": base_r["percent"]},
        "best": {"numerator": best_num, "percent": best_r["percent"],
                 "start": best_name, "counts": best_counts,
                 "ydk": paths.rel(ydk),
                 "main": main_list, "extra": extra_list},
        "starts": {n: {k: v for k, v in r.items() if k != "best_counts"}
                   for n, r in results.items()},
        "branch_bound": bb,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--profiles", nargs="+", default=["zhanji", "yaosheng"])
    p.add_argument("--caps", nargs="+", type=int, default=[3, 2, 1])
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--max-rounds", type=int, default=4)
    p.add_argument("--no-two-card", action="store_true")
    p.add_argument("--branch-budget", type=int, default=160)
    p.add_argument("--branch-depth", type=int, default=2)
    p.add_argument("--vtable", action="store_true")
    a = p.parse_args(argv)
    all_out = {}
    t0 = time.perf_counter()
    for prof in a.profiles:
        for cap in a.caps:
            out = optimize_profile(prof, cap, a.workers, a.max_rounds,
                                   not a.no_two_card, a.branch_budget,
                                   a.branch_depth)
            all_out[f"{prof}_cap{cap}"] = out
            print(json.dumps({
                "profile": prof, "cap": cap, "base_pct": out["base"]["percent"],
                "best_pct": out["best"]["percent"],
                "start": out["best"]["start"],
                "pool": out["pool_size"], "tactics": out["tactics"],
                "elapsed": out["elapsed_sec"]}, ensure_ascii=False))
    paths.write_json(paths.OUT / "deck_optimization.json", {
        "results": all_out, "elapsed_sec": round(time.perf_counter() - t0, 2)})
    if a.vtable:
        tables = {}
        for prof in a.profiles:
            for cap in a.caps:
                if cap != 3:
                    continue
                tactics = load_profile_tactics(prof)
                key = PROFILES[prof]["deck_key"]
                _bc, extra_list = deck_counts(paths.DECKS[key])
                best = all_out[f"{prof}_cap{cap}"]["best"]["counts"]
                tables[prof] = v_table(tactics, best, Counter(extra_list), cap)
        paths.write_json(paths.OUT / "v_table.json", tables)
        print(json.dumps({k: {"total": v["total_numerator"],
                              "rows": len(v["rows"]),
                              "all_partition": all(
                                  r["partition_matches_total"]
                                  for r in v["rows"])}
                          for k, v in tables.items()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
