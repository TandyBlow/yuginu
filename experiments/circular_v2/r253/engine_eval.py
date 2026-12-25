"""Engine replay helpers for model-positive hands and solver fallback."""
from experiments.circular_v2.r252 import backward as B
from experiments.circular_v2.r252 import backward_setup as BS
from experiments.circular_v2.r252 import verify as V

from . import deck as D
from . import tactic as T

GOAL = {"target": D.TARGET, "goal_level": "G3",
        "granted_by": D.GRANT, "material_card": D.GRANT}


def _ok(vr):
    return bool(vr.get("ok") and vr.get("g1_legal_xyz") and
                vr.get("g2_material_condition") and
                vr.get("g3_granted_negate") and vr.get("target_survived_probe"))


class Runner:
    def __init__(self, db_full, db_v0=None, db_iter=None):
        self.db_full = db_full
        self.db_v0 = db_v0
        self.db_iter = db_iter
        self.cache = {}
        self.engine_calls = 0

    def model(self, db, cnt, ex, hand):
        app, unknown = [], 0
        h_any = False
        for t in db["tactics"]:
            r = T.feasible(t, cnt, hand, extra=ex)
            st = r["status"]
            if st in (T.SATISFIED, T.SATISFIED_ASSUMED, T.ENGINE_VERIFIED):
                app.append((t, r))
                h_any = True
            elif st == T.UNKNOWN:
                unknown += 1
            else:
                kinds = {x.get("kind") for x in (r.get("reasons") or [])}
                if "hand_missing" not in kinds:
                    h_any = True
        return app, unknown, h_any

    def replay(self, deck_name, deck, t, r, hand):
        key = (deck_name, tuple(sorted(int(c) for c in hand)), t["id"])
        if key in self.cache:
            return self.cache[key]
        plan = T.bind_plan(t, r["assignment"])
        plan["plan_hash"] = BS._plan_hash(plan["steps"])
        try:
            vr = V.verify_plan(deck, plan, hand=hand, field=[], grave=[],
                               material_card=GOAL["material_card"],
                               material_filter=None, probe=True)
            out = {"tactic_id": t["id"], "ok": _ok(vr),
                   "g1": vr.get("g1_legal_xyz"),
                   "g2": vr.get("g2_material_condition"),
                   "g3": vr.get("g3_granted_negate"),
                   "survived": vr.get("target_survived_probe"),
                   "mismatch": vr.get("mismatch"), "error": None}
        except Exception as e:
            out = {"tactic_id": t["id"], "ok": False, "error": repr(e),
                   "mismatch": "exception"}
        self.engine_calls += 1
        self.cache[key] = out
        return out

    def solver_replan(self, deck, hand, max_solutions=6, budget=60000):
        try:
            res = B.solve(deck, GOAL, hand=list(hand), field=[], grave=[],
                          max_hand=5, budget=budget,
                          max_solutions=max_solutions, max_order_nodes=3000)
        except Exception as e:
            return {"found": 0, "ok": False, "error": repr(e)}
        sols = res.get("solutions") or []
        tried = 0
        for sol in sols[:4]:
            steps = sol.get("steps") or []
            if not steps:
                continue
            plan = {"steps": steps, "target": D.TARGET,
                    "hand_req": sol.get("hand_req") or {},
                    "plan_hash": sol.get("plan_hash") or
                    BS._plan_hash(steps)}
            try:
                vr = V.verify_plan(deck, plan, hand=hand, field=[],
                                   grave=[], material_card=GOAL["material_card"],
                                   material_filter=None, probe=True)
                self.engine_calls += 1
                tried += 1
                if _ok(vr):
                    return {"found": len(sols), "ok": True, "tried": tried,
                            "mismatch": vr.get("mismatch")}
            except Exception as e:
                tried += 1
        return {"found": len(sols), "ok": False, "tried": tried}

    def eval_hand(self, db, deck_name, deck, cnt, ex, hand, engine=True,
                  fallback=False):
        app, unknown, h_any = self.model(db, cnt, ex, hand)
        out = {"positive": bool(app), "unknown": unknown, "h_any": h_any,
               "engine_ok": None, "tactic_id": None, "g1": None,
               "g2": None, "g3": None, "survived": None,
               "mismatch": None, "error": None, "tried": [],
               "replan": None}
        if not app:
            if unknown:
                out["model_status"] = "unknown"
            else:
                out["model_status"] = "negative"
            return out
        out["model_status"] = "positive"
        if not engine:
            return out
        for t, r in app:
            rr = self.replay(deck_name, deck, t, r, hand)
            out["tried"].append({"tactic_id": t["id"], "ok": rr["ok"],
                                 "mismatch": rr.get("mismatch")})
            if rr["ok"]:
                out.update({"engine_ok": True, "tactic_id": t["id"],
                            "g1": rr["g1"], "g2": rr["g2"], "g3": rr["g3"],
                            "survived": rr["survived"],
                            "mismatch": rr["mismatch"]})
                return out
            if out["tactic_id"] is None:
                out.update({"tactic_id": t["id"], "g1": rr["g1"],
                            "g2": rr["g2"], "g3": rr["g3"],
                            "survived": rr["survived"],
                            "mismatch": rr["mismatch"],
                            "error": rr.get("error")})
        out["engine_ok"] = False
        if fallback:
            out["replan"] = self.solver_replan(deck, hand)
        return out
