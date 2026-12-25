"""Run R25.2 L1-L7 scenarios and persist structured results."""
import json
import time

from . import goals as G
from . import verify as V
from .l5_runner import run_l5
from .runner_util import (deck_path, hand_from_req, load_deck, save_json,
                          solve_verify)


def _goal(target=88021907, granted_by=17946349):
    return {"target": int(target), "goal_level": "G3",
            "granted_by": int(granted_by),
            "material_card": int(granted_by)}


def run_l1_l4(deck, goal):
    out = {}
    out["L1"] = solve_verify(
        deck, goal, hand=[], field=[36521307, 27182739, 17946349],
        max_hand=0, budget=30000, max_solutions=5)
    out["L2"] = solve_verify(
        deck, goal, hand=[17946349], field=[36521307, 27182739],
        max_hand=1, budget=30000, max_solutions=5)
    out["L3"] = solve_verify(
        deck, goal, hand=[16360142], field=[36521307], grave=[17946349],
        max_hand=1, budget=30000, max_solutions=5)
    hand5 = [36521307, 27182739, 17946349, 87804365, 14025912]
    out["L4"] = solve_verify(
        deck, goal, hand=hand5, field=[], grave=[], max_hand=5,
        budget=30000, max_solutions=10)
    sel = out["L4"].get("selected") or {}
    out["L4"]["input_hand"] = hand5
    out["L4"]["baseline_r251_hand_size"] = 5
    out["L4"]["selected_hand_size"] = sel.get("hand_size")
    out["L4"]["cards_saved_vs_r251"] = 5 - int(sel.get("hand_size") or 5)
    # Also verify the minimal subset alone as an inferred start.
    if sel.get("hand_req"):
        sub = hand_from_req(sel["hand_req"])
        full = sel.get("steps") or []
        full_plan = dict(sel)
        vr2 = V.verify_plan(deck, sel, hand=sub, field=[], grave=[],
                            material_card=17946349)
        out["L4"]["subset_only_verification"] = {
            "hand": sub, "ok": vr2["ok"], "g3": vr2["g3_granted_negate"]}
    return out


def run_l6(deck, goal):
    ext = {"main": list(deck["main"]) + [80965043],
           "extra": list(deck["extra"])}
    res = solve_verify(deck=ext, goal=goal, hand=None, field=[], grave=[],
                       max_hand=2, budget=150000, max_solutions=100)
    new_card = 80965043
    new_hands = []
    for s in res.get("solutions_brief") or ():
        hr = s.get("hand_req") or {}
        if str(new_card) in hr or new_card in hr:
            new_hands.append(hr)
    sel = res.get("selected") or {}
    res["expanded_deck"] = {"main_count": len(ext["main"]),
                            "extra_count": len(ext["extra"]),
                            "added_card": new_card,
                            "legal_main_range": "40-60",
                            "copies_of_added": ext["main"].count(new_card)}
    res["new_card_hands_found"] = new_hands[:10]
    # Verify the first hand containing the added card.
    if new_hands:
        from . import backward as B
        hand = hand_from_req(new_hands[0])
        r2 = B.solve(ext, goal, hand=hand, field=[], grave=[], max_hand=2,
                     budget=30000, max_solutions=5)
        plan = min(r2["solutions"], key=lambda s: (len(s["steps"]),
                                                   s["plan_hash"]))
        vr = V.verify_plan(ext, plan, hand=hand, field=[], grave=[],
                           material_card=17946349)
        res["new_card_hand_verification"] = {
            "hand": hand, "steps": plan["steps"], "ok": vr["ok"],
            "g1": vr["g1_legal_xyz"], "g2": vr["g2_material_condition"],
            "g3": vr["g3_granted_negate"], "probe": vr["probe"],
            "grant_link": vr["g3_grant_chain_link"]}
    return res


def run_l7(deck):
    goals = G.infer_goals(deck, capability="negate", scope="omni")
    out = {"schema": "r252_l7_v1", "inferred_goals": goals, "targets": {}}
    for g in goals:
        res = solve_verify(deck=deck, goal=g, hand=None, field=[], grave=[],
                           max_hand=2, budget=80000, max_solutions=30)
        out["targets"][str(g["target"])] = {
            "goal": g, "ok": res.get("ok"),
            "solver_stats": res.get("solver_stats"),
            "selected": res.get("selected"),
            "verification": res.get("verification"),
            "plan_hash_pre_engine": res.get("plan_hash_pre_engine"),
        }
    return out


def main():
    t0 = time.time()
    deck = load_deck()
    goal = _goal()
    core = {"schema": "r252_core_v1", "deck": str(deck_path()),
            "goal": goal, "scenarios": {}}
    core["scenarios"].update(run_l1_l4(deck, goal))
    core["scenarios"]["L6"] = run_l6(deck, goal)
    core["scenarios"]["L7"] = run_l7(deck)
    save_json("results_core.json", core)
    l4 = core["scenarios"]["L4"].get("selected_full")
    if l4 is not None:
        save_json("trace_L4.json", {
            "plan_hash_pre_engine": core["scenarios"]["L4"]["plan_hash_pre_engine"],
            "steps": l4.get("steps"), "backward_trace": l4.get("trace"),
            "metrics": l4.get("metrics"), "final": l4.get("final"),
            "engine_verification": core["scenarios"]["L4"].get("verification"),
        })
    l5 = run_l5(deck, goal)
    save_json("results_l5.json", l5)
    return {
        "core_path": str(save_json("results_core.json", core)),
        "l5_path": str(save_json("results_l5.json", l5)),
        "elapsed_s": round(time.time() - t0, 2),
    }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1))
