"""P0 audit of the six R19 cross-build transfer failures."""
import copy
import json
import time
from collections import Counter

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18.search_runner import run_search
from ..r19 import coverage_match as CM
from ..r19 import fairness as F
from ..r19 import paths as P19
from ..r19 import validate_r18_core as C
from . import paths
from . import plan_extract
from . import plan_runner


def spec_with_hand(case, hand, hand_order=None):
    self_deck, opp_deck = P19.R18_GROUPS[case["group"]]
    spec, meta = decks.build_initial_state(self_deck, opp_deck,
                                           seed=case["seed"], self_player=1)
    rem = list(spec["deck"])
    for c in hand:
        rem.remove(c)
    new_hand = list(hand if hand_order is None else
                    [hand[i] for i in hand_order])
    s2 = copy.deepcopy(spec)
    s2["deck"] = new_hand + rem
    return s2, meta


def matched_tactics(hand, deck_path, tactics):
    yd = decks.parse_ydk(str(deck_path))
    dc, ec = Counter(yd["main"]), Counter(yd["extra"])
    hc = Counter(hand)
    out = []
    for t in tactics:
        if not t.get("ok"):
            continue
        if any(CM.hand_clause_ok(cl, hc, dc, ec)
               for cl in t.get("clauses") or [t]):
            out.append(t)
    return out


def _replan(spec, prefix, viewer, budget, time_limit, corpus):
    rec = run_search(spec, prefix=prefix, player=viewer, algo="H1",
                     budget=budget, time_limit=time_limit,
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    rep = rec.get("independent_replay") or {}
    win = bool(rec.get("found") and rep.get("ok") and
               (rep.get("win") or {}).get("status") == "WIN_SELF")
    return {"status": rec.get("status"), "win": win,
            "replay_ok": bool(rep.get("ok")),
            "route_len": len(rec.get("route") or []),
            "expansions": (rec.get("stats") or {}).get("decision_expansions"),
            "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec")}


def audit_case(row, tactic, plan, all_tactics, corpus):
    cases = {c["case_id"]: c for c in C.load_cases()}
    case = cases[row["target_case"]]
    hand = row["hand"]
    spec, meta = spec_with_hand(case, hand)
    route = (tactic.get("plan") or {}).get("route") or []
    # 1) reproduce R19 raw semantic replay (full route incl. source opponent prefix)
    raw = F.semantic_replay(spec, route, viewer=1, corpus=corpus,
                            flexible_hand=True, return_prefix=True)
    raw_prefix = raw.pop("prefix", []) or []
    raw_entry = route[raw.get("diverged_at") or 0] if route else {}
    divergence_owner = ("opponent_prefix"
                        if raw_entry.get("player") != 1 else "viewer_plan")
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    root = adv.get("prefix") or []
    # 2) generic plan execution variants
    variants = {}
    for tier in ("T1", "T2", "T3"):
        r = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                                 tier=tier, corpus=corpus, max_nodes=1200)
        variants[f"root_{tier}"] = {
            "status": r.get("status"), "ok": bool(r.get("ok")),
            "verified": bool((r.get("verified") or {}).get("ok")),
            "route_len": r.get("route_len"),
            "failure_class": r.get("failure_class"),
            "divergence": r.get("divergence"),
            "elapsed_sec": r.get("elapsed_sec")}
    r0 = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=[],
                              tier="T1", corpus=corpus, max_nodes=1200)
    variants["duel_start_T1"] = {
        "status": r0.get("status"), "ok": bool(r0.get("ok")),
        "verified": bool((r0.get("verified") or {}).get("ok")),
        "route_len": r0.get("route_len"), "elapsed_sec": r0.get("elapsed_sec")}
    # 3) instance remap: reverse hand and remaining deck order
    rev_hand = list(reversed(hand))
    s_rev, _ = spec_with_hand(case, hand, hand_order=list(
        range(len(hand) - 1, -1, -1)))
    s_rev["deck"] = list(rev_hand) + list(reversed(s_rev["deck"][len(hand):]))
    root_rev = prefix_to_turn(s_rev, player=1, corpus=corpus).get("prefix") or []
    rr = plan_runner.run_plan(s_rev, plan, viewer=1, root_prefix=root_rev,
                              tier="T1", corpus=corpus, max_nodes=1200)
    variants["instance_remap_T1"] = {
        "status": rr.get("status"), "ok": bool(rr.get("ok")),
        "verified": bool((rr.get("verified") or {}).get("ok")),
        "hand_order_reversed": True, "elapsed_sec": rr.get("elapsed_sec")}
    # 4) local replan from raw divergence prefix; full search from root
    local120 = _replan(spec, raw_prefix, 1, 120, 3.0, corpus)
    local400 = _replan(spec, raw_prefix, 1, 400, 5.0, corpus)
    full400 = _replan(spec, root, 1, 400, 5.0, corpus)
    # 5) alternative matched tactic
    matched = matched_tactics(hand, case["self_deck"], all_tactics)
    alt_ids = [t["tactic_id"] for t in matched if t["tactic_id"] !=
               tactic["tactic_id"]]
    alt_res = []
    for t in matched:
        if t["tactic_id"] == tactic["tactic_id"]:
            continue
        p2 = plan_extract.build_plan(t, corpus=corpus)
        r2 = plan_runner.run_plan(spec, p2, viewer=1, root_prefix=root,
                                  tier="T1", corpus=corpus, max_nodes=1200)
        alt_res.append({"tactic_id": t["tactic_id"], "status": r2.get("status"),
                        "ok": bool(r2.get("ok"))})
    return {
        "target_case": row["target_case"], "sample": row["sample"],
        "target_deck": case["self_deck"], "target_opp_deck": case["opp_deck"],
        "hand": hand, "source_tactic": tactic["tactic_id"],
        "source_case": tactic.get("case_id"),
        "matched_tactics": [t["tactic_id"] for t in matched],
        "raw_semantic": {
            "ok": bool(raw.get("ok")), "diverged_at": raw.get("diverged_at"),
            "reason": raw.get("reason"), "matches_r19": (
                raw.get("reason") == row.get("reason") and
                raw.get("diverged_at") == row.get("diverged_at")),
            "divergence_entry": raw_entry, "divergence_owner": divergence_owner,
            "prefix_len": len(raw_prefix)},
        "variants": variants,
        "local_replan_120": local120, "local_replan_400": local400,
        "full_search_400": full400,
        "alternative_tactics": alt_res,
        "verification": "original ocgcore verify_route for every plan success",
        "elapsed_sec": None,
    }


def run():
    t0 = time.perf_counter()
    corpus = shared_corpus_instance()
    rows = P19.read_json(P19.OUT / "cross_build_transfer.json")
    tactics = P19.read_json(P19.OUT / "tactics_db_refined.json")["tactics"]
    by_id = {t["tactic_id"]: t for t in tactics if t.get("ok")}
    src = by_id.get("T_c337582ddf8d12bd")
    plan = plan_extract.build_plan(src, corpus=corpus)
    out = []
    for row in rows:
        r = audit_case(row, src, plan, tactics, corpus)
        r["elapsed_sec"] = round(time.perf_counter() - t0, 2)
        out.append(r)
    summary = {
        "n": len(out),
        "raw_fail": sum(1 for r in out if not r["raw_semantic"]["ok"]),
        "raw_matches_r19": sum(1 for r in out if
                               r["raw_semantic"]["matches_r19"]),
        "divergence_owner": dict(Counter(r["raw_semantic"]["divergence_owner"]
                                         for r in out)),
        "root_T1_win": sum(1 for r in out
                           if r["variants"]["root_T1"]["ok"]),
        "root_T2_win": sum(1 for r in out
                           if r["variants"]["root_T2"]["ok"]),
        "root_T3_win": sum(1 for r in out
                           if r["variants"]["root_T3"]["ok"]),
        "duel_start_T1_win": sum(1 for r in out
                                 if r["variants"]["duel_start_T1"]["ok"]),
        "instance_remap_win": sum(1 for r in out
                                  if r["variants"]["instance_remap_T1"]["ok"]),
        "local_120_win": sum(1 for r in out if r["local_replan_120"]["win"]),
        "local_400_win": sum(1 for r in out if r["local_replan_400"]["win"]),
        "full_400_win": sum(1 for r in out if r["full_search_400"]["win"]),
        "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "cross_build_audit.json",
                     {"summary": summary, "cases": out})
    return {"summary": summary, "cases": out}


if __name__ == "__main__":
    print(json.dumps(run()["summary"], ensure_ascii=False, indent=1))
