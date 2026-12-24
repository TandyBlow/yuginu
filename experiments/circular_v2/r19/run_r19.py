"""R19 unified CLI: tactics, constraints, deck optimization, validation."""
import argparse
import csv
import json
import multiprocessing as mp
import random
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from . import paths
from . import optimizer as OPT
from . import substitutes as S


def _parse_codes(vals):
    out = []
    for v in vals or []:
        for tok in str(v).replace(",", " ").split():
            if tok:
                out.append(int(tok))
    return out


def _parse_fixed(vals):
    out = {}
    for v in vals or []:
        for tok in str(v).replace(",", " ").split():
            if not tok:
                continue
            if ":" in tok:
                c, n = tok.split(":", 1)
                out[int(c)] = int(n)
            else:
                out[int(tok)] = 1
    return out


def _load_tactics(db_path=None, groups=None, ydk_path=None, profile=None):
    p = Path(db_path) if db_path else (paths.OUT / "tactics_db_refined.json")
    if not p.exists():
        p = paths.OUT / "tactics_db.json"
    db = paths.read_json(p)["tactics"]
    if groups is None and profile:
        groups = OPT.PROFILES[profile]["groups"]
    ts = [t for t in db if t.get("ok") and not t.get("random_required")]
    if groups:
        ts = [t for t in ts if t.get("deck_group") in groups]
    elif ydk_path:
        yp = str(Path(ydk_path).resolve())
        matched = []
        for t in ts:
            sp = t.get("self_deck")
            if sp:
                try:
                    if str((paths.ROOT / sp).resolve()) == yp:
                        matched.append(t)
                except Exception:
                    pass
        if matched:
            ts = matched
    return OPT.slim_tactics(ts)


def _custom_starts(base_counts, cap, pool, total_size, tactics):
    starts = {"human": OPT.repair_cap(base_counts, cap, pool, total_size)}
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
        starts[f"random_{seed}"] = OPT.repair_cap(c, cap, pool, total_size)
    sp = Counter()
    idx = 0
    while sum(sp.values()) < total_size:
        c = pool[idx % len(pool)]
        if sp.get(c, 0) < cap:
            sp[c] += 1
        idx += 1
        if idx > len(pool) * cap * 2:
            break
    starts["spread"] = OPT.repair_cap(sp, cap, pool, total_size)
    hc = set()
    for t in tactics:
        for cl in t.get("clauses") or [t]:
            hc |= {int(x) for x in (cl.get("hand_min") or {})}
            hc |= {int(x) for x in (cl.get("deck_min") or {})}
    wk = Counter({k: v for k, v in base_counts.items() if k not in hc})
    need = total_size - sum(wk.values())
    cand = sorted([x for x in pool if x not in hc],
                  key=lambda x: (wk.get(x, 0), x))
    for _ in range(need):
        got = next((x for x in cand if wk.get(x, 0) < cap), None)
        if got is None:
            break
        wk[got] = wk.get(got, 0) + 1
    starts["weak"] = OPT.repair_cap(wk, cap, pool, total_size)
    uniq, seen = {}, set()
    for n, c in starts.items():
        sig = tuple(sorted(c.items()))
        if sig in seen:
            continue
        seen.add(sig)
        uniq[n] = c
    return uniq


def _enforce_fixed(counts, fixed, cap, pool, total_size):
    c = Counter(counts)
    for code, need in fixed.items():
        if need > cap:
            raise ValueError(f"fixed count {code}:{need} exceeds cap {cap}")
        c[code] = max(c.get(code, 0), need)
    # remove excess from non-fixed / above-min cards
    while sum(c.values()) > total_size:
        rem = [x for x in sorted(c) if c[x] > fixed.get(x, 0)]
        if not rem:
            raise ValueError("fixed requirements exceed main size")
        rem.sort(key=lambda x: (-c[x], x))
        c[rem[0]] -= 1
        if c[rem[0]] <= 0:
            del c[rem[0]]
    if sum(c.values()) < total_size:
        c = OPT.repair_cap(c, cap, pool, total_size)
    return c


def cmd_discover_tactics(a):
    from . import tactic_db
    t0 = time.perf_counter()
    tactics = tactic_db.build_from_r18()
    rows = tactic_db.summarize(tactics)
    out = {"n": len(tactics), "ok": sum(1 for t in tactics if t.get("ok")),
           "tactics": tactics,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(a.out_json or (paths.OUT / "tactics_db.json"), out)
    paths.write_csv(a.out_csv or (paths.OUT / "tactics_db.csv"), rows)
    return {"n": out["n"], "ok": out["ok"],
            "elapsed_sec": out["elapsed_sec"]}


def cmd_extract_constraints(a):
    from . import constraint_validate as CV
    from . import subset_experiment as SE
    for cid in a.cases:
        out_p = paths.OUT / f"subsets_{cid}.json"
        if a.resume and out_p.exists():
            continue
        SE.run_case(cid, workers=a.workers, local_budget=a.local_budget,
                    local_time=a.local_time, full_budget=a.full_budget,
                    full_time=a.full_time)
    res = CV.run_validation(a.iterations)
    return res


def cmd_optimize_deck(a):
    if a.ydk:
        return _custom_optimize(a)
    all_out = {}
    t0 = time.perf_counter()
    for prof in a.profiles:
        for cap in a.caps:
            out = OPT.optimize_profile(prof, cap, a.workers, a.max_rounds,
                                       not a.no_two_card)
            if a.out_ydk:
                dst = Path(a.out_ydk)
                src = paths.ROOT / out["best"]["ydk"] \
                    if not Path(out["best"]["ydk"]).is_absolute() \
                    else Path(out["best"]["ydk"])
                if src.exists():
                    decks.write_ydk(dst, out["best"]["main"],
                                    extra=out["best"]["extra"])
                    out["best"]["ydk"] = paths.rel(dst)
            all_out[f"{prof}_cap{cap}"] = out
    obj = {"results": all_out,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(a.out_json or (paths.OUT / "deck_optimization.json"),
                     obj)
    rows = []
    for k, v in all_out.items():
        rows.append({"profile": v["profile"], "cap": v["cap"],
                     "base_percent": v["base"]["percent"],
                     "best_percent": v["best"]["percent"],
                     "start": v["best"]["start"], "pool": v["pool_size"],
                     "tactics": v["tactics"], "ydk": v["best"]["ydk"],
                     "elapsed_sec": v["elapsed_sec"]})
    paths.write_csv(a.out_csv or (paths.OUT / "deck_optimization.csv"), rows)
    if a.report:
        from . import reports_r19
        reports_r19.write_optimization_report()
    return {"results": {k: {"base_percent": v["base"]["percent"],
                            "best_percent": v["best"]["percent"],
                            "ydk": v["best"]["ydk"]}
                        for k, v in all_out.items()}}


def _custom_optimize(a):
    t0 = time.perf_counter()
    ydk = Path(a.ydk)
    yd = decks.parse_ydk(str(ydk))
    base_counts = Counter(int(x) for x in yd["main"])
    extra = list(yd["extra"])
    if a.extra:
        extra = list(decks.parse_ydk(str(a.extra))["extra"])
    cap = int(a.cap)
    total_size = int(a.main_size)
    base_codes = list(base_counts.elements())
    if a.pool:
        pool = sorted(set(base_codes) | set(_parse_codes(a.pool)))
    else:
        pool = S.v2_expand_pool(base_codes, include_generic=False)
    forbid = set(_parse_codes(a.forbid))
    fixed = _parse_fixed(a.fixed)
    for c in fixed:
        forbid.discard(c)
    pool = [c for c in pool if c not in forbid]
    for c in fixed:
        if c not in pool:
            pool.append(c)
    pool = sorted(set(pool))
    tactics = _load_tactics(a.incremental_db, a.groups, a.ydk, a.profile)
    if not tactics:
        raise ValueError("no tactic matches the given deck/groups")
    extra_counts = Counter(extra)
    starts = _custom_starts(base_counts, cap, pool, total_size, tactics)
    starts = {n: _enforce_fixed(c, fixed, cap, pool, total_size)
              for n, c in starts.items()}
    pool_mp = None
    if a.workers > 1 and len(tactics) >= 6:
        ctx = mp.get_context("spawn")
        pool_mp = ctx.Pool(processes=a.workers, initializer=OPT._init_worker,
                           initargs=(tactics, dict(extra_counts)))
    results = {}
    try:
        for name, counts in starts.items():
            results[name] = OPT.optimize_from(
                counts, tactics, extra_counts, pool, cap, pool_mp=pool_mp,
                max_rounds=a.max_rounds, use_two_card=False,
                fixed_min=fixed or None)
    finally:
        if pool_mp is not None:
            pool_mp.close()
            pool_mp.join()
    best_name = max(results, key=lambda n: results[n]["numerator"])
    best_counts = {int(k): int(v)
                   for k, v in results[best_name]["best_counts"].items()}
    num, r = OPT._eval_deck(best_counts, tactics, extra_counts)
    base_num, base_r = OPT._eval_deck(base_counts, tactics, extra_counts)
    out_ydk = Path(a.out_ydk or (paths.OUT / "decks" / "custom_r19.ydk"))
    main_list = sorted([c for c, n in best_counts.items()
                        for _ in range(n)])
    decks.write_ydk(out_ydk, main_list, extra=extra)
    out = {
        "ydk": paths.rel(ydk), "profile": a.profile, "cap": cap,
        "main_size": total_size, "pool_size": len(pool),
        "forbid": sorted(forbid), "fixed": fixed,
        "tactics": len(tactics),
        "base": {"numerator": base_num, "percent": base_r["percent"]},
        "best": {"numerator": num, "percent": r["percent"],
                 "start": best_name, "counts": best_counts,
                 "ydk": paths.rel(out_ydk), "main": main_list,
                 "extra": extra},
        "starts": {n: {k: v for k, v in rr.items()
                       if k != "best_counts"}
                   for n, rr in results.items()},
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(a.out_json or (paths.OUT / "custom_optimization.json"),
                     out)
    with open(a.out_csv or (paths.OUT / "custom_optimization.csv"), "w",
              encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "start", "numerator", "percent", "evaluated", "classes"])
        w.writeheader()
        for n, rr in results.items():
            w.writerow({"start": n, "numerator": rr["numerator"],
                        "percent": rr["percent"],
                        "evaluated": rr["evaluated"],
                        "classes": rr["classes"]})
    if a.report:
        from . import reports_r19
        reports_r19.write_optimization_report()
    return {"base_percent": base_r["percent"],
            "best_percent": r["percent"], "ydk": paths.rel(out_ydk),
            "pool_size": len(pool), "tactics": len(tactics)}


def cmd_validate_deck(a):
    from . import acceptance as AC
    if not a.ydk:
        res = AC.run_acceptance(a.samples, a.budget, a.time_limit,
                                a.workers, not a.no_sensitivity)
        return res
    ydk = Path(a.ydk)
    yd = decks.parse_ydk(str(ydk))
    prof = a.profile or "zhanji"
    base_self = paths.DECKS[OPT.PROFILES[prof]["deck_key"]]
    opp = a.opponent_deck
    if not opp:
        opp_map = {"zhanji": "user_yaosheng", "yaosheng": "user_zhanji"}
        opp = paths.DECKS[opp_map[prof]]
    variants = {
        "base": (str(paths.ROOT / base_self), str(paths.ROOT / opp)),
        "custom": (str(ydk), str(Path(opp).resolve()
                               if Path(opp).is_absolute()
                               else paths.ROOT / opp)),
    }
    seeds = list(range(AC.SEED_START, AC.SEED_START + a.samples))
    tasks = []
    for label, (sd, od) in variants.items():
        for seed in seeds:
            tasks.append({"variant": label, "profile": prof, "seed": seed,
                          "self_deck": sd, "opp_deck": od,
                          "budget": a.budget, "time_limit": a.time_limit})
    ctx = mp.get_context("spawn")
    with ctx.Pool(processes=a.workers) as pool:
        recs = list(pool.imap_unordered(AC._eval_task, tasks, chunksize=1))
    summary = {}
    for label in variants:
        rs = [r for r in recs if r["variant"] == label]
        n = len(rs)
        wins = sum(1 for r in rs if r["category"] == "win_confirmed")
        summary[label] = {"n": n, "wins": wins,
                          "win_rate": round(wins / n, 4) if n else 0.0,
                          "ci95": paths.wilson(wins, n),
                          "categories": dict(Counter(r["category"]
                                                     for r in rs))}
    b = {r["seed"]: r["category"] == "win_confirmed"
         for r in recs if r["variant"] == "base"}
    o = {r["seed"]: r["category"] == "win_confirmed"
         for r in recs if r["variant"] == "custom"}
    ss = sorted(set(b) & set(o))
    paired = paths.paired_diff_ci([o[s] for s in ss], [b[s] for s in ss])
    tactics = _load_tactics(a.incremental_db, a.groups, str(ydk), prof)
    extra_counts = Counter(yd.get("extra") or [])
    base_counts = Counter(int(x) for x in
                          decks.parse_ydk(str(paths.ROOT / base_self))["main"])
    custom_counts = Counter(int(x) for x in yd["main"])
    cv = {
        "custom": OPT._eval_deck(custom_counts, tactics, extra_counts)[1]
        if tactics else None,
        "base": OPT._eval_deck(base_counts, tactics, extra_counts)[1]
        if tactics else None}
    out = {"ydk": str(ydk), "profile": prof, "samples": a.samples,
           "budget": a.budget, "time_limit": a.time_limit,
           "summary": summary, "paired_custom_minus_base": paired,
           "coverage": cv, "records_n": len(recs)}
    paths.write_json(a.out_json or (paths.OUT / "validate_deck.json"), out)
    if a.report:
        from . import reports_r19
        reports_r19.write_optimization_report()
    return out


def cmd_report(a):
    from . import reports_r19
    return reports_r19.write_all()


def build_parser():
    p = argparse.ArgumentParser(prog="run_r19")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--budget", type=int, default=400)
        sp.add_argument("--time-limit", type=float, default=5.0)
        sp.add_argument("--seed", type=int, default=1)
        sp.add_argument("--info-mode", default="public_info")
        sp.add_argument("--backend", default="ocgcore")
        sp.add_argument("--workers", type=int, default=8)
        sp.add_argument("--multiprocess", action="store_true")
        sp.add_argument("--resume", action="store_true")
        sp.add_argument("--out-json", default=None)
        sp.add_argument("--out-csv", default=None)

    sp = sub.add_parser("discover_tactics")
    common(sp)
    sp.set_defaults(func=cmd_discover_tactics)

    sp = sub.add_parser("extract_constraints")
    common(sp)
    sp.add_argument("--cases", nargs="+", default=[
        "D1_A_zhanji_vs_yaosheng_seed7",
        "D2_B_yaosheng_vs_zhanji_seed7"])
    sp.add_argument("--iterations", type=int, default=2)
    sp.add_argument("--local-budget", type=int, default=120)
    sp.add_argument("--local-time", type=float, default=3.0)
    sp.add_argument("--full-budget", type=int, default=400)
    sp.add_argument("--full-time", type=float, default=5.0)
    sp.set_defaults(func=cmd_extract_constraints)

    sp = sub.add_parser("optimize_deck")
    common(sp)
    sp.add_argument("--profiles", nargs="+", default=["zhanji", "yaosheng"])
    sp.add_argument("--caps", nargs="+", type=int, default=[3, 2, 1])
    sp.add_argument("--ydk", default=None)
    sp.add_argument("--profile", default=None)
    sp.add_argument("--groups", nargs="+", default=None)
    sp.add_argument("--pool", nargs="+", default=None)
    sp.add_argument("--main-size", type=int, default=40)
    sp.add_argument("--cap", type=int, default=3)
    sp.add_argument("--fixed", nargs="+", default=None)
    sp.add_argument("--forbid", nargs="+", default=None)
    sp.add_argument("--extra", default=None)
    sp.add_argument("--max-rounds", type=int, default=4)
    sp.add_argument("--no-two-card", action="store_true")
    sp.add_argument("--incremental-db", default=None)
    sp.add_argument("--out-ydk", default=None)
    sp.add_argument("--report", action="store_true")
    sp.set_defaults(func=cmd_optimize_deck)

    sp = sub.add_parser("validate_deck")
    common(sp)
    sp.add_argument("--ydk", default=None)
    sp.add_argument("--profile", default=None)
    sp.add_argument("--groups", nargs="+", default=None)
    sp.add_argument("--opponent-deck", default=None)
    sp.add_argument("--samples", type=int, default=100)
    sp.add_argument("--incremental-db", default=None)
    sp.add_argument("--no-sensitivity", action="store_true")
    sp.add_argument("--report", action="store_true")
    sp.set_defaults(func=cmd_validate_deck)

    sp = sub.add_parser("report")
    sp.set_defaults(func=cmd_report)

    sp = sub.add_parser("interference")
    common(sp)
    sp.add_argument("--case", default="D1_A_zhanji_vs_yaosheng_seed7")
    def _run(a):
        from . import interference_r19 as IR
        return IR.run_experiment(a.case)
    sp.set_defaults(func=_run)

    sp = sub.add_parser("coverage")
    common(sp)
    def _run_cov(a):
        from . import coverage_eval as CE
        return CE.main([])
    sp.set_defaults(func=_run_cov)

    return p


def main(argv=None):
    p = build_parser()
    a = p.parse_args(argv)
    res = a.func(a)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
