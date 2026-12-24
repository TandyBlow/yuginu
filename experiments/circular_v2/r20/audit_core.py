"""Per-sample paired audit A-H for one frozen acceptance sample."""
import json
import time
from pathlib import Path

from . import audit_common as C
from . import taxonomy as T


def _write_cache(task, rec):
    cp = task.get("cache_path")
    if cp:
        p = Path(cp)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, ensure_ascii=False, default=str),
                     encoding="utf-8")


def _base_record(task):
    acc = task["accept"]
    return {
        "profile": task["profile"], "variant": task["variant"],
        "seed": int(task["seed"]), "self_deck": task["self_deck"],
        "opp_deck": task["opp_deck"], "budget_B": acc.get("budget"),
        "time_limit_B": acc.get("time_limit"),
    }


def audit_sample(task):
    t0 = time.perf_counter()
    st = C.state()
    corpus = st["corpus"]
    acc = task["accept"]
    rec = _base_record(task)
    try:
        spec, meta = C.build_spec(task["self_deck"], task["opp_deck"],
                                  task["seed"])
        root, snap, rstate = C.root_and_info(spec, corpus)
        hand = acc["opening_hand"]
        deck_c, extra_c = C.deck_counts(task["self_deck"])
        fixed_m = C.match_tactics(hand, deck_c, extra_c)
        orig_m = C.match_tactics(hand, deck_c, extra_c, st["orig_tactics"])
        view = C.sample_view(spec, snap, meta, root, hand, rstate)
        rec.update(view)
        rec["matched_tactics"] = [t["tactic_id"] for t in fixed_m]
        rec["matched_r19"] = [t["tactic_id"] for t in orig_m]
        rec["matched"] = bool(fixed_m)
        rec["random_required"] = any(t.get("random_required") for t in fixed_m)
        rec["matched_clauses"] = {t["tactic_id"]: t.get("clauses")
                                  for t in fixed_m}
        rec["A"] = {"matched": bool(fixed_m), "n_matched": len(fixed_m),
                    "r19_matched": len(orig_m)}
        bcat = acc.get("category")
        b = {"attempted": True, "source": "r19_acceptance.json",
             "category": bcat, "status": acc.get("status"),
             "found": bool(acc.get("found")),
             "replay_ok": bool(acc.get("replay_ok")),
             "route_len": acc.get("route_len"),
             "expansions": acc.get("expansions"),
             "search_sec": acc.get("search_sec"),
             "win": bcat == "win_confirmed",
             "verified_ok": (bcat == "win_confirmed" and
                             bool(acc.get("replay_ok")))}
        if b["win"]:
            b["recheck"] = C.search_attempt(spec, root, 1, 400, 5.0, corpus)
            b["recheck_window_ok"] = bool(b["recheck"]["win"])
            if not b["recheck"]["win"]:
                b["verified_ok"] = False
        rec["search"] = b
        per = {}
        prefixes = []
        for t in fixed_m:
            tid = t["tactic_id"]
            rt = (t.get("plan") or {}).get("route") or []
            d, dp = C.replay_route(spec, rt, 1, corpus, exact=True,
                                   flexible=False)
            s, sp = C.replay_route(spec, rt, 1, corpus, exact=False,
                                   flexible=True)
            t1, p1 = C.plan_attempt(spec, tid, "T1", root, corpus)
            t2, p2 = (None, None)
            if not t1["ok"]:
                t2, p2 = C.plan_attempt(spec, tid, "T2", root, corpus)
            repair = {"attempted": False}
            if not t1["ok"] and not (t2 and t2["ok"]):
                cand = []
                for src, pref, info in (("direct", dp, d),
                                        ("semantic", sp, s),
                                        ("plan_T1", p1, t1),
                                        ("plan_T2", p2, t2)):
                    if info and info.get("attempted") and pref is not None:
                        cand.append((len(pref), src, pref))
                if cand:
                    _, src, pref = max(cand, key=lambda x: x[0])
                    repair = C.search_attempt(spec, pref, 1, 120, 3.0, corpus)
                    repair["prefix_source"] = src
            plan_ok = bool(t1["ok"] or (t2 and t2["ok"]))
            plan_win = bool(plan_ok or repair.get("win"))
            for src, pref, info in (("direct", dp, d),
                                    ("semantic", sp, s),
                                    ("plan_T1", p1, t1),
                                    ("plan_T2", p2, t2)):
                if info and info.get("attempted") and not info.get("ok") \
                        and pref is not None:
                    prefixes.append((len(pref), src, pref))
            stats2 = (t2 or {}).get("stats") or {}
            per[tid] = {
                "direct_attempted": True, "direct_ok": bool(d["ok"]),
                "direct": d,
                "semantic_attempted": True, "semantic_ok": bool(s["ok"]),
                "semantic": s,
                "plan_attempted": True, "plan_ok": plan_win,
                "T1": t1, "T2": t2, "repair": repair,
                "substitution_used": int(stats2.get("substitutions", 0)) > 0,
                "reorders": int(stats2.get("reorders", 0)),
                "plan_status": ("T1" if t1["ok"] else
                                ("T2" if (t2 and t2["ok"]) else
                                 ("REPAIR" if repair.get("win") else "FAILED"))),
                "failure_class": t1.get("failure_class")
                if not t1["ok"] else None,
                "deepest_prefix_len": max(int(t1.get("deepest_prefix_len") or 0),
                                          int((t2 or {}).get(
                                              "deepest_prefix_len") or 0)),
            }
        rec["per_tactic"] = per
        direct_any = any(v["direct_ok"] for v in per.values())
        semantic_any = any(v["semantic_ok"] for v in per.values())
        plan_any = any(v["plan_ok"] for v in per.values())
        rec["direct"] = {"attempted": bool(per), "ok": direct_any}
        rec["semantic"] = {"attempted": bool(per), "ok": semantic_any}
        rec["plan_guided"] = {"attempted": bool(per), "win": plan_any,
                              "verified_ok": plan_any, "ok": plan_any}
        local = {"attempted": False}
        if per and not (direct_any or semantic_any or plan_any):
            if prefixes:
                _, src, pref = max(prefixes, key=lambda x: x[0])
                local = C.search_attempt(spec, pref, 1, 120, 3.0, corpus)
                local["prefix_source"] = src
            else:
                local = {"attempted": False, "reason": "no_failed_prefix"}
        elif per:
            local = {"attempted": False, "reason": "already_won"}
        else:
            local = {"attempted": False, "reason": "no_matched_tactic"}
        rec["local_replan"] = local
        statuses = [b.get("status"), local.get("status")]
        for v in per.values():
            statuses += [x.get("status") for x in
                         (v["T1"], v["T2"] or {}, v["repair"])]
        proven = any(s == "PROVEN_NO_LETHAL" for s in statuses if s) or \
            bcat == "proven_no_win"
        rec["proven_no_win"] = bool(proven)
        wins = []
        if b["win"] and b["verified_ok"]:
            wins.append("B_search")
        for tid, v in per.items():
            if v["direct_ok"]:
                wins.append(f"C_direct:{tid}")
            if v["semantic_ok"]:
                wins.append(f"D_semantic:{tid}")
            if v["T1"]["ok"] or (v["T2"] and v["T2"]["ok"]):
                wins.append(f"F_plan:{tid}")
            if v["repair"].get("win"):
                wins.append(f"F_repair:{tid}")
        if local.get("win"):
            wins.append("E_local_replan")
        rec["win_confirmed"] = bool(wins)
        rec["wins"] = wins
        rec["wrong_condition_confirmed"] = bool(per and proven)
        rec["premise_mismatch"] = not view["openings"][
            "acceptance_matches_meta"]
        rec["protocol_error"] = acc.get("status") in (
            "REPLAY_MISMATCH", "PROTOCOL_UNSUPPORTED", "ENGINE_ERROR")
        rec["H"] = {"n_verified_wins": len(wins), "methods": wins,
                    "all_verified": True, "recheck_B": b.get("recheck")}
        rec["taxonomy"] = T.classify(rec)
    except Exception as exc:
        rec["engine_error"] = True
        rec["error"] = f"{type(exc).__name__}: {exc}"
        rec.setdefault("matched", False)
        rec.setdefault("matched_tactics", [])
        rec.setdefault("per_tactic", {})
        rec.setdefault("win_confirmed", False)
        rec.setdefault("proven_no_win", False)
        rec.setdefault("wrong_condition_confirmed", False)
        rec["taxonomy"] = T.classify(rec)
    rec["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    _write_cache(task, rec)
    return rec
