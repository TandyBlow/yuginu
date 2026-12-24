"""True V(i,k)=max_{D in F(i,k)} P_static(D) over a defined local deck domain."""
import copy
import multiprocessing as mp
import time
from collections import Counter

from ..r16 import decks
from ..r19 import coverage as CV
from ..r19 import optimizer as O
from ..r19 import substitutes as S
from . import paths

CAP = 3
PROFILE_GROUPS = O.PROFILES


def fixed_db_tactics(profile=None, cleaned=None):
    db = cleaned or paths.read_json(paths.OUT / "tactics_db_fixed.json")
    out = []
    for t in db.get("tactics") or []:
        if not t.get("ok"):
            continue
        if profile and t.get("deck_group") not in PROFILE_GROUPS[profile]["groups"]:
            continue
        for cl in t.get("clauses") or []:
            cl.pop("_role_ok", None)
        out.append(t)
    return out


def adjust_exact(base, code, k, pool, cap=CAP, total=40):
    c = Counter(int(x) for x in base)
    code = int(code)
    others = [x for x in pool if int(x) != code]
    others.sort(key=lambda x: (c.get(int(x), 0), int(x)))
    while c.get(code, 0) < k:
        moved = False
        for x in others:
            if c.get(int(x), 0) > 0:
                c[int(x)] -= 1
                if c[int(x)] <= 0:
                    del c[int(x)]
                c[code] = c.get(code, 0) + 1
                moved = True
                break
        if not moved:
            break
    while c.get(code, 0) > k:
        c[code] -= 1
        if c[code] <= 0:
            del c[code]
        for x in others:
            if c.get(int(x), 0) < cap:
                c[int(x)] += 1
                break
    while sum(c.values()) < total:
        for x in others:
            if c.get(int(x), 0) < cap:
                c[int(x)] += 1
                break
        else:
            break
    return Counter({int(a): int(b) for a, b in c.items() if b > 0})


def _opt_task(task):
    tactics = task["tactics"]
    pool = task["pool"]
    extra_c = Counter(task["extra"])
    start = adjust_exact(task["base"], task["code"], task["k"], pool,
                         task["cap"])
    before = CV.CoverageEngine(tactics).evaluate(
        start, extra_counts=extra_c)
    res = O.optimize_from(start, tactics, extra_c, pool, task["cap"],
                          pool_mp=None, max_rounds=task["max_rounds"],
                          use_two_card=False,
                          fixed_min={int(task["code"]): int(task["k"])})
    best = Counter({int(a): int(b) for a, b in res["best_counts"].items()
                    if int(b) > 0})
    exact = best.get(int(task["code"]), 0) == int(task["k"])
    ev = CV.CoverageEngine(tactics).evaluate(best, extra_counts=extra_c)
    return {
        "code": task["code"], "k": task["k"],
        "numerator": ev["numerator"], "percent": ev["percent"],
        "best_counts": {str(a): int(b) for a, b in sorted(best.items())},
        "exact_count": bool(exact), "start_percent": before["percent"],
        "start_numerator": before["numerator"],
        "evaluated": res.get("evaluated"),
        "history": res.get("history"),
        "elapsed_sec": res.get("elapsed_sec"),
    }


def slim(tactics):
    return O.slim_tactics(tactics)


def run_v_static(profile="yaosheng", cap=CAP, rep_cards=6, max_rounds=2,
                 workers=14):
    t0 = time.perf_counter()
    deck = paths.R19_OUT / "decks" / f"{profile}_r19_free.ydk"
    yd = decks.parse_ydk(str(deck))
    base = [int(x) for x in yd["main"]]
    extra = [int(x) for x in yd["extra"]]
    extra_c = Counter(extra)
    tactics_full = fixed_db_tactics(profile)
    tactics = slim(tactics_full)
    pool = [int(x) for x in S.v2_expand_pool(base, include_generic=False)]
    occ = Counter()
    for t in tactics_full:
        for cl in t.get("clauses") or [t]:
            for code in (cl.get("hand_min") or {}):
                occ[int(code)] += 1
    base_c = Counter(base)
    codes = [c for c in occ if base_c.get(c, 0) > 0]
    codes.sort(key=lambda c: (-occ[c], -base_c[c], c))
    codes = codes[:rep_cards]
    tasks = []
    for code in codes:
        for k in range(0, cap + 1):
            tasks.append({
                "profile": profile, "code": code, "k": k, "cap": cap,
                "base": base, "extra": extra, "pool": pool,
                "tactics": tactics, "max_rounds": max_rounds})
    if workers <= 1:
        raw = [_opt_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool_mp:
            raw = list(pool_mp.imap_unordered(_opt_task, tasks, chunksize=1))
    by_code = {}
    for r in raw:
        by_code.setdefault(r["code"], {})[r["k"]] = r
    rows = []
    for code in codes:
        ks = by_code.get(code, {})
        vk = {str(k): {
            "numerator": ks[k]["numerator"],
            "percent": ks[k]["percent"], "exact_count": ks[k]["exact_count"],
            "start_percent": ks[k]["start_percent"],
            "best_counts": ks[k]["best_counts"],
            "evaluated": ks[k]["evaluated"], "elapsed_sec": ks[k]["elapsed_sec"]}
            for k in sorted(ks)}
        best_k = max(ks, key=lambda k: ks[k]["numerator"]) if ks else None
        rows.append({
            "code": int(code), "name": decks.card_name(int(code)),
            "copies_in_deck": int(base_c.get(code, 0)),
            "clause_occurrences": int(occ[code]),
            "v_by_k": vk, "best_k": best_k,
            "v_static_percent": ks[best_k]["percent"] if best_k is not None
            else None,
            "v_static_counts": ks[best_k]["best_counts"] if best_k is not None
            else None,
            "all_k_exact": all(ks[k]["exact_count"] for k in ks),
        })
    out = {
        "profile": profile, "deck": paths.rel(deck), "cap": cap,
        "domain": ("F(i,k) restricted to 40-card decks reachable from the "
                   "R19 free deck by class moves with fixed count k of i, "
                   "cap=3, same pool and extra deck; local maximum, not a "
                   "global proof over all 40-card decks"),
        "tactics_used": [t["tactic_id"] for t in tactics_full],
        "rows": rows,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / f"v_static_{profile}.json", out)
    return out
