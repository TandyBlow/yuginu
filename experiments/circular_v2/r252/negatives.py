"""G3 positive/negative controls and counterexample records."""
from collections import Counter

from . import backward as B
from . import engine_exec as EE
from . import verify as V


def _selected(res):
    if not res.get("ok"):
        return None
    return min(res["solutions"], key=lambda s: (
        sum((s.get("hand_req") or {}).values()),
        len(s.get("steps") or ()), s["plan_hash"]))


def _v(deck, plan, hand, field=(), material_card=17946349,
       probe_detach_cid=None):
    vr = V.verify_plan(deck, plan, hand=hand, field=field, grave=[],
                       material_card=material_card,
                       probe_detach_cid=probe_detach_cid)
    return {"ok": vr["ok"], "g1": vr["g1_legal_xyz"],
            "g2": vr["g2_material_condition"],
            "g3": vr["g3_granted_negate"],
            "target_survived": vr["target_survived_probe"],
            "probe": vr["probe"], "grant_link": vr["g3_grant_chain_link"],
            "steps": plan.get("steps"), "final": vr["final"],
            "mismatch": vr["mismatch"]}


def run_negatives(deck, goal):
    out = {"schema": "r252_negatives_v1"}
    # Positive same-turn grant, and grant persistence after detaching Diamond.
    r = B.solve(deck, goal, hand=[36521307, 17946349], field=[], grave=[],
                max_hand=2, budget=30000, max_solutions=5)
    pos = _selected(r)
    out["positive_same_turn"] = _v(deck, pos, [36521307, 17946349])
    out["detach_diamond_then_use"] = _v(
        deck, pos, [36521307, 17946349], probe_detach_cid=17946349)
    # No Diamond among Xyz materials.
    g2 = {"target": 88021907, "goal_level": "G2"}
    r2 = B.solve(deck, g2, hand=[], field=[36521307, 27182739, 16360142],
                 grave=[], max_hand=0, budget=20000, max_solutions=3)
    p2 = _selected(r2)
    out["no_diamond_material"] = _v(
        deck, p2, [], field=[36521307, 27182739, 16360142],
        material_card=None)
    # Diamond on field, but not used as material.
    g2e = {"target": 88021907, "goal_level": "G2",
           "material_exclude": [17946349]}
    f3 = [36521307, 27182739, 16360142, 17946349]
    r3 = B.solve(deck, g2e, hand=[], field=f3, grave=[], max_hand=0,
                 budget=20000, max_solutions=3)
    p3 = _selected(r3)
    out["diamond_on_field_not_material"] = _v(
        deck, p3, [], field=f3, material_card=None)
    # Diamond's revive effect used earlier (as its own effect) then Xyz grant.
    hand5 = [36521307, 27182739, 17946349, 87804365, 14025912]
    r4 = B.solve(deck, goal, hand=hand5, field=[], grave=[], max_hand=5,
                 budget=30000, max_solutions=10)
    rev_plans = [s for s in (r4.get("solutions") or [])
                 if any(st.get("op") == "trigger" and st.get("card") == 17946349
                        for st in s.get("steps") or ())]
    if rev_plans:
        p4 = min(rev_plans, key=lambda s: (len(s["steps"]), s["plan_hash"]))
        out["diamond_revive_then_grant"] = _v(deck, p4, hand5)
    else:
        out["diamond_revive_then_grant"] = {"ok": False,
                                            "reason": "plan_not_found"}
    # Grant duration: after ending the turn, opponent Book of Moon sees no grant.
    out["end_turn_expired_probe"] = EE.replay_plan(
        deck, pos, hand=[36521307, 17946349],
        opp_hand=[14087893, 89631139, 89631139, 89631139, 89631139],
        probe_code=14087893, max_prompts=140)["probe"]
    out["same_turn_use_count"] = {
        "status": "not_engine_tested",
        "evidence": "raw Lua e1:SetCountLimit(1) on granted quick effect",
    }
    return out


if __name__ == "__main__":
    import json

    from .runner_util import load_deck, save_json

    deck = load_deck()
    goal = {"target": 88021907, "goal_level": "G3",
            "granted_by": 17946349, "material_card": 17946349}
    res = run_negatives(deck, goal)
    save_json("results_negatives.json", res)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:1500])
