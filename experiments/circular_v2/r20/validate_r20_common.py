"""Helpers for frozen R20 acceptance: variants, manifest, tasks, tests."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import coverage as CV
from ..r19 import paths as P19
from . import paths

SEED_START_CORE = 6001
SEED_START_EXT = 6101
SEED_START_SENS = 6501


def _variants():
    p = {k: paths.ROOT / v for k, v in paths.DECKS.items()}
    r19 = P19.OUT / "decks"
    r20 = paths.OUT / "decks"
    out = []
    for prof, human_key in (("yaosheng", "user_yaosheng"),
                            ("zhanji", "user_zhanji")):
        opp = "user_zhanji" if prof == "yaosheng" else "user_yaosheng"
        opp_p = str(p[opp])
        out.append({"key": f"human_{prof}", "profile": prof,
                    "family": "human", "deck": str(p[human_key]),
                    "opp": opp_p})
        for fam, label in (("free", "free"), ("cap2", "cap2"),
                           ("singleton", "singleton")):
            out.append({"key": f"r19_{label}_{prof}", "profile": prof,
                        "family": f"r19_{label}",
                        "deck": str(r19 / f"{prof}_r19_{label}.ydk"),
                        "opp": opp_p})
            out.append({"key": f"r20_{label}_{prof}", "profile": prof,
                        "family": f"r20_{label}",
                        "deck": str(r20 / f"{prof}_r20_{label}.ydk"),
                        "opp": opp_p})
    return out


def _sha_file(p):
    return paths.sha_file(p) if Path(p).exists() else None


def freeze_manifest(samples_core=100, samples_ext=50, budget=400,
                    time_limit=5.0):
    vs = _variants()
    rows = []
    for v in vs:
        core = v["family"] in ("human", "r19_free", "r20_free")
        n = samples_core if core else samples_ext
        start = SEED_START_CORE
        rows.append({"key": v["key"], "profile": v["profile"],
                     "family": v["family"], "deck": v["deck"],
                     "deck_sha256": _sha_file(v["deck"]),
                     "n_samples": n, "seed_start": start,
                     "seed_end": start + n - 1})
    files = []
    for f in ("tactics_db_final.json", "tactics_db_fixed.json",
              "tactics_db_fixed_v2.json"):
        p = paths.OUT / f
        if p.exists():
            files.append({"path": paths.rel(p), "sha256": _sha_file(p)})
    for r in rows:
        if r["deck_sha256"]:
            files.append({"path": paths.rel(r["deck"]),
                          "sha256": r["deck_sha256"]})
    man = {
        "seed_start_core": SEED_START_CORE,
        "seed_start_extended": SEED_START_CORE,
        "pairing_note": ("all variants share the same fresh seed block from "
                         "6001; cap2/singleton use the first 50 for pairing"),
        "budget": budget, "time_limit": time_limit,
        "opponent_policy": "decline_first_turn",
        "information_mode": "public_info",
        "criterion": "win_confirmed iff H1 FOUND_LETHAL + independent replay WIN_SELF",
        "variants": rows, "files": files,
        "note": ("fresh seeds disjoint from R18/R19/discovery/iteration; "
                 "numbers fixed before run; no sample dropping"),
    }
    paths.write_json(paths.OUT / "acceptance_r20_frozen_manifest.json", man)
    return man


def _eval_task(task):
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    spec, meta = decks.build_initial_state(
        task["deck"], task["opp"], seed=task["seed"], self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    rec = run_search(spec, prefix=adv["prefix"], player=1, algo="H1",
                     budget=task["budget"], time_limit=task["time_limit"],
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    rep = rec.get("independent_replay") or {}
    win = bool(rec.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    if win:
        cat = "win_confirmed"
    elif rec.get("status") == "PROVEN_NO_LETHAL":
        cat = "proven_no_win"
    elif rec.get("status") == "BUDGET_EXHAUSTED":
        cat = "budget_exhausted"
    elif rec.get("status") == "PROTOCOL_UNSUPPORTED":
        cat = "protocol_unsupported"
    elif rec.get("status") in ("ERROR", "ENGINE_ERROR"):
        cat = "engine_error"
    else:
        cat = "other_unknown"
    out = {"key": task["key"], "profile": task["profile"],
           "family": task["family"], "seed": task["seed"],
           "category": cat, "status": rec.get("status"),
           "opening_hand": list(meta["expected_self_opening"]) + [
               meta["expected_next_draw_self"]],
           "expansions": (rec.get("stats") or {}).get("decision_expansions"),
           "search_sec": (rec.get("stats") or {}).get("elapsed_sec"),
           "route_len": len(rec.get("route") or [])}
    cp = Path(task["cache_path"])
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(out, ensure_ascii=False, default=str),
                  encoding="utf-8")
    out["wall_sec"] = round(time.perf_counter() - t0, 3)
    return out


def _tactics_for(profile, family):
    name = "tactics_db_final.json" if family.startswith("r20") else \
        "tactics_db_fixed.json"
    p = paths.OUT / name
    if not p.exists():
        p = paths.OUT / "tactics_db_fixed.json"
    db = paths.read_json(p)
    ts = []
    for t in db.get("tactics") or []:
        if not t.get("ok"):
            continue
        for cl in t.get("clauses") or []:
            cl.pop("_role_ok", None)
        ts.append(t)
    return ts


def _static(profile, family, deck):
    yd = decks.parse_ydk(deck)
    dc = Counter(int(c) for c in yd["main"])
    ec = Counter(int(c) for c in yd["extra"])
    ts = _tactics_for(profile, family)
    r = CV.CoverageEngine(ts).evaluate(dc, extra_counts=ec)
    return r["percent"]


def _pair_test(a, b):
    keys = sorted(set(a) & set(b))
    da = [a[s] for s in keys]
    db = [b[s] for s in keys]
    diff = paths.paired_diff_ci(da, db)
    b01 = sum(1 for x, y in zip(da, db) if x and not y)
    b10 = sum(1 for x, y in zip(da, db) if y and not x)
    return {"n": len(keys),
            "a_wins": sum(1 for x in da if x),
            "b_wins": sum(1 for x in db if x),
            "diff": diff, "discordant_a_only": b01,
            "discordant_b_only": b10,
            "mcnemar_p": paths.binom_p_two_sided(b01, b10)}


def _spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) *
           sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(num / den, 4) if den else None
