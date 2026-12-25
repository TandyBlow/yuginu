"""Natural opening-hand sampling and real-engine acceptance per deck."""
import time
from collections import Counter

from . import evaluate as EV, replay as RP
from .validate_helpers import (CATS, _categories, _fallback_search,
                               _named_h_cids, sample_hands)


def validate_deck(name, main_arr, extra_arr, tactics, sem, pool,
                  groups=None, n_hands=200, seed=256,
                  max_search_hands=5, search_fallback=True):
    t0 = time.time()
    deck = RP.deck_dict(main_arr, extra_arr)
    mc = Counter(int(x) for x in main_arr)
    ec = Counter(int(x) for x in extra_arr)
    res = EV.evaluate(deck, tactics, sem, deep=True, groups=groups)
    hands = sample_hands(main_arr, n_hands, seed)
    named_d = {int(s["cid"]) for t in tactics for s in t.get("D") or ()
               if s.get("k") == "named"}
    seen_ids = {t["id"] for t in tactics}
    n_hits = n_engine_ok = n_engine_fail = n_uncovered = 0
    outcomes = []
    reps = {}
    uncovered = []
    probe_s = None
    loop_t0 = time.time()
    for i, hand in enumerate(hands):
        hits = RP.ordered_hits(tactics, mc, ec, hand)
        cats = _categories(hand, hits, tactics, sem, named_d)
        if hits:
            n_hits += 1
            t, asg = hits[0]
            ev = RP.replay_tactic(t, deck, hand, asg)
            if not ev.get("ok"):
                for t2, a2 in hits[1:3]:
                    ev2 = RP.replay_tactic(t2, deck, hand, a2)
                    if ev2.get("ok"):
                        t, asg, ev = t2, a2, ev2
                        break
            if ev.get("ok"):
                n_engine_ok += 1
            else:
                n_engine_fail += 1
            rec = {"i": i, "hand": hand, "cats": cats, "tactic_id": t["id"],
                   "source": t["source"], "category": t.get("category"),
                   "tags": t.get("tags"), "n_feasible": len(hits),
                   "engine_ok": bool(ev.get("ok")), "steps": ev.get("steps"),
                   "final_zones": ev.get("final_zones"),
                   "mismatch": ev.get("mismatch")}
            if not ev.get("ok"):
                rec["engine_error"] = ev.get("error")
                rec["checks"] = ev.get("checks")
            outcomes.append(rec)
            for cat in cats:
                if cat not in reps:
                    reps[cat] = {"i": i, "hand": hand, "cats": cats,
                                 "tactic_id": t["id"], "source": t["source"],
                                 "steps": ev.get("steps"),
                                 "engine_ok": bool(ev.get("ok")),
                                 "final_zones": ev.get("final_zones"),
                                 "trace": ev.get("trace")}
                if cat == "backup_after_loss" and "backup_tactic_id" not in reps[cat]:
                    first_h = _named_h_cids(hits[0][0])
                    for t2, a2 in hits[1:]:
                        if any(c not in first_h for c in _named_h_cids(t2)):
                            ev2 = RP.replay_tactic(t2, deck, hand, a2)
                            reps[cat]["backup_tactic_id"] = t2["id"]
                            reps[cat]["backup_steps"] = ev2.get("steps")
                            reps[cat]["backup_engine_ok"] = bool(ev2.get("ok"))
                            break
        else:
            n_uncovered += 1
            if len(uncovered) < max_search_hands:
                uncovered.append({"i": i, "hand": hand})
        if i == 4:
            probe_s = round(time.time() - loop_t0, 3)
    false_neg = []
    if search_fallback and uncovered:
        for u in uncovered:
            found = _fallback_search(u["hand"], deck, (mc, ec), ec, pool,
                                     tactics, seen_ids)
            if found:
                false_neg.append({"i": u["i"], "hand": u["hand"],
                                  "found": found[:2]})
    # fill representative slots from outcomes if a category was missed
    for cat in CATS:
        if cat not in reps:
            for o in outcomes:
                if cat in o["cats"]:
                    reps[cat] = {"i": o["i"], "hand": o["hand"],
                                 "cats": o["cats"], "tactic_id": o["tactic_id"],
                                 "steps": o["steps"],
                                 "engine_ok": o["engine_ok"],
                                 "final_zones": o["final_zones"]}
                    break
    if "no_obvious_starter" not in reps and uncovered:
        u = uncovered[0]
        fn = next((x for x in false_neg if x["i"] == u["i"]), None)
        reps["no_obvious_starter"] = {
            "i": u["i"], "hand": u["hand"], "cats": ["no_obvious_starter"],
            "tactic_id": None, "steps": None, "engine_ok": False,
            "note": "no verified tactic feasible; fallback planner search: "
                    + ("found engine-confirmed line" if fn else "none found"),
            "fallback_found": bool(fn),
        }
    wall = round(time.time() - t0, 2)
    return {
        "schema": "r256_validation_v1", "name": name, "n_hands": len(hands),
        "seed": int(seed), "wall_s": wall,
        "cost_probe_first5_s": probe_s,
        "avg_hand_ms": round((time.time() - loop_t0) * 1000.0 /
                             max(1, len(hands)), 2),
        "hand_order_note": "each hand sampled independently from main deck",
        "static": {"prob_any_tactic": res["A"]["prob_any_tactic"],
                   "prob_any_startup": res["A"]["prob_any_startup"],
                   "denominator": res["denominator"]},
        "sampled": {
            "n": len(hands), "n_static_covered": n_hits,
            "n_engine_ok": n_engine_ok, "n_engine_fail": n_engine_fail,
            "n_uncovered": n_uncovered,
            "static_coverage_rate": n_hits / len(hands),
            "plan_success_given_covered": (n_engine_ok / n_hits) if n_hits else 0,
            "overall_engine_confirmed_rate": n_engine_ok / len(hands),
        },
        "status_legend": {
            "static_opening_condition": "slot feasibility without engine",
            "parameterized_plan_success": "witness plan executed with engine",
            "real_engine_confirmed": "replay ok and checks passed",
            "search_found_false_negative": "uncovered by DB, planner+engine ok",
            "proven_unsolvable": "not claimed",
        },
        "false_negatives": false_neg,
        "false_negative_count": sum(len(x["found"]) for x in false_neg),
        "representative_hands": reps,
        "outcomes_sample": outcomes[:40],
        "outcomes_all": outcomes if len(outcomes) <= 200 else outcomes[:200],
    }
