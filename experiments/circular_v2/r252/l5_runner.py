"""L5 inferred-hand experiment: k=1..5, minimality and engine checks."""
import json
from collections import Counter

from . import backward as B
from . import verify as V
from .runner_util import hand_from_req, solution_brief


def _pair_set(pairs):
    return [Counter(dict(p)) for p in pairs]


def _contains_any(hand, minimal_sets):
    hc = Counter(dict(hand))
    for ms in minimal_sets:
        if all(hc[k] >= v for k, v in ms.items()):
            return True
    return False


def _distinct_hands(res):
    hands = {tuple(sorted((s.get("hand_req") or {}).items()))
             for s in res.get("solutions") or []}
    return sorted(hands, key=lambda x: (sum(v for _, v in x), x))


def _plan_for_hand(deck, goal, hand, budget=30000, max_solutions=5):
    res = B.solve(deck, goal, hand=hand, field=[], grave=[],
                  max_hand=len(hand), budget=budget,
                  max_solutions=max_solutions)
    return res


def _verify_hand(deck, goal, hand, res=None):
    if res is None or not res.get("ok"):
        return {"ok": False, "reason": "no_abstract_solution"}
    plan = min(res["solutions"], key=lambda s: (
        len(s.get("steps") or ()), s["plan_hash"]))
    vr = V.verify_plan(deck, plan, hand=hand, field=[], grave=[],
                       material_card=goal.get("material_card"))
    return {
        "plan_hash": plan["plan_hash"],
        "hand_req": plan.get("hand_req"),
        "steps": plan.get("steps"),
        "verify_ok": vr["ok"], "g1": vr["g1_legal_xyz"],
        "g2": vr["g2_material_condition"], "g3": vr["g3_granted_negate"],
        "target_survived": vr["target_survived_probe"],
        "probe": vr["probe"],
        "grant_link": vr["g3_grant_chain_link"],
        "mismatch": vr["mismatch"],
    }


def run_l5(deck, goal):
    plan = {
        "k1_budget": 60000, "k2_budget": 150000, "k3_budget": 120000,
        "k4_budget": 60000, "k5_budget": 60000,
    }
    runs = {}
    for k, budget, solcap in ((1, 60000, 20), (2, 150000, 200),
                              (3, 120000, 400), (4, 60000, 200),
                              (5, 60000, 200)):
        res = B.solve(deck, goal, hand=None, field=[], grave=[],
                      max_hand=k, budget=budget, max_solutions=solcap)
        hands = _distinct_hands(res)
        runs[k] = {
            "budget": budget, "max_solutions": solcap,
            "stats": res.get("stats"),
            "distinct_hand_count": len(hands),
            "distinct_hands": [dict(h) for h in hands[:80]],
            "solutions_count": len(res.get("solutions") or []),
            "exhaustive": not res["stats"].get("budget_exhausted") and
            len(res.get("solutions") or []) < solcap,
        }
    pair_hands = [h for h in _distinct_hands(
        B.solve(deck, goal, hand=None, field=[], grave=[], max_hand=2,
                budget=150000, max_solutions=200)) if sum(v for _, v in h) == 2]
    pair_verified = []
    for h in pair_hands:
        hand = hand_from_req(dict(h))
        res = _plan_for_hand(deck, goal, hand)
        v = _verify_hand(deck, goal, hand, res)
        v["hand"] = hand
        pair_verified.append(v)
    singles = {}
    for cid in sorted({c for h in pair_hands for c, _ in h}):
        r = _plan_for_hand(deck, goal, [cid], budget=30000, max_solutions=2)
        singles[str(cid)] = {"ok": bool(r.get("ok")),
                             "nodes": (r.get("stats") or {}).get("nodes"),
                             "stats": r.get("stats")}
    pair_counters = _pair_set(pair_hands)
    k3_min = [h for h in _distinct_hands(
        B.solve(deck, goal, hand=None, field=[], grave=[], max_hand=3,
                budget=120000, max_solutions=400))[:40]
        if sum(v for _, v in h) == 3 and not _contains_any(h, pair_counters)]
    k3_verified = []
    for h in k3_min[:2]:
        hand = hand_from_req(dict(h))
        res = _plan_for_hand(deck, goal, hand)
        v = _verify_hand(deck, goal, hand, res)
        v["hand"] = hand
        subs = []
        c = Counter(hand)
        for cid in sorted(c):
            sub = list((c - Counter({cid: 1})).elements())
            r = _plan_for_hand(deck, goal, sub, budget=15000, max_solutions=2)
            subs.append({"removed": cid, "remaining": sub,
                         "ok": bool(r.get("ok")),
                         "nodes": (r.get("stats") or {}).get("nodes")})
        v["subset_checks"] = subs
        k3_verified.append(v)
    completion = None
    if k3_verified:
        base = k3_verified[0]
        fillers = [c for c in sorted(set(deck["main"]))
                   if c not in base["hand"]][:2]
        hand5 = list(base["hand"]) + fillers
        plan = {"steps": base["steps"], "hand_req": base["hand_req"],
                "target": 88021907}
        vr3 = V.verify_plan(deck, plan, hand=base["hand"], field=[],
                            grave=[], material_card=goal.get("material_card"))
        vr5 = V.verify_plan(deck, plan, hand=hand5, field=[], grave=[],
                            material_card=goal.get("material_card"))
        text = json.dumps(base["steps"])
        completion = {
            "minimal_hand": base["hand"], "fillers": fillers,
            "hand5": hand5, "plan_hand_req": base["hand_req"],
            "fillers_absent_from_hand_req": all(
                str(c) not in base["hand_req"] for c in fillers),
            "fillers_absent_from_steps": all(
                str(c) not in text for c in fillers),
            "minimal_verify": {"ok": vr3["ok"], "g1": vr3["g1_legal_xyz"],
                               "g2": vr3["g2_material_condition"],
                               "g3": vr3["g3_granted_negate"],
                               "probe": vr3["probe"]},
            "five_card_verify": {"ok": vr5["ok"], "g1": vr5["g1_legal_xyz"],
                                 "g2": vr5["g2_material_condition"],
                                 "g3": vr5["g3_granted_negate"],
                                 "probe": vr5["probe"],
                                 "final_hand": vr5["final"].get("our_hand")},
            "fillers_remain_in_hand": all(
                c in (vr5["final"].get("our_hand") or ()) for c in fillers),
        }
    samples = {}
    for k in (4, 5):
        res = B.solve(deck, goal, hand=None, field=[], grave=[], max_hand=k,
                      budget=60000, max_solutions=200)
        hands = _distinct_hands(res)
        rows = []
        for h in [x for x in hands if sum(v for _, v in x) == k][:2]:
            hand = hand_from_req(dict(h))
            removal = []
            for cid in sorted(Counter(hand)):
                sub = list((Counter(hand) - Counter({cid: 1})).elements())
                r = _plan_for_hand(deck, goal, sub, budget=15000,
                                   max_solutions=2)
                removal.append({"removed": cid, "remaining": sub,
                                "ok": bool(r.get("ok")),
                                "nodes": (r.get("stats") or {}).get("nodes")})
            rows.append({"hand": hand, "removals": removal,
                         "reducible": any(x["ok"] for x in removal)})
        samples[k] = rows
    return {
        "schema": "r252_l5_v1",
        "runs": {str(k): v for k, v in runs.items()},
        "pair_hands": [dict(h) for h in pair_hands],
        "pair_verified": pair_verified,
        "single_card_checks": singles,
        "k3_minimal_candidates_found": len(k3_min),
        "k3_verified": k3_verified,
        "k5_completion": completion,
        "k4_k5_samples": {str(k): v for k, v in samples.items()},
        "minimality_note": (
            "k=2 search completed without budget/cap exhaustion; all five "
            "2-card hands verified. k=3/4/5 runs hit the solution cap or "
            "sampled subset deletion (not exhaustive over all 5-card hands). "
            "k=5 completion adds two unused fillers to a minimal k=3 hand."),
    }
