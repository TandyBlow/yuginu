"""Deck optimizer driven by the corrected R20 tactic DB."""
import multiprocessing as mp
import time
from collections import Counter

from ..r16 import decks
from ..r19 import coverage as CV
from ..r19 import optimizer as O
from ..r19 import substitutes as S
from . import paths

CAP_LABEL = {3: "free", 2: "cap2", 1: "singleton"}


def clean_db(path=None):
    db = paths.read_json(path or (paths.OUT / "tactics_db_fixed.json"))
    for t in db.get("tactics") or []:
        if not t.get("ok"):
            continue
        for cl in t.get("clauses") or []:
            cl.pop("_role_ok", None)
    return db


def load_fixed_tactics(profile, db=None):
    db = db or clean_db()
    groups = O.PROFILES[profile]["groups"]
    ts = [t for t in db["tactics"] if t.get("ok") and
          t.get("deck_group") in groups and not t.get("random_required")]
    return O.slim_tactics(ts)


def human_deck(profile):
    key = O.PROFILES[profile]["deck_key"]
    return O.deck_counts(paths.ROOT / paths.DECKS[key])


def static_eval(tactics, counts, extra_c, denominator_total=40):
    r = CV.CoverageEngine(tactics).evaluate(
        {int(k): int(v) for k, v in counts.items() if int(v) > 0},
        extra_counts=extra_c)
    return {"numerator": r["numerator"], "denominator": r["denominator"],
            "percent": r["percent"]}


def r19_reference(profile, cap):
    yd = paths.R19_OUT / "decks" / f"{profile}_r19_{CAP_LABEL[cap]}.ydk"
    if not yd.exists():
        return None
    c, extra = O.deck_counts(yd)
    return Counter(int(k) for k, v in c.items() for _ in range(int(v))), extra


def write_r20_ydk(profile, cap, counts, extra, suffix=""):
    d = paths.ensure(paths.OUT / "decks")
    name = f"{profile}_r20_{CAP_LABEL[cap]}{suffix}.ydk"
    main_list = sorted(int(c) for c, n in counts.items() for _ in range(int(n)))
    decks.write_ydk(d / name, main_list, extra=list(extra))
    return d / name, main_list


def optimize_once(profile, cap, start_counts=None, max_rounds=3,
                  use_two_card=False, fixed_min=None, pool_mp=None,
                  db_path=None):
    tactics = load_fixed_tactics(
        profile, db=clean_db(db_path) if db_path else None)
    base_counts, extra_list = human_deck(profile)
    extra_c = Counter(int(x) for x in extra_list)
    pool = S.v2_expand_pool(list(base_counts.elements()), include_generic=False)
    starts = {}
    if start_counts is not None:
        starts["given"] = O.repair_cap(start_counts, cap, pool, 40)
    else:
        starts["human"] = O.repair_cap(base_counts, cap, pool, 40)
        ref = r19_reference(profile, cap)
        if ref is not None:
            starts["r19"] = O.repair_cap(ref[0], cap, pool, 40)
    t0 = time.perf_counter()
    results = {}
    for name, c in starts.items():
        results[name] = O.optimize_from(
            c, tactics, extra_c, pool, cap, pool_mp=pool_mp,
            max_rounds=max_rounds, use_two_card=use_two_card,
            fixed_min=fixed_min)
    best_name = max(results, key=lambda n: results[n]["numerator"])
    best_counts = Counter({int(k): int(v)
                           for k, v in results[best_name]["best_counts"].items()
                           if int(v) > 0})
    ev = static_eval(tactics, best_counts, extra_c)
    return {
        "profile": profile, "cap": cap, "start": best_name,
        "counts": {str(k): int(v) for k, v in sorted(best_counts.items())},
        "numerator": ev["numerator"], "percent": ev["percent"],
        "extra": [int(x) for x in extra_list], "tactics": len(tactics),
        "starts": {n: {"percent": r["percent"], "numerator": r["numerator"],
                       "evaluated": r.get("evaluated"),
                       "elapsed_sec": r.get("elapsed_sec")}
                   for n, r in results.items()},
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def optimize_r20(profile, cap, start_counts=None, max_rounds=3,
                 use_two_card=False, workers=1, fixed_min=None):
    tactics = load_fixed_tactics(profile)
    pool_mp = None
    if workers > 1 and len(tactics) >= 6:
        base_counts, extra_list = human_deck(profile)
        ctx = mp.get_context("spawn")
        pool_mp = ctx.Pool(processes=workers, initializer=O._init_worker,
                           initargs=(tactics, dict(Counter(extra_list))))
    try:
        res = optimize_once(profile, cap, start_counts, max_rounds,
                            use_two_card, fixed_min, pool_mp)
    finally:
        if pool_mp is not None:
            pool_mp.close()
            pool_mp.join()
    counts = Counter({int(k): int(v) for k, v in res["counts"].items()})
    if fixed_min is None:
        ydk, main = write_r20_ydk(profile, cap, counts, res["extra"],
                                  suffix=res.get("suffix", ""))
        res["ydk"] = paths.rel(ydk)
        res["main"] = main
    return res
