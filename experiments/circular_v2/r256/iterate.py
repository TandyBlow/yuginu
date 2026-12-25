"""Tactic-DB <-> deck iteration: fail hands -> new tactics -> rebuild."""
import random
import time
from collections import Counter

from . import constraints as K, deckspace as DS, eval_slots as ES
from . import evaluate as EV, paths as P, planner_fix as PL, replay as RP
from . import search as SR, tactics as TA, tactics_slots as TS, verify as VF
from . import validate as VA


def sample_fail_hands(pool, tactics, main_arr, extra_arr, n_hands, seed):
    mc = Counter(int(x) for x in main_arr)
    ec = Counter(int(x) for x in extra_arr)
    hands = VA.sample_hands(main_arr, n_hands, seed)
    fails = []
    for h in hands:
        if not RP.ordered_hits(tactics, mc, ec, h):
            fails.append(h)
    return fails


def _try_plan(plan, mains, seen, new, reject):
    si = TS.slots_from_r255(plan)
    rec = TA.from_r255(plan, si)
    if any(int(c) not in mains for c in rec["required_main"]):
        reject["outside_pool"] += 1
        return
    from .discover_main import _can_normal_summon
    if any(st.get("op") == "normal_summon" and
           not _can_normal_summon(st.get("card"))
           for st in rec["steps"]):
        reject["planner_normal_summon_limit"] += 1
        return
    if rec["id"] in seen:
        reject["duplicate"] += 1
        return
    vr = VF.verify_tactic(rec)
    if vr.get("ok"):
        rec["verification"] = {k: v for k, v in vr.items()
                               if k not in ("deck", "plan")}
        rec["engine_verified"] = True
        rec["engine_level"] = vr.get("level")
        new.append(rec)
        seen.add(rec["id"])
    else:
        reject["engine_failed"] += 1


def _solve_fixed(pool, hand, goal, mains, seen, new, reject):
    import itertools
    from experiments.circular_v2.r252 import backward as B
    from experiments.circular_v2.r253 import compile as CP
    from . import discover_xyz as DX
    deck = DX.discovery_deck(pool, target=goal.get("target"),
                             material=goal.get("material_card"))
    main = list(deck["main"])
    hc = Counter(int(x) for x in hand)
    for c, n in hc.items():
        if main.count(c) < n:
            for _ in range(n - main.count(c)):
                for i in range(len(main) - 1, -1, -1):
                    if main.count(main[i]) > hc.get(main[i], 0):
                        main[i] = c
                        break
    deck = {"main": main[:40], "extra": deck["extra"]}
    try:
        r = B.solve(deck, goal, hand=list(hand), max_hand=5, budget=20000,
                    max_solutions=4, max_material_sets=120,
                    max_order_nodes=2000)
    except Exception as exc:
        reject["r252_error:" + type(exc).__name__] += 1
        return
    tacs, _ = CP.compile_solutions(r.get("solutions") or [], goal)
    for t in tacs:
        rec = TA.from_r253(t, goal)
        if any(int(c) not in mains for c in rec["required_main"]):
            reject["outside_pool"] += 1
            continue
        if rec["id"] in seen:
            reject["duplicate"] += 1
            continue
        vr = VF.verify_tactic(rec)
        if vr.get("ok"):
            rec["verification"] = {k: v for k, v in vr.items()
                                   if k not in ("deck", "plan")}
            rec["engine_verified"] = True
            rec["engine_level"] = vr.get("level")
            new.append(rec)
            seen.add(rec["id"])
        else:
            reject["engine_failed"] += 1


def search_new_tactics(pool, tactics, fails, max_hands=6, max_depth=4,
                       max_states=60, goal=None):
    import itertools
    mains = set(DS.main_cids(pool))
    universe = sorted(mains)
    seen = {t["id"] for t in tactics}
    new, attempts, reject = [], 0, Counter()
    for hand in fails[:max_hands]:
        cards = sorted(set(hand))
        starts = [[c] for c in cards] +             [list(p) for p in itertools.combinations(cards, 2)][:8]
        for st in starts:
            attempts += 1
            r = PL.plan_from_start(st, universe,
                                   {"max_depth": max_depth if len(st) == 1
                                    else 3, "max_states": max_states,
                                    "max_plans": 1, "target_cap": 3})
            for plan in r.get("plans") or []:
                _try_plan(plan, mains, seen, new, reject)
        if goal is not None:
            _solve_fixed(pool, hand, goal, mains, seen, new, reject)
    return {"new": new, "attempts": attempts, "reject": dict(reject)}


def iterate(pool, tactics, sem, rules, groups, axis, rounds=3, seed=256,
            max_evals=70, n_hands=60, max_hands=6, start_deck=None,
            goal=None):
    t0 = time.time()
    cur = list(tactics)
    snaps = []
    prev_metrics = None
    prev_tags = set()
    deck = None
    if start_deck:
        deck = {"main": {int(k): int(v) for k, v in
                         (start_deck.get("main") or {}).items()},
                "extra": {int(k): int(v) for k, v in
                          (start_deck.get("extra") or {}).items()}}
    for rd in range(int(rounds)):
        s = SR.Search(pool, cur, sem, rules, groups=groups, deep=True,
                      max_evals=max_evals)
        if deck is not None:
            rec = s.evaluate(Counter(deck["main"]), Counter(deck["extra"]))
            best = {"init": rec}
            if rec is not None:
                rng = random.Random(seed + rd)
                rec2 = s.climb(rec, axis, rng, max_iters=10)
                if rec2 is not None:
                    best["climb"] = rec2
            main_rec = best.get("climb") or rec
        else:
            best = s.run_axes([axis], seed_modes=("tactic",), seed=seed + rd,
                              max_iters=10)
            main_rec = best.get(axis) or (s.evaluated[0] if s.evaluated
                                          else None)
        if main_rec is None:
            snaps.append({"round": rd + 1, "ok": False,
                          "error": "no_deck"})
            break
        deck = {"main": dict(main_rec["main"]),
                "extra": dict(main_rec["extra"])}
        main_arr = [c for c, n in sorted(deck["main"].items())
                    for _ in range(n)]
        extra_arr = [c for c, n in sorted(deck["extra"].items())
                     for _ in range(n)]
        r = main_rec["result"]
        fails = sample_fail_hands(pool, cur, main_arr, extra_arr, n_hands,
                                  seed + 100 + rd)
        disc = search_new_tactics(pool, cur, fails, max_hands=max_hands,
                                  goal=goal)
        cur = cur + disc["new"]
        new_tags = sorted(set(r["B"]["capability_prob"].keys()) -
                          prev_tags) if prev_metrics else []
        lost_tags = sorted(prev_tags - set(r["B"]["capability_prob"].keys())) \
            if prev_metrics else []
        snaps.append({
            "round": rd + 1, "ok": True,
            "n_tactics": len(cur), "new_tactics": [t["id"] for t in
                                                   disc["new"]],
            "new_tactic_records": disc["new"],
            "tactic_attempts": disc["attempts"],
            "tactic_reject": disc["reject"],
            "n_sampled": n_hands, "n_sampled_fail": len(fails),
            "fail_hands_examples": fails[:5],
            "deck": deck,
            "metrics": {"A_startup": r["A"]["prob_any_startup"],
                        "A_any": r["A"]["prob_any_tactic"],
                        "B_routes": r["B"]["expected_routes"],
                        "D_ht": r["D"]["prob_at_least_one"],
                        "E_robust": r["E"].get("prob_robust_single_loss"),
                        "groups": r.get("groups")},
            "new_capabilities": new_tags,
            "lost_capabilities": lost_tags,
            "n_evaluated": s.n_evals,
        })
        prev_metrics = r
        prev_tags = set(r["B"]["capability_prob"].keys())
        if not disc["new"] and rd > 0:
            break
    return {"schema": "r256_iteration_v1", "pool": pool.get("name"),
            "axis": axis, "rounds": snaps,
            "final_tactics": [{k: t.get(k) for k in
                               ("id", "source", "category", "tags", "H", "D",
                                "E", "engine_level")} for t in cur],
            "elapsed_s": round(time.time() - t0, 2)}
