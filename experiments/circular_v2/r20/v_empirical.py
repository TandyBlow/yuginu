"""Empirical P_policy/P_found for representative V(i,k) decks and explanation."""
import json
import multiprocessing as mp
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r18.search_runner import run_search
from ..r19 import coverage as CV
from ..r19 import paths as P19
from . import audit_common as AC
from . import paths
from . import plan_runner
from .v_contribution import fixed_db_tactics, slim

FRESH_START = 8001
N_FRESH = 8


def _write_v_deck(ydk_path, counts, extra):
    main_list = sorted(int(c) for c, n in counts.items()
                       for _ in range(int(n)))
    decks.write_ydk(ydk_path, main_list, extra=[int(x) for x in extra])


def _emp_task(task):
    AC.init_worker()
    st = AC.state()
    corpus = st["corpus"]
    spec, meta = AC.build_spec(task["ydk"], task["opp_deck"], task["seed"])
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    hand = list(meta["expected_self_opening"]) + [
        int(meta["expected_next_draw_self"])]
    deck_c, extra_c = AC.deck_counts(task["ydk"])
    matched = AC.match_tactics(hand, deck_c, extra_c)
    plan_win, plan_tries = False, []
    for t in matched[:3]:
        tid = t["tactic_id"]
        if tid not in st["plans"]:
            continue
        r = plan_runner.run_plan(spec, st["plans"][tid], viewer=1,
                                 root_prefix=root, tier="T1", max_nodes=200,
                                 time_limit=3.0, corpus=corpus)
        ok = bool(r.get("ok") and (r.get("verified") or {}).get("ok"))
        plan_tries.append({"tactic_id": tid, "status": r.get("status"),
                           "ok": ok})
        if ok:
            plan_win = True
            break
    sr = run_search(spec, prefix=root, player=1, algo="H1", budget=400,
                    time_limit=5.0, information_mode="public_info",
                    verify=True, corpus=corpus)
    rep = sr.get("independent_replay") or {}
    search_win = bool(sr.get("found") and rep.get("ok") and
                      (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {"code": task["code"], "seed": task["seed"],
            "matched": bool(matched), "hand": hand,
            "plan_win": plan_win, "plan_tries": plan_tries,
            "search_win": search_win, "search_status": sr.get("status"),
            "expansions": (sr.get("stats") or {}).get("decision_expansions")}


def _explain_zh(row, profile):
    vk = " ".join(f"k={k}:{v['percent']:.2f}%"
                  for k, v in sorted(row["v_by_k"].items(),
                                     key=lambda kv: int(kv[0])))
    return (f"{row['name']}({row['code']}) 在修正后条件中出现 "
            f"{row['clause_occurrences']} 次，原卡组带 "
            f"{row['copies_in_deck']} 张。局部可行域内 V_static: {vk}；"
            f"最优 k={row['best_k']}，P_static={row['v_static_percent']:.2f}%，"
            f"P_verified={row['p_verified_percent']:.2f}%（Δ1={row['delta1_pp']:+.2f}pp），"
            f"{N_FRESH} 个新种子实测 P_policy={row['p_policy']:.2%}"
            f"（Δ2={row['delta2_pp']:+.2f}pp），P_found={row['p_found']:.2%}"
            f"（Δ3={row['delta3_pp']:+.2f}pp）。"
            "Δ 为正表示下游实测高于静态条件预测，为负表示条件高估或执行/搜索未找到。")


def run_v_empirical(profile="yaosheng", n_fresh=N_FRESH,
                    fresh_start=FRESH_START, workers=14):
    t0 = time.perf_counter()
    vs = paths.read_json(paths.OUT / f"v_static_{profile}.json")
    ev = paths.read_json(paths.OUT / "evidence.json")
    verified_ids = {e["tactic_id"] for e in ev.get("evidence") or []
                    if (not e.get("invalidated") and e.get("status") in (
                        "verified_transfer", "verified_substitution",
                        "empirical_generalization", "proven_domain"))}
    all_full = fixed_db_tactics(profile)
    verified_full = [t for t in all_full if t["tactic_id"] in verified_ids]
    verified_slim = slim(verified_full)
    r19_v = {}
    vt = P19.read_json(P19.OUT / "v_table.json").get(profile)
    if vt:
        for r in vt.get("rows") or []:
            r19_v[int(r["code"])] = {
                str(k): round(c["numerator"] / vt["total_numerator"], 6)
                for k, c in (r.get("v_by_k") or {}).items()}
    deck = paths.R19_OUT / "decks" / f"{profile}_r19_free.ydk"
    yd = decks.parse_ydk(str(deck))
    extra = [int(x) for x in yd["extra"]]
    extra_c = Counter(extra)
    opp_key = "user_zhanji" if profile == "yaosheng" else "user_yaosheng"
    opp_deck = str(paths.ROOT / paths.DECKS[opp_key])
    vdir = paths.ensure(paths.OUT / "decks" / "v_decks")
    tasks = []
    for row in vs["rows"]:
        code = int(row["code"])
        k = int(row["best_k"])
        counts = {int(a): int(b) for a, b in row["v_static_counts"].items()}
        ydk = vdir / f"{profile}_{code}_k{k}.ydk"
        _write_v_deck(ydk, counts, extra)
        row["best_deck_ydk"] = paths.rel(ydk)
        vr = CV.CoverageEngine(verified_slim).evaluate(
            Counter(counts), extra_counts=extra_c)["percent"]
        row["p_verified_percent"] = vr
        row["delta1_pp"] = round(vr - row["v_static_percent"], 6)
        row["r19_v_table_conditional_by_k"] = r19_v.get(code)
        for seed in range(fresh_start, fresh_start + n_fresh):
            tasks.append({"profile": profile, "code": code, "seed": seed,
                          "ydk": str(ydk), "opp_deck": opp_deck})
    if workers <= 1:
        AC.init_worker()
        res = [_emp_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers, initializer=AC.init_worker) as pool:
            res = list(pool.imap_unordered(_emp_task, tasks, chunksize=1))
    by_code = {}
    for r in res:
        by_code.setdefault(int(r["code"]), []).append(r)
    for row in vs["rows"]:
        rs = by_code.get(int(row["code"]), [])
        n = len(rs)
        row["empirical"] = {
            "n": n, "fresh_seed_start": fresh_start,
            "matched": sum(1 for x in rs if x["matched"]),
            "plan_win": sum(1 for x in rs if x["plan_win"]),
            "search_win": sum(1 for x in rs if x["search_win"]),
            "proven_no_lethal": sum(
                1 for x in rs if x["search_status"] == "PROVEN_NO_LETHAL"),
            "samples": rs,
        }
        row["p_policy"] = round(row["empirical"]["plan_win"] / n, 6) if n else 0
        row["p_found"] = round(row["empirical"]["search_win"] / n, 6) if n else 0
        row["delta2_pp"] = round(100 * (row["p_policy"] -
                                        row["p_verified_percent"] / 100), 6)
        row["delta3_pp"] = round(100 * (row["p_found"] - row["p_policy"]), 6)
        row["explanation_zh"] = _explain_zh(row, profile)
    out = dict(vs)
    out.update({
        "empirical_seeds": [fresh_start, fresh_start + n_fresh - 1],
        "n_fresh": n_fresh,
        "verified_tactics": sorted(verified_ids),
        "definitions": {
            "P_static": "exact opening-hand coverage of corrected DB tactics",
            "P_verified": "static coverage of evidence-verified tactics on the "
                          "same V_static deck (not independently re-optimized)",
            "P_policy": "fresh-seed fraction where executing matched tactic "
                        "plans (T1, up to 3 tactics) wins and verifies",
            "P_found": "fresh-seed fraction where H1 400/5s from scratch "
                       "finds a verified win",
            "delta1_pp": "P_verified - P_static",
            "delta2_pp": "P_policy - P_verified",
            "delta3_pp": "P_found - P_policy",
        },
        "r19_v_table_note": ("R19 v_table rows are conditional shares over "
                             "winning hands of one fixed deck; the rows here "
                             "are max over a restricted F(i,k) domain."),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    })
    paths.write_json(paths.OUT / "v_contribution.json", out)
    return {"profile": profile, "rows": len(out["rows"]),
            "elapsed_sec": out["elapsed_sec"],
            "summary": [{"code": r["code"], "name": r["name"],
                         "best_k": r["best_k"],
                         "p_static": r["v_static_percent"],
                         "p_verified": r["p_verified_percent"],
                         "p_policy": r["p_policy"], "p_found": r["p_found"]}
                        for r in out["rows"]]}
