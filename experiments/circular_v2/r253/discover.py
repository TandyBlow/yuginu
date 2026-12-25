"""Run R25.2 backward discovery, compile/prune tactics and verify on ocgcore."""
import time
from collections import Counter

from experiments.circular_v2.r252 import backward as B
from experiments.circular_v2.r252 import backward_setup as BS
from experiments.circular_v2.r252 import verify as V

from . import compile as CP
from . import deck as D
from . import filters as FL
from . import paths as P
from . import prune as PR
from . import tactic as T


def discovery_deck(candidates=D.CANDIDATES_5, supports=(D.EQUATION, D.MAGE),
                   fillers=(126218, 212652, 259314, 296499, 473469, 596051, 62279055),
                   copies=3, extra=None):
    main = []
    for cid in list(candidates) + list(supports):
        main += [int(cid)] * copies
    fl = D.filler_list(max(0, 40 - len(main)), pool=tuple(fillers), limit=copies)
    main += fl
    ex = list(extra) if extra is not None else list(D.load_base_deck()["extra"])
    return {"main": main[:40], "extra": ex}


def run_discovery(deck, goal, ks=(1, 2, 3), budgets=None, caps=None):
    budgets = budgets or {1: 60000, 2: 150000, 3: 400000, 4: 500000}
    caps = caps or {1: 50, 2: 800, 3: 4000, 4: 6000}
    out, solutions, stats = {}, [], {}
    for k in ks:
        t0 = time.time()
        r = B.solve(deck, goal, hand=None, field=[], grave=[],
                    max_hand=k, budget=budgets.get(k, 200000),
                    max_solutions=caps.get(k, 1000))
        sols = r.get("solutions") or []
        hands = sorted({tuple(sorted((int(a), int(b)) for a, b in
                                    (s.get("hand_req") or {}).items()))
                        for s in sols})
        stats[str(k)] = {
            "nodes": r["stats"].get("nodes"),
            "solutions": len(sols),
            "distinct_hands": len(hands),
            "budget_exhausted": r["stats"].get("budget_exhausted"),
            "exhaustive": (not r["stats"].get("budget_exhausted") and
                           len(sols) < caps.get(k, 1000)),
            "wall_s": round(time.time() - t0, 3),
            "hands": [dict(h) for h in hands],
        }
        solutions.extend(sols)
    return {"solutions": solutions, "stats": stats}


def _witness_hand(tactic, deck_counts, fillers, hand_size=5):
    avail = Counter({int(k): int(v) for k, v in deck_counts.items()})
    slots = list(tactic.get("H") or [])
    d_need = Counter(int(s["cid"]) for s in tactic.get("D") or []
                     if s.get("k") == "named")
    order = sorted(range(len(slots)),
                   key=lambda i: 0 if slots[i].get("k") == "named" else 1)
    hand = []
    ok = True
    for i in order:
        s = slots[i]
        cands = []
        if s.get("k") == "named":
            cands = [int(s["cid"])]
        else:
            src = s.get("source_cid")

            def ckey(c):
                unsafe = d_need.get(c, 0) > 0 and avail[c] <= d_need[c]
                return (1 if unsafe else 0, 0 if c == src else 1,
                        0 if FL.normal_summonable(c) else 1, c)
            cands = sorted((c for c in avail if avail[c] > 0 and
                            T.slot_matches(s, c)), key=ckey)
        pick = next((c for c in cands if avail.get(c, 0) > 0), None)
        if pick is None:
            ok = False
            break
        avail[pick] -= 1
        hand.append(pick)
    if not ok:
        assign, _ = T.assign_slots(slots, deck_counts)
        if assign is None:
            return None
        hand = [assign[s["slot"]] for s in slots]
        avail = Counter({int(k): int(v) for k, v in deck_counts.items()})
        for c in hand:
            avail[c] -= 1
    for c in fillers:
        if len(hand) >= hand_size:
            break
        if avail.get(int(c), 0) > 0:
            avail[int(c)] -= 1
            hand.append(int(c))
    if len(hand) < hand_size:
        for c in sorted(avail):
            while len(hand) < hand_size and avail[c] > 0:
                avail[c] -= 1
                hand.append(c)
    return hand if len(hand) == hand_size else None


def verify_tactic(tactic, deck, goal, fillers, extra_c=None):
    deck_c = Counter(int(c) for c in deck["main"])
    extra_c = extra_c or Counter(int(c) for c in deck["extra"])
    fl = list(fillers) + [c for c in D.FILLER_POOL if c not in fillers]
    hand = _witness_hand(tactic, deck_c, fl)
    if hand is None:
        return {"ok": False, "stage": "witness_hand", "mismatch": "no_hand"}
    res = T.feasible(tactic, deck_c, hand, extra=extra_c)
    if res["status"] in (T.VIOLATED, T.UNKNOWN):
        return {"ok": False, "stage": "feasible", "hand": hand,
                "reasons": res["reasons"]}
    plan = T.bind_plan(tactic, res["assignment"])
    plan["plan_hash"] = BS._plan_hash(plan["steps"])
    vr = V.verify_plan(deck, plan, hand=hand, field=[], grave=[],
                       material_card=goal.get("material_card"),
                       material_filter=goal.get("material_filter"), probe=True)
    out = {
        "ok": bool(vr["ok"] and vr["g1_legal_xyz"] and
                   vr["g2_material_condition"] and
                   vr["g3_granted_negate"] and vr["target_survived_probe"]),
        "stage": "engine", "hand": hand, "plan_hash": plan["plan_hash"],
        "steps": plan["steps"], "g1": vr["g1_legal_xyz"],
        "g2": vr["g2_material_condition"], "g3": vr["g3_granted_negate"],
        "survived": vr["target_survived_probe"],
        "probe": vr["probe"], "mismatch": vr["mismatch"],
        "grant_link": vr["g3_grant_chain_link"],
    }
    return out


def build_db(goal=None, candidates=D.CANDIDATES_5, supports=(D.EQUATION, D.MAGE),
             ks=(1, 2, 3, 4), do_verify=True, save=True,
             save_name="tactics_db.json"):
    goal = goal or {"target": D.TARGET, "goal_level": "G3",
                    "granted_by": D.GRANT, "material_card": D.GRANT}
    fillers = (126218, 212652, 259314, 296499, 473469, 596051, 62279055)
    deck = discovery_deck(candidates, supports, fillers)
    t0 = time.time()
    disc = run_discovery(deck, goal, ks=ks)
    tactics, errors = CP.compile_solutions(disc["solutions"], goal)
    universe = set(deck["main"]) | set(deck["extra"]) | set(
        D.load_base_deck()["main"]) | set(D.CANDIDATES_5) | {D.ADDON,
        D.EQUATION, D.MAGE, D.TARGET, D.GRANT} | set(D.FILLER_POOL)
    kept = PR.prune(tactics, universe)
    verify = {}
    if do_verify:
        for t in kept:
            vr = verify_tactic(t, deck, goal, fillers)
            verify[t["id"]] = vr
            t["meta"]["engine_verified"] = bool(vr.get("ok"))
            t["meta"]["verify"] = vr
            if vr.get("ok"):
                t["sources"]["E"].append("real_engine_verification")
                t["sources"]["A"].append("real_engine_verification")
    verified = sum(1 for t in kept if t["meta"].get("engine_verified"))
    info = D.detect_supports(kept, candidates)
    out = {
        "schema": "r253_tactics_v1", "goal": goal,
        "discovery_deck": {"main": deck["main"], "extra": deck["extra"]},
        "discovery_stats": disc["stats"], "compile_errors": errors,
        "n_solutions": len(disc["solutions"]),
        "n_compiled": len(tactics), "n_kept": len(kept),
        "n_engine_verified": verified,
        "supports_detected": info, "universe": sorted(universe),
        "tactics": kept,
        "elapsed_s": round(time.time() - t0, 2),
        "version": P.canonical_sha([T.condition_key(t) for t in kept])[:16],
    }
    if save:
        P.write_json(save_name, out)
    return out
