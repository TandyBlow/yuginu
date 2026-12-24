"""Per-card copy-count contribution and pair interaction (R21)."""
import json
import multiprocessing as mp
import time
from collections import Counter

from ..r16 import decks
from ..r19 import coverage as CV
from ..r19 import optimizer as O
from ..r19 import substitutes as S
from ..r20 import paths as P20
from ..r20 import v_contribution as VC
from . import evaluate as EV
from . import library as L
from . import paths

EVAL_SEEDS = tuple(range(20041, 20057))
CAP = 3
LIB = paths.R20_OUT / "tactics_db_final.json"
PROFILES = {
    "yaosheng": {"deck_key": "user_yaosheng", "opp_key": "user_zhanji"},
    "zhanji": {"deck_key": "user_zhanji", "opp_key": "user_yaosheng"},
}


def _base_deck(profile):
    p = paths.R20_OUT / "decks" / f"{profile}_r20_free.ydk"
    return p if p.exists() else paths.ROOT / P20.DECKS[PROFILES[profile]
                                                        ["deck_key"]]


def _opp(profile):
    return paths.ROOT / P20.DECKS[PROFILES[profile]["opp_key"]]


def _tactic_profile(t):
    s = str(t.get("self_deck") or "")
    if "zhanji" in s.lower() or "原神" in s:
        return "zhanji"
    if "yaosheng" in s.lower() or "耀圣" in s:
        return "yaosheng"
    return None


def representative_cards(profile, lib, base_c, top=4):
    occ = Counter()
    for t in lib:
        if _tactic_profile(t) != profile:
            continue
        for cl in t.get("clauses") or [t]:
            for code in (cl.get("hand_min") or {}):
                occ[int(code)] += 1
    codes = [c for c in occ if base_c.get(c, 0) > 0]
    codes.sort(key=lambda c: (-occ[c], -base_c[c], c))
    # Ensure the round's named focus card is represented.
    if profile == "zhanji" and 36521307 in base_c and 36521307 not in codes[:top]:
        codes = [36521307] + [c for c in codes if c != 36521307]
    if profile == "yaosheng" and 59581480 in base_c and 59581480 not in codes[:top]:
        codes = [59581480] + [c for c in codes if c != 59581480]
    out = [{"code": int(c), "name": decks.card_name(int(c)),
            "clause_occurrences": int(occ[c]),
            "copies_in_deck": int(base_c[c])} for c in codes[:top]]
    return out, occ


def _protected_min(lib, profile):
    protected = Counter()
    for t in lib:
        if _tactic_profile(t) != profile:
            continue
        for cl in t.get("clauses") or [t]:
            for c, n in (cl.get("deck_min") or {}).items():
                protected[int(c)] = max(protected[int(c)], int(n))
            for c, n in (cl.get("extra_min") or {}).items():
                pass
    return protected


def _adjust_protected(base, code, k, pool, cap, total, protected):
    """Change copies of code to k, taking donors only from non-protected."""
    c = Counter({int(a): int(b) for a, b in base.items()})
    code = int(code)
    while c.get(code, 0) > k:
        c[code] -= 1
        if c[code] <= 0:
            del c[code]
        donors = sorted([x for x in c if x != code and
                         c.get(x, 0) > protected.get(x, 0)],
                        key=lambda x: (c.get(x, 0), int(x)))
        if not donors:
            donors = sorted([x for x in c if x != code and c.get(x, 0) > 0],
                            key=lambda x: (c.get(x, 0), int(x)))
        if donors:
            d = donors[0]
            c[d] += 1
            if c[d] > cap:
                c[d] = cap
    while c.get(code, 0) < k and sum(c.values()) < total:
        donors = sorted([x for x in c if x != code and
                         c.get(x, 0) > protected.get(x, 0) and
                         c.get(x, 0) > 0 and c.get(x, 0) < cap],
                        key=lambda x: (c.get(x, 0), int(x)))
        if not donors:
            donors = sorted([x for x in c if x != code and c.get(x, 0) > 1],
                            key=lambda x: (c.get(x, 0), int(x)))
        if not donors:
            break
        d = donors[0]
        c[d] -= 1
        if c[d] <= 0:
            del c[d]
        c[code] = c.get(code, 0) + 1
    while sum(c.values()) < total:
        fillers = sorted([x for x in pool if x != code and
                          c.get(x, 0) < cap and
                          c.get(x, 0) >= protected.get(x, 0)],
                         key=lambda x: (c.get(x, 0), int(x)))
        if not fillers:
            break
        c[fillers[0]] = c.get(fillers[0], 0) + 1
    return Counter({int(a): int(b) for a, b in c.items() if b > 0})


def _k_task(task):
    lib = L.load_library(str(LIB))
    slim = O.slim_tactics(lib)
    base = Counter({int(k): int(v) for k, v in task["base"].items()})
    extra_c = Counter(int(x) for x in task["extra"])
    pool = [int(x) for x in task["pool"]]
    protected = Counter({int(k): int(v)
                         for k, v in (task.get("protected") or {}).items()})
    start = _adjust_protected(base, task["code"], task["k"], pool, CAP, 40,
                              protected)
    before = CV.CoverageEngine(slim).evaluate(start, extra_counts=extra_c)
    res = O.optimize_from(start, slim, extra_c, pool, CAP, pool_mp=None,
                          max_rounds=1, use_two_card=False,
                          fixed_min={int(task["code"]): int(task["k"])})
    best = Counter({int(k): int(v) for k, v in
                    (res.get("best_counts") or start).items() if int(v) > 0})
    ev = CV.CoverageEngine(slim).evaluate(best, extra_counts=extra_c)
    return {
        "code": task["code"], "k": task["k"], "name": task["name"],
        "evaluated": task.get("evaluated", True),
        "start_percent": before["percent"],
        "static_percent": ev["percent"], "numerator": ev["numerator"],
        "best_counts": {str(a): int(b) for a, b in sorted(best.items())},
        "optimizer": {k: v for k, v in res.items() if k != "best_counts"},
    }


def _online_deck(task):
    """Evaluate P5 online policy on one generated deck."""
    rec = EV.evaluate_seeds(
        "P5_online", task["deck"], task["opp"], EVAL_SEEDS, str(LIB),
        params={"selection": "coverage"}, workers=1,
        deck_key=task["tag"], profile=task["profile"], family="contribution",
        cache_dir=task.get("cache_dir"))
    return {"tag": task["tag"], "wins": rec["wins"], "seeds": rec["seeds"],
            "win_rate": rec["win_rate"], "ci95": rec["ci95"],
            "matched": rec["matched"], "matched_rate": rec["matched_rate"],
            "statuses": rec["statuses"], "seeds_won": rec["seeds_won"]}


def run_contribution(profile, workers=10, top=4):
    t0 = time.perf_counter()
    lib = L.load_library(str(LIB))
    base_deck = _base_deck(profile)
    opp = _opp(profile)
    yd = decks.parse_ydk(str(base_deck))
    base_list = [int(x) for x in yd["main"]]
    extra = [int(x) for x in yd["extra"]]
    base_c = Counter(base_list)
    pool = [int(x) for x in S.v2_expand_pool(base_list,
                                             include_generic=False)]
    reps, occ = representative_cards(profile, lib, base_c, top=top)
    protected = _protected_min(lib, profile)
    out_dir = paths.ensure(paths.OUT / "contribution_decks")
    tasks = []
    for rep in reps:
        for k in range(0, CAP + 1):
            tasks.append({"profile": profile, "code": rep["code"],
                          "name": rep["name"], "k": k,
                          "base": dict(base_c), "extra": extra,
                          "pool": pool, "protected": dict(protected),
                          "cache_dir": str(paths.CACHE / "eval")})
    if workers <= 1:
        raw = [_k_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool_mp:
            raw = list(pool_mp.imap_unordered(_k_task, tasks, chunksize=1))
    by = {}
    for r in raw:
        by.setdefault(r["code"], {})[int(r["k"])] = r
    # Write k-decks and evaluate online policy (paired seeds).
    kdecks = []
    for code, ks in sorted(by.items()):
        for k, r in sorted(ks.items()):
            counts = Counter({int(a): int(b)
                              for a, b in r["best_counts"].items()})
            main = sorted(int(c) for c, n in counts.items()
                          for _ in range(int(n)))
            p = out_dir / f"{profile}_{code}_k{k}.ydk"
            decks.write_ydk(p, main, extra=extra)
            r["deck"] = paths.rel(p)
            kdecks.append({"tag": f"{profile}_{code}_k{k}",
                           "deck": str(p), "opp": str(opp),
                           "profile": profile, "code": code, "k": k,
                           "cache_dir": str(paths.CACHE / "eval")})
    if workers <= 1:
        onl = [_online_deck(t) for t in kdecks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool_mp:
            onl = list(pool_mp.imap_unordered(_online_deck, kdecks,
                                              chunksize=1))
    onl_by = {(o["tag"].split("_")[1], int(o["tag"].split("_k")[1])): o
              for o in onl}
    rows = []
    for code, ks in sorted(by.items()):
        vk = {}
        for k in sorted(ks):
            r = dict(ks[k])
            o = onl_by.get((str(code), k)) or {}
            r["online"] = o
            r.pop("optimizer", None)
            vk[str(k)] = r
        rows.append({"code": code, "name": ks[0]["name"],
                     "v_by_k": vk})
    # Pair interaction I(A,B) on paired training seeds (P5 online).
    pair = None
    if len(reps) >= 2:
        pair = _pair_interaction(profile, reps[0], reps[1], base_c, extra,
                                 pool, opp, out_dir, workers, protected)
    out = {
        "profile": profile, "base_deck": paths.rel(base_deck),
        "opp_deck": paths.rel(opp), "seeds": list(EVAL_SEEDS),
        "library": paths.rel(LIB), "cap": CAP,
        "clause_occurrences": {str(k): int(v) for k, v in occ.items()},
        "rows": rows, "interaction": pair,
        "limitations": ("Local static optimization (max_rounds=1, cap=3, "
                        "same pool/extra); online evaluation uses P5 on 16 "
                        "discovery-independent tuning seeds; no per-k new "
                        "tactic discovery or deck-specific executable "
                        "filtering (reported as evidence gap)."),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / f"contribution_{profile}.json", out)
    return out


def _pair_interaction(profile, rep_a, rep_b, base_c, extra, pool, opp,
                      out_dir, workers, protected=None):
    protected = protected or Counter()
    codes = {"none": {}, "A": {rep_a["code"]: 2}, "B": {rep_b["code"]: 2},
             "AB": {rep_a["code"]: 2, rep_b["code"]: 2}}
    decks_made, tasks = {}, []
    for tag, ch in codes.items():
        c = Counter(base_c)
        if tag == "AB":
            c = _adjust_protected(c, rep_a["code"], 2, pool, CAP, 40,
                                  protected)
            c = _adjust_protected(c, rep_b["code"], 2, pool, CAP, 40,
                                  protected)
            c = _adjust_protected(c, rep_a["code"], 2, pool, CAP, 40,
                                  protected)
        else:
            for code, n in ch.items():
                c = _adjust_protected(c, code, n, pool, CAP, 40, protected)
        main = sorted(int(x) for x, n in c.items() for _ in range(int(n)))
        p = out_dir / f"{profile}_pair_{tag}.ydk"
        decks.write_ydk(p, main, extra=extra)
        decks_made[tag] = str(p)
        tasks.append({"tag": f"{profile}_pair_{tag}", "deck": str(p),
                      "opp": str(opp), "profile": profile,
                      "cache_dir": str(paths.CACHE / "eval")})
    if workers <= 1:
        onl = [_online_deck(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool_mp:
            onl = list(pool_mp.imap_unordered(_online_deck, tasks,
                                              chunksize=1))
    res = {o["tag"].split("_pair_")[1]: o for o in onl}
    w = {k: (v["win_rate"] or 0.0) for k, v in res.items()}
    if all(k in w for k in ("none", "A", "B", "AB")):
        I = w["AB"] - w["A"] - w["B"] + w["none"]
    else:
        I = None
    return {
        "A": rep_a, "B": rep_b, "decks": decks_made, "online": res,
        "I_win_rate": round(I, 6) if I is not None else None,
        "formula": ("I(A,B)=W(D+A+B)-W(D+A)-W(D+B)+W(D), paired P5 wins on "
                    "the same 16 training seeds; 2 copies each, same pool"),
    }


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=("yaosheng", "zhanji", "both"),
                   default="both")
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--top", type=int, default=4)
    a = p.parse_args(argv)
    profiles = ("yaosheng", "zhanji") if a.profile == "both" else (a.profile,)
    for pr in profiles:
        out = run_contribution(pr, workers=a.workers, top=a.top)
        print(json.dumps({
            "profile": pr,
            "rows": {r["name"]: {k: (v["static_percent"],
                                     (v.get("online") or {}).get("wins"))
                                 for k, v in r["v_by_k"].items()}
                     for r in out["rows"]},
            "interaction_I": (out["interaction"] or {}).get("I_win_rate"),
            "elapsed_sec": out["elapsed_sec"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
