"""R25.2 pair-route engine controls and counterexamples."""
import json
from collections import Counter

from experiments.circular_v2.r252 import backward_setup as BS
from experiments.circular_v2.r252 import verify as V

from . import deck as D
from . import paths as P
from . import tactic as T

PAIRS = [
    {"name": "减武+圆武", "pair": (16360142, 36521307),
     "deck_req": {17946349: 1, 14025912: 1}},
    {"name": "径武+圆武", "pair": (17946349, 36521307),
     "deck_req": {16360142: 1}},
    {"name": "径武+挖矿", "pair": (17946349, 57160136),
     "deck_req": {36521307: 1, 27182739: 1, 14025912: 1}},
    {"name": "西格马+圆武", "pair": (27182739, 36521307),
     "deck_req": {17946349: 1, 14025912: 1}},
    {"name": "西格马+挖矿", "pair": (27182739, 57160136),
     "deck_req": {36521307: 1, 17946349: 1, 14025912: 1}},
]
FILL = [10045474, 14558127, 59438930]
GOAL = {"target": D.TARGET, "goal_level": "G3",
        "granted_by": D.GRANT, "material_card": D.GRANT}


def _find_alt(db, bd, hand):
    cnt = Counter(int(c) for c in bd["main"])
    ex = Counter(int(c) for c in bd["extra"])
    for t in db["tactics"]:
        r = T.feasible(t, cnt, hand, extra=ex)
        if r["status"] in (T.SATISFIED, T.SATISFIED_ASSUMED):
            return t, r
    return None, None


def engine_checks(db, bd=None):
    bd = bd or D.load_base_deck()
    l5 = json.loads((P.R252_OUT / "results_l5.json").read_text(
        encoding="utf8"))
    out = {"control_pair_plans": [], "counterexamples": [], "reordered": []}
    for p in PAIRS:
        hand5 = list(p["pair"]) + list(FILL)
        pv = next(x for x in l5["pair_verified"]
                  if set(int(k) for k in x["hand_req"]) == set(p["pair"]))
        plan = {"steps": pv["steps"], "target": D.TARGET,
                "hand_req": pv["hand_req"], "plan_hash": pv["plan_hash"]}
        vr = V.verify_plan(bd, plan, hand=hand5, field=[], grave=[],
                           material_card=GOAL["material_card"],
                           material_filter=None, probe=True)
        out["control_pair_plans"].append({
            "pair": p["name"], "hand": hand5,
            "ok": bool(vr["ok"] and vr["g3_granted_negate"] and
                       vr["target_survived_probe"]),
            "g1": vr["g1_legal_xyz"], "g2": vr["g2_material_condition"],
            "g3": vr["g3_granted_negate"],
            "survived": vr["target_survived_probe"],
            "mismatch": vr["mismatch"]})
        miss = next(iter(p["deck_req"]))
        hand = list(p["pair"]) + [miss] + FILL[:2]
        alt, r = _find_alt(db, bd, hand)
        if alt is None:
            out["counterexamples"].append({
                "pair": p["name"], "hand": hand, "missing_card": miss,
                "alt": None, "ok": False})
            continue
        plan2 = T.bind_plan(alt, r["assignment"])
        plan2["plan_hash"] = BS._plan_hash(plan2["steps"])
        vr2 = V.verify_plan(bd, plan2, hand=hand, field=[], grave=[],
                            material_card=GOAL["material_card"],
                            material_filter=None, probe=True)
        out["counterexamples"].append({
            "pair": p["name"], "hand": hand, "missing_card": miss,
            "alt_tactic": alt["id"], "ok": bool(vr2["ok"] and
                                                 vr2["g3_granted_negate"] and
                                                 vr2["target_survived_probe"]),
            "g1": vr2["g1_legal_xyz"], "g2": vr2["g2_material_condition"],
            "g3": vr2["g3_granted_negate"],
            "survived": vr2["target_survived_probe"],
            "mismatch": vr2["mismatch"]})
    pv = l5["pair_verified"][0]
    plan = {"steps": pv["steps"], "target": D.TARGET,
            "hand_req": pv["hand_req"], "plan_hash": pv["plan_hash"]}
    hand5 = list(PAIRS[0]["pair"]) + list(FILL)
    bd2 = {"main": list(reversed(bd["main"])),
           "extra": list(reversed(bd["extra"]))}
    vr3 = V.verify_plan(bd2, plan, hand=hand5, field=[], grave=[],
                        material_card=GOAL["material_card"],
                        material_filter=None, probe=True)
    out["reordered"].append({"pair": PAIRS[0]["name"], "order": "reversed",
                             "ok": bool(vr3["ok"] and
                                        vr3["g3_granted_negate"]),
                             "mismatch": vr3["mismatch"]})
    return out


def r252_runs():
    l5 = json.loads((P.R252_OUT / "results_l5.json").read_text(
        encoding="utf8"))
    runs = {}
    for k, r in l5["runs"].items():
        st = r.get("stats") or {}
        runs[k] = {
            "budget": r["budget"], "max_solutions": r["max_solutions"],
            "solutions_count": r["solutions_count"],
            "distinct_hand_count": r["distinct_hand_count"],
            "exhaustive": r["exhaustive"],
            "budget_exhausted": st.get("budget_exhausted"),
            "nodes": st.get("nodes"),
            "material_sets_truncated": st.get("material_sets_truncated"),
            "order_truncated": st.get("order_truncated")}
    return {
        "runs": runs, "pair_hands": l5["pair_hands"],
        "single_card_checks_all_false": all(
            not v.get("ok") for v in l5["single_card_checks"].values()),
        "k3_minimal_candidates_found": l5["k3_minimal_candidates_found"],
        "k3_verified": len(l5.get("k3_verified") or []),
        "k4_k5_samples": {k: len(v) for k, v in
                          (l5.get("k4_k5_samples") or {}).items()},
        "k5_completion_ok": bool(
            (l5.get("k5_completion") or {}).get("five_card_verify", {})
            .get("ok"))}
