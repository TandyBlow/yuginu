"""Zhanji 0/100 staged diagnosis S0-S9.

Builds easy-to-hard starting hands, runs route replay, parametric plan,
H1, plan repair, public hybrid policy and higher-budget existence search
under identical paired conditions, and records first failures/resources.
"""
import copy
import json
import multiprocessing as mp
import random
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r16.verify_route import verify_route
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import fairness as F
from ..r20 import plan_runner
from . import library as L
from . import paths
from . import policy as POL

W = 36521307  # 斩机 圆武
ROOT = paths.ROOT
D_ZHANJI = ROOT / "experiments/circular_v2/r5_decks/原神.ydk"
D_YAOSHENG = ROOT / "experiments/circular_v2/r5_decks/耀圣.ydk"
D_Z19_FREE = paths.R19_OUT / "decks" / "zhanji_r19_free.ydk"
D_Z19_CAP2 = paths.R19_OUT / "decks" / "zhanji_r19_cap2.ydk"
D_Z19_SING = paths.R19_OUT / "decks" / "zhanji_r19_singleton.ydk"
D_Z20_FREE = paths.R20_OUT / "decks" / "zhanji_r20_free.ydk"
D_Z20_CAP2 = paths.R20_OUT / "decks" / "zhanji_r20_cap2.ydk"
D_Z20_SING = paths.R20_OUT / "decks" / "zhanji_r20_singleton.ydk"

_STATE = {}


def _lib():
    if "lib" not in _STATE:
        _STATE["lib"] = L.load_library()
    return _STATE["lib"]


def _second_starter():
    """Auto-derive the second zhanji starter from DB clause frequencies."""
    counts = Counter()
    lib = _lib()
    for t in lib:
        if t.get("random_required"):
            continue
        sd = str(t.get("self_deck") or "")
        if "原神" not in sd and "zhanji" not in sd.lower():
            continue
        for cl in t.get("clauses") or []:
            for c, n in (cl.get("hand_min") or {}).items():
                counts[int(c)] += int(n)
    for c in sorted(counts):
        if c != W and counts[c] == max(counts[x] for x in counts if x != W):
            return c, dict(counts)
    return None, dict(counts)


def _deck_extra(deck_path):
    yd = decks.parse_ydk(str(deck_path))
    return [int(x) for x in yd["extra"]], [int(x) for x in yd["main"]]


def _spec_with_order(deck_path, opp_path, order, seed_for_opp=1):
    spec, meta = decks.build_initial_state(
        str(deck_path), str(opp_path), seed=seed_for_opp, self_player=1)
    spec = copy.deepcopy(spec)
    spec["deck"] = list(order)
    return spec


def _order_with_hand(deck_path, hand6, seed_rest):
    _extra, main = _deck_extra(deck_path)
    avail = Counter(main)
    hand = []
    for c in hand6:
        c = int(c)
        if avail.get(c, 0) <= 0:
            return None
        avail[c] -= 1
        hand.append(c)
    rest = [c for c, n in avail.items() for _ in range(n)]
    random.Random(int(seed_rest)).shuffle(rest)
    return hand + rest


def _natural_order(deck_path, seed):
    _extra, main = _deck_extra(deck_path)
    order = list(main)
    random.Random(int(seed)).shuffle(order)
    return order


def _route_codes(route):
    codes = set()
    for e in route or []:
        for part in (e.get("label") or "").split(":"):
            if part.startswith("c") and part[1:].isdigit():
                codes.add(int(part[1:]))
    return codes


def build_cases():
    """Return S0-S9 case list; each has deck, opp, order, seed_rest, hand."""
    cases = []
    answers = paths.read_json(paths.R18_OUT / "testset_answers.json")[
        "answers"]
    # S0 reproduce R18 successful zhanji openings/order
    for seed in (7, 3, 37):
        cid = f"D1_A_zhanji_vs_yaosheng_seed{seed}"
        ans = answers[cid]
        spec, meta = decks.build_initial_state(
            str(D_ZHANJI), str(D_YAOSHENG), seed=seed, self_player=1)
        cases.append({
            "group": "S0_reproduce", "case_id": cid, "deck": str(D_ZHANJI),
            "opp": str(D_YAOSHENG), "order": list(spec["deck"]),
            "seed": seed, "hand": [int(c) for c in meta[
                "expected_self_opening"]] + [int(meta[
                    "expected_next_draw_self"])],
            "answer_case": cid, "answer_route": ans.get("route") or []})
    # S1 same opening hand, randomized rest
    spec7, meta7 = decks.build_initial_state(
        str(D_ZHANJI), str(D_YAOSHENG), seed=7, self_player=1)
    hand7 = [int(c) for c in meta7["expected_self_opening"]] + \
        [int(meta7["expected_next_draw_self"])]
    for k, rs in enumerate((7001, 7002, 7003)):
        order = _order_with_hand(D_ZHANJI, hand7, rs)
        cases.append({
            "group": "S1_same_hand_shuffle_rest", "case_id": f"S1_{rs}",
            "deck": str(D_ZHANJI), "opp": str(D_YAOSHENG), "order": order,
            "seed": rs, "hand": hand7,
            "answer_case": None, "answer_route": None})
    # S2/S3 replace unused / more hand cards of seed7 hand
    route7 = answers["D1_A_zhanji_vs_yaosheng_seed7"].get("route") or []
    used = _route_codes(route7)
    unused = [c for c in hand7 if c not in used]
    pool = [c for c in dict.fromkeys(_deck_extra(D_ZHANJI)[1])
            if c not in hand7]
    for k in range(3):
        repl_src = unused[k % len(unused)] if unused else hand7[-1]
        repl_dst = pool[k % len(pool)]
        h = list(hand7)
        h[h.index(repl_src)] = repl_dst
        order = _order_with_hand(D_ZHANJI, h, 7010 + k)
        cases.append({
            "group": "S2_replace_one_unused", "case_id": f"S2_{k}",
            "deck": str(D_ZHANJI), "opp": str(D_YAOSHENG), "order": order,
            "seed": 7010 + k, "hand": h, "replaced": [repl_src, repl_dst],
            "answer_case": None, "answer_route": None})
    for k in range(3):
        h = list(hand7)
        picks = [c for c in hand7 if c not in used][:2]
        if len(picks) < 2:
            picks = hand7[-2:]
        dsts = pool[k:k + 2] if len(pool) >= k + 2 else pool[:2]
        for a, b in zip(picks, dsts):
            h[h.index(a)] = b
        order = _order_with_hand(D_ZHANJI, h, 7020 + k)
        cases.append({
            "group": "S3_replace_two", "case_id": f"S3_{k}",
            "deck": str(D_ZHANJI), "opp": str(D_YAOSHENG), "order": order,
            "seed": 7020 + k, "hand": h,
            "replaced": list(zip(picks, dsts)),
            "answer_case": None, "answer_route": None})
    second, clause_counts = _second_starter()
    # S4 fix 圆武 + 5 random
    for k in range(6):
        rs = 7030 + k
        main = list(_deck_extra(D_ZHANJI)[1])
        rest = [c for c in main if c != W]
        random.Random(rs).shuffle(rest)
        hand = [W] + rest[:5]
        order = _order_with_hand(D_ZHANJI, hand, rs + 500)
        cases.append({
            "group": "S4_fix_enbuwu_random_rest",
            "case_id": f"S4_{rs}", "deck": str(D_ZHANJI),
            "opp": str(D_YAOSHENG), "order": order, "seed": rs,
            "hand": hand, "answer_case": None, "answer_route": None})
    # S5 fix 圆武 + auto second starter + 4 random
    for k in range(6):
        rs = 7040 + k
        main = list(_deck_extra(D_ZHANJI)[1])
        rest = [c for c in main if c not in (W, second)]
        random.Random(rs).shuffle(rest)
        hand = [W, second] + rest[:4]
        order = _order_with_hand(D_ZHANJI, hand, rs + 500)
        cases.append({
            "group": "S5_fix_enbuwu_plus_second",
            "case_id": f"S5_{rs}", "deck": str(D_ZHANJI),
            "opp": str(D_YAOSHENG), "order": order, "seed": rs,
            "hand": hand, "second_starter": second,
            "answer_case": None, "answer_route": None})
    # S6 fix other starter only
    for k in range(6):
        rs = 7050 + k
        main = list(_deck_extra(D_ZHANJI)[1])
        rest = [c for c in main if c != second]
        random.Random(rs).shuffle(rest)
        hand = [second] + rest[:5]
        order = _order_with_hand(D_ZHANJI, hand, rs + 500)
        cases.append({
            "group": "S6_fix_other_starter",
            "case_id": f"S6_{rs}", "deck": str(D_ZHANJI),
            "opp": str(D_YAOSHENG), "order": order, "seed": rs,
            "hand": hand, "second_starter": second,
            "answer_case": None, "answer_route": None})
    # S7 natural random starts original deck
    for k in range(12):
        rs = 11101 + k
        order = _natural_order(D_ZHANJI, rs)
        cases.append({
            "group": "S7_natural_random", "case_id": f"S7_{rs}",
            "deck": str(D_ZHANJI), "opp": str(D_YAOSHENG), "order": order,
            "seed": rs, "hand": order[:6], "answer_case": None,
            "answer_route": None})
    # S8 modified deck (R20 free) natural starts, same seeds
    for k in range(12):
        rs = 11101 + k
        order = _natural_order(D_Z20_FREE, rs)
        cases.append({
            "group": "S8_modified_deck_random", "case_id": f"S8_{rs}",
            "deck": str(D_Z20_FREE), "opp": str(D_YAOSHENG), "order": order,
            "seed": rs, "hand": order[:6], "answer_case": None,
            "answer_route": None})
    # S9 cap2 / singleton natural starts (R20 and R19)
    for deck, tag in ((D_Z20_CAP2, "r20_cap2"), (D_Z20_SING, "r20_singleton"),
                      (D_Z19_CAP2, "r19_cap2"), (D_Z19_SING, "r19_singleton")):
        for k in range(6):
            rs = 11131 + k
            order = _natural_order(deck, rs)
            cases.append({
                "group": "S9_cap2_singleton", "case_id": f"S9_{tag}_{rs}",
                "deck": str(deck), "opp": str(D_YAOSHENG), "order": order,
                "seed": rs, "hand": order[:6], "answer_case": None,
                "answer_route": None})
    return cases, second, dict(clause_counts)


def _h1(spec, root, budget, time_limit, corpus):
    t0 = time.perf_counter()
    rec = run_search(spec, prefix=root, player=1, algo="H1",
                     budget=int(budget), time_limit=float(time_limit),
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    rep = rec.get("independent_replay") or {}
    win = bool(rec.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {"win": win, "status": rec.get("status"),
            "route_len": len(rec.get("route") or []),
            "expansions": (rec.get("stats") or {}).get("decision_expansions"),
            "nodes": (rec.get("stats") or {}).get("decision_nodes"),
            "elapsed_sec": round(time.perf_counter() - t0, 3),
            "final_lp": rep.get("final_lp"),
            "last_fail": (rec.get("fail_samples") or [None])[-1]
            if not win else None}


def diag_case(case):
    corpus = shared_corpus_instance()
    lib = _lib()
    spec = _spec_with_order(case["deck"], case["opp"], case["order"],
                            seed_for_opp=case["seed"])
    root = prefix_to_turn(spec, player=1, corpus=corpus).get(
        "prefix") or []
    dc, ec = L.deck_counts(case["deck"])
    mass = L.tactic_masses(lib, dc, ec)
    matched = L.match_tactics(case["hand"], dc, ec, lib)
    matched_ordered = POL.selection_order(matched, "coverage", None, mass)
    out = {
        "group": case["group"], "case_id": case["case_id"],
        "deck": paths.rel(case["deck"]), "seed": case["seed"],
        "hand": list(case["hand"]),
        "remaining_cards": list(case["order"][6:]),
        "has_enbuwu": W in case["hand"],
        "matched_tactics": [t["tactic_id"] for t in matched_order_list(
            matched_ordered)],
        "root_prefix_len": len(root),
        "answer_case": case.get("answer_case"),
    }
    # historical / matched direct route replay
    route_res = {"attempted": False, "win": False}
    routes = []
    if case.get("answer_route"):
        routes.append(("r18_answer", case["answer_route"]))
    for t in matched_ordered[:3]:
        routes.append((t["tactic_id"], t.get("route") or []))
    for tag, route in routes[:3]:
        if not route:
            continue
        r = F.semantic_replay(spec, route, viewer=1, corpus=corpus,
                              exact=True, flexible_hand=False,
                              return_prefix=True)
        pref = r.pop("prefix", []) or []
        ok = False
        if r.get("ok"):
            chk = verify_route(spec, pref, 1, corpus=corpus)
            ok = bool(chk.get("ok") and
                      ((chk.get("win") or {}).get("status") == "WIN_SELF"))
        route_res = {"attempted": True, "win": ok, "tag": tag,
                     "replay_ok": bool(r.get("ok")),
                     "diverged_at": r.get("diverged_at"),
                     "reason": r.get("reason"),
                     "prefix_len": len(pref)}
        if ok:
            break
    out["route_replay"] = route_res
    # parametric plan T1 over matched tactics
    plan_res = {"attempted": bool(matched_ordered), "win": False,
                "tries": []}
    for t in matched_ordered[:3]:
        plan = {"plan_id": t["plan_id"], "tactic_id": t["tactic_id"],
                "ops": t["ops"]}
        pr = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                                  tier="T1", max_nodes=200, time_limit=4.0,
                                  corpus=corpus)
        plan_res["tries"].append({
            "tactic_id": t["tactic_id"], "status": pr.get("status"),
            "ok": bool(pr.get("ok")),
            "route_len": pr.get("route_len"),
            "executed_ops": pr.get("executed_ops"),
            "planned_ops": pr.get("planned_ops"),
            "failure_class": pr.get("failure_class"),
            "deepest_prefix_len": pr.get("deepest_prefix_len"),
            "divergence": pr.get("divergence"),
            "elapsed_sec": pr.get("elapsed_sec"),
            "final_lp": ((pr.get("verified") or {}).get("final_lp")),
        })
        if pr.get("ok"):
            plan_res["win"] = True
            plan_res["route"] = pr.get("route")
            break
    out["plan_T1"] = plan_res
    # H1 baseline
    out["h1_400_5s"] = _h1(spec, root, 400, 5.0, corpus)
    # semantic plan repair: T1 then H1 from deepest prefix
    rep_res = {"attempted": bool(matched_ordered), "win": False}
    if matched_ordered:
        t = matched_ordered[0]
        plan = {"plan_id": t["plan_id"], "tactic_id": t["tactic_id"],
                "ops": t["ops"]}
        pr = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                                  tier="T1", max_nodes=200, time_limit=4.0,
                                  repair_budget=400, repair_time=5.0,
                                  corpus=corpus)
        rep_res = {
            "attempted": True, "win": bool(pr.get("ok")),
            "status": pr.get("status"), "route_len": pr.get("route_len"),
            "repair": pr.get("repair"),
            "failure_class": pr.get("failure_class"),
            "elapsed_sec": pr.get("elapsed_sec"),
            "final_lp": ((pr.get("verified") or {}).get("final_lp")),
        }
        if pr.get("ok") and pr.get("route"):
            rep_res["route"] = pr["route"]
    out["plan_repair_400"] = rep_res
    # hybrid public policy
    pol = POL.run_public_policy(
        spec, prefix=root, viewer=1, library=lib, selection="coverage",
        tactic_stats=L.empirical_stats_from_audit(), tactic_mass=mass,
        policy_seed=0, corpus=corpus, max_steps=700, verify=True)
    out["hybrid_public"] = {
        "win": bool(pol["win"]), "status": pol["status"],
        "verified_ok": bool(pol.get("verified_ok")),
        "route_len": pol["route_len"], "actions": pol["actions"],
        "switches": pol["switches"], "plan_actions": pol["plan_actions"],
        "fallback_actions": pol["fallback_actions"],
        "matched_tactics": pol["matched_tactics"],
        "final_lp": pol.get("final_lp"),
        "elapsed_sec": pol["elapsed_sec"]}
    # higher-budget offline existence search
    out["exists_h1_1500_15s"] = _h1(spec, root, 1500, 15.0, corpus)
    out["any_win"] = any(out[k].get("win") for k in (
        "route_replay", "plan_T1", "h1_400_5s", "plan_repair_400",
        "hybrid_public", "exists_h1_1500_15s"))
    out["final_lp"] = next((out[k].get("final_lp") for k in (
        "exists_h1_1500_15s", "h1_400_5s", "plan_T1", "plan_repair_400",
        "hybrid_public", "route_replay") if out[k].get("win") and
        out[k].get("final_lp") is not None), None)
    # first failure across plan/T1 (useful diagnostic)
    out["first_failure"] = next(
        ((x.get("divergence") or {}).get("reason")
         for x in plan_res["tries"] if not x["ok"]), None)
    return out


def matched_order_list(tactics):
    return list(tactics or [])


def _worker(case):
    return diag_case(case)


def attack_restriction_audit(spec, route, viewer=1, corpus=None):
    """Inspect battle prompts: summed ATK vs single-attacker ATK under 圆武."""
    from ..r16.search_core import _do
    from ..r17.arena import ArenaRunner
    corpus = corpus or shared_corpus_instance()
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=(), stop_gc=True)
    rows, pref = [], []
    try:
        for ent in route or []:
            if r.win_info() or r.ev.get("kind") != "prompt":
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                break
            if p.get("player") == viewer and p.get("name") in (
                    "SELECT_BATTLECMD", "SELECT_ATTACK_TARGET"):
                snap = r.snapshot2()
                rows_field = (snap.get("atkdef") or {}).get(str(viewer), [])
                att = [x for x in rows_field
                       if int(x.get("position") or 0) & 0x1 and
                       not (int(x.get("position") or 0) & 0x8)]
                atks = [max(0, int(x.get("atk") or 0)) for x in att]
                opp_lp = int((snap.get("lp") or [0, 0])[1 - viewer])
                # attack restriction: any field monster that imposes it is
                # approximated from engine restriction flags + 圆武 presence
                mzone = snap["zones"][str(viewer)].get("mzone") or []
                has_enbuwu = any(int(c.get("code", 0)) == W for c in mzone)
                rows.append({
                    "step": len(pref), "prompt": p.get("name"),
                    "attackers": len(att), "atk_sum": sum(atks),
                    "atk_max_single": max(atks) if atks else 0,
                    "opp_lp": opp_lp, "has_enbuwu_on_field": has_enbuwu,
                    "heuristic_verified_by_sum": sum(atks) >= opp_lp,
                    "single_attacker_sufficient": (max(atks) if atks else 0)
                    >= opp_lp,
                    "legal_idle": [c.get("label") for c in legal][:8]
                    if p.get("name") == "SELECT_BATTLECMD" else None,
                })
            ch = F._match_choice(legal, ent.get("label"))
            if ch is None:
                break
            entry, retry = _do(r, ch, p)
            if retry:
                break
            pref.append(entry)
    finally:
        r.close()
    return rows


def run_diag(workers=14, limit=None, force=False):
    t0 = time.perf_counter()
    cases, second, counts = build_cases()
    if limit:
        cases = cases[:int(limit)]
    cache_dir = paths.ensure(paths.CACHE / "zhanji_diag")
    tasks = []
    for c in cases:
        cp = cache_dir / f"{c['group']}_{c['case_id']}.json"
        tasks.append({"case": c, "cache_path": str(cp)})
    results = []
    pending = []
    for t in tasks:
        p = Path(t["cache_path"])
        if p.exists() and not force:
            try:
                results.append(paths.read_json(p))
                continue
            except Exception:
                pass
        pending.append(t)
    if pending:
        if workers <= 1:
            for t in pending:
                rec = _worker(t["case"])
                Path(t["cache_path"]).write_text(
                    json.dumps(rec, ensure_ascii=False, default=str),
                    encoding="utf-8")
                results.append(rec)
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers) as pool:
                for rec, t in zip(pool.imap(_worker, [x["case"] for x in pending],
                                            chunksize=1), pending):
                    Path(t["cache_path"]).write_text(
                        json.dumps(rec, ensure_ascii=False, default=str),
                        encoding="utf-8")
                    results.append(rec)
    by_group = {}
    for r in results:
        by_group.setdefault(r["group"], []).append(r)
    summary = {}
    for g, rs in sorted(by_group.items()):
        summary[g] = {
            "n": len(rs),
            "any_win": sum(1 for r in rs if r.get("any_win")),
            "methods": {
                m: sum(1 for r in rs if (r.get(m) or {}).get("win"))
                for m in ("route_replay", "plan_T1", "h1_400_5s",
                          "plan_repair_400", "hybrid_public",
                          "exists_h1_1500_15s")},
            "matched_any": sum(1 for r in rs if r.get("matched_tactics")),
            "has_enbuwu": sum(1 for r in rs if r.get("has_enbuwu")),
        }
    # attack restriction audit on R18 zhanji winning routes
    corpus = shared_corpus_instance()
    attack_rows = {}
    for cid in ("D1_A_zhanji_vs_yaosheng_seed7",
                "D1_A_zhanji_vs_yaosheng_seed3",
                "D1_A_zhanji_vs_yaosheng_seed37"):
        ans = paths.read_json(paths.R18_OUT / "testset_answers.json")[
            "answers"].get(cid)
        if not ans:
            continue
        seed = int(cid.split("seed")[-1])
        spec, meta = decks.build_initial_state(
            str(D_ZHANJI), str(D_YAOSHENG), seed=seed, self_player=1)
        attack_rows[cid] = attack_restriction_audit(
            spec, ans.get("route") or [], 1, corpus)
    out = {
        "second_starter": second, "second_starter_clause_counts": counts,
        "summary": summary, "cases": results,
        "attack_restriction_audit": attack_rows,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / "zhanji_diagnosis.json", out)
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=14)
    p.add_argument("--limit", type=int)
    p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    out = run_diag(workers=a.workers, limit=a.limit, force=a.force)
    print(json.dumps({"summary": out["summary"],
                      "second_starter": out["second_starter"]},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
