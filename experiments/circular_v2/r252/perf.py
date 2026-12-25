"""Backward vs pure-forward performance and budget sensitivity table."""
import json
from collections import Counter

from . import backward as B
from . import forward_compare as FW
from . import paths as P
from . import verify as V
from .runner_util import load_deck, save_json, select_plan

SCEN = (
    ("L1_field3", [], [36521307, 27182739, 17946349]),
    ("L2_field2_hand1", [17946349], [36521307, 27182739]),
    ("L4_two_card", [36521307, 17946349], []),
    ("L4_five_card", [36521307, 27182739, 17946349, 87804365, 14025912], []),
)


def _hand_multisets(counter, k):
    dp = [0] * (k + 1)
    dp[0] = 1
    for n in counter.values():
        for s in range(k, -1, -1):
            for take in range(1, min(n, k - s) + 1):
                dp[s + take] += dp[s]
    return dp[k]


def _forward_plan(res, goal):
    return {"steps": res.get("steps") or [], "target": goal["target"]}


def _verify(deck, plan, hand, field, target):
    vr = V.verify_plan(deck, plan, hand=hand, field=field, grave=[],
                       material_card=None, probe=True)
    return {
        "engine_ok": vr["ok"],
        "g1_legal_xyz": vr["g1_legal_xyz"],
        "g2_target_present": vr["g2_material_condition"],
        "g3_granted_negate": vr["g3_granted_negate"],
        "probe": vr["probe"], "mismatch": vr["mismatch"],
        "steps": plan.get("steps"),
    }


def main():
    deck = load_deck()
    goal = {"target": 88021907, "goal_level": "G3",
            "granted_by": 17946349, "material_card": 17946349}
    out = {"schema": "r252_perf_v1", "scenarios": {},
           "budget_sensitivity": {}, "hand_inference": {}}
    for name, hand, field in SCEN:
        fb1 = FW.forward_search(deck, goal, hand, field=field, budget=2000,
                                max_depth=8)
        fb2 = FW.forward_search(deck, goal, hand, field=field, budget=2000,
                                max_depth=8)
        b = B.solve(deck, goal, hand=hand, field=field, grave=[],
                    max_hand=len(hand), budget=30000, max_solutions=10)
        plan = select_plan(b["solutions"]) if b.get("ok") else None
        bp = None
        if plan is not None:
            bp = _verify(deck, plan, hand, field, goal["target"])
            bp["plan_hash_pre_engine"] = plan["plan_hash"]
        out["scenarios"][name] = {
            "hand": hand, "field": field,
            "backward": {"ok": bool(b.get("ok")),
                         "stats": b.get("stats"),
                         "solutions": len(b.get("solutions") or []),
                         "verification": bp},
            "forward": {
                "cold": {k: fb1.get(k) for k in
                         ("ok", "nodes", "actions", "depth", "elapsed_s",
                          "first_solution_node", "budget_exhausted")},
                "warm": {k: fb2.get(k) for k in
                         ("ok", "nodes", "actions", "depth", "elapsed_s",
                          "first_solution_node", "budget_exhausted")},
                "verification": (_verify(deck, _forward_plan(fb1, goal),
                                         hand, field, goal["target"])
                                 if fb1.get("ok") else None),
            },
        }
    for b in (500, 1000, 5000, 30000):
        r = B.solve(deck, goal, hand=SCEN[3][1], field=[], grave=[],
                    max_hand=5, budget=b, max_solutions=10)
        out["budget_sensitivity"].setdefault("L4_five_card", []).append({
            "budget": b, "ok": bool(r.get("ok")),
            "nodes": r["stats"].get("nodes"),
            "solutions": len(r.get("solutions") or []),
            "first_solution_node": r["stats"].get("first_solution_node"),
            "budget_exhausted": r["stats"].get("budget_exhausted"),
            "elapsed_s": r["stats"].get("elapsed_s"),
        })
    for b in (2000, 10000, 50000, 150000):
        r = B.solve(deck, goal, hand=None, field=[], grave=[],
                    max_hand=2, budget=b, max_solutions=200)
        hands = {tuple(sorted((s.get("hand_req") or {}).items()))
                 for s in r.get("solutions") or []}
        out["budget_sensitivity"].setdefault("L5_infer_k2", []).append({
            "budget": b, "ok": bool(r.get("ok")),
            "nodes": r["stats"].get("nodes"),
            "solutions": len(r.get("solutions") or []),
            "distinct_hands": len(hands),
            "budget_exhausted": r["stats"].get("budget_exhausted"),
            "elapsed_s": r["stats"].get("elapsed_s"),
        })
    main_counter = Counter(int(c) for c in deck["main"])
    out["hand_inference"] = {
        "deck_unique_main_cards": len(main_counter),
        "deck_main_cards": sum(main_counter.values()),
        "hand_multiset_counts": {
            str(k): _hand_multisets(main_counter, k) for k in range(1, 6)},
        "l5_exhaustive_k2": "5 distinct 2-card hands, 11 abstract solutions",
        "forward_requires_fixed_hand": True,
        "forward_inference_cost_note": (
            "Pure forward BFS takes one fixed initial state; inferring a hand "
            "means enumerating hands. k=5 multiset count is reported; it was "
            "not enumerated."),
    }
    l5_path = P.OUT / "results_l5.json"
    if l5_path.exists():
        l5 = json.loads(l5_path.read_text(encoding="utf-8"))
        out["hand_inference"]["l5_runs"] = {
            k: {"nodes": v["stats"].get("nodes"),
                "distinct_hands": v["distinct_hand_count"],
                "solutions": v["solutions_count"],
                "exhaustive": v["exhaustive"]}
            for k, v in l5["runs"].items()}
    save_json("results_perf.json", out)
    return out


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1)[:3000])
