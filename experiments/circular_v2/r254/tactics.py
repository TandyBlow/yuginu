"""Generic tactic derivation: backward solve over every extra-deck Xyz target."""
import time
from collections import Counter

from experiments.circular_v2.r251 import procedures as PRC
from experiments.circular_v2.r252 import backward as B, verify as V
from experiments.circular_v2.r252 import backward_setup as BS
from experiments.circular_v2.r252 import backward_setup
from experiments.circular_v2.r253 import compile as CP, discover as D, tactic as T
from . import paths as P, profile as PR


def xyz_targets(deck):
    out = []
    for t in sorted(set(int(c) for c in deck.get("extra") or ())):
        spec = PRC.procedure(t) or {}
        if spec.get("kind") == "xyz":
            out.append(t)
    return out


def _outputs_for(cards):
    realized, conditional = set(), set()
    for c in cards:
        pr = PR.profile(c)
        realized.update(pr["outputs"]["realized"])
        conditional.update(pr["outputs"]["conditional"])
    return {"realized": sorted(realized), "conditional": sorted(conditional)}


def _external_inputs(cards):
    out = []
    for c in cards:
        for n in PR.profile(c).get("needs") or ():
            if n["kind"] in ("reveal", "pay_cost", "require", "target",
                             "require_target", "consume"):
                out.append({"cid": c, "eid": n["eid"], "kind": n["kind"],
                            "owner": n["owner"], "zones": n["zones"],
                            "attrs": _attrs(n["filter"]),
                            "min_count": n["min_count"],
                            "condition": n["condition"]})
    return out


def _attrs(flt):
    from .profile_rules import attr_names
    return attr_names(flt)


def _conditions(cards):
    out = set()
    for c in cards:
        for e in PR.profile(c).get("effects") or ():
            out.update(e.get("conditions") or ())
    return sorted(out)


def _locks_of_cards(cards):
    from experiments.circular_v2.r253 import filters as FL
    out = []
    for c in cards:
        for lk in FL.extra_locks(c):
            out.append(dict(lk, card=c))
    return out


def tactic_from_solution(sol, tac, goal, deck):
    hand_req = {int(k): int(v) for k, v in (sol.get("hand_req") or {}).items()}
    target = int(goal["target"])
    used = set(hand_req) | {target}
    slots = list(tac.get("H") or ()) + list(tac.get("D") or ()) + \
        list(tac.get("E") or ())
    for ent in slots:
        if ent.get("source_cid") is not None:
            used.add(int(ent["source_cid"]))
    used = sorted(used)
    rec = {
        "goal": dict(goal), "hand_req": hand_req,
        "extra_req": [target], "cards": used, "steps": sol.get("steps") or [],
        "outputs": _outputs_for(used),
        "external_inputs": _external_inputs(used),
        "conditions": _conditions(used), "locks": (tac.get("R") or {}).get(
            "locks") or [],
        "assumptions": (tac.get("R") or {}).get("assumptions") or [],
        "source": "r252_backward_solver+r253_compile",
        "status": "compiled_solver_candidate",
        "tactic_id": tac.get("id"), "plan_hash": sol.get("plan_hash"),
        "metrics": sol.get("metrics") or {},
    }
    return rec, tac


def _sol_hand(rec, deck_c):
    hand = []
    for cid, n in (rec.get("hand_req") or {}).items():
        hand.extend([int(cid)] * int(n))
    for c, n in sorted(deck_c.items()):
        while len(hand) < 5 and hand.count(int(c)) < int(n):
            hand.append(int(c))
    return hand if len(hand) >= 2 else None


def verify_generic(rec, tac, deck):
    deck_c = Counter(int(c) for c in deck["main"])
    extra_c = Counter(int(c) for c in deck["extra"])
    hand = _sol_hand(rec, deck_c)
    feat = T.feasible(tac, deck_c, hand, extra=extra_c) if hand else None
    if feat is None or feat.get("status") != T.SATISFIED:
        hand = D._witness_hand(tac, deck_c, [c for c in sorted(deck_c)])
        feat = T.feasible(tac, deck_c, hand, extra=extra_c) if hand else None
    if hand is None:
        rec["status"] = "witness_hand_missing"
        return rec
    if feat.get("status") != T.SATISFIED:
        rec["status"] = "model_infeasible:" + str(feat.get("status"))
        rec["feasible_reasons"] = feat.get("reasons")
        return rec
    plan = T.bind_plan(tac, feat["assignment"])
    plan["plan_hash"] = BS._plan_hash(plan["steps"])
    t0 = time.time()
    vr = V.verify_plan(deck, plan, hand=hand, probe=False, seed=7)
    ok = bool(vr["ok"] and vr["g1_legal_xyz"] and vr["g2_material_condition"])
    rec["engine"] = {
        "ok": ok, "witness_hand": hand, "plan_steps": plan["steps"],
        "g1": vr["g1_legal_xyz"], "g2": vr["g2_material_condition"],
        "mismatch": vr["mismatch"], "warnings": vr["warnings"],
        "probe": vr.get("probe") if not vr.get("probe") is None else None,
    }
    rec["status"] = "engine_verified" if ok else "engine_unverified"
    rec["meta_verify_sec"] = round(time.time() - t0, 2)
    return rec


def solve_target(deck, target, max_hand=2, budget=20000, max_solutions=6,
                 goal_level="G2", verify=False):
    goal = {"target": int(target), "goal_level": goal_level}
    t0 = time.time()
    res = B.solve(deck, goal, max_hand=max_hand, budget=budget,
                  max_solutions=max_solutions)
    solve_sec = round(time.time() - t0, 2)
    sols = res.get("solutions") or []
    tactics, errs = CP.compile_solutions(sols, goal)
    recs = []
    for tac in tactics:
        sol = _match_sol(tac, sols)
        if sol is None:
            continue
        rec, tac2 = tactic_from_solution(sol, tac, goal, deck)
        rec["solve_sec"] = solve_sec
        rec = verify_generic(rec, tac2, deck) if verify else rec
        recs.append(rec)
    return {
        "target": int(target), "goal": goal, "name": P.name(int(target)),
        "solver_ok": bool(res.get("ok")), "n_solutions": len(sols),
        "n_compiled": len(recs), "compile_errors": errs[:4],
        "stats": res.get("stats"), "failures": res.get("failures"),
        "tactics": recs, "solve_sec": solve_sec,
    }


def _match_sol(tac, sols):
    ph = (tac.get("meta") or {}).get("source_plan_hash")
    for s in sols:
        if s.get("plan_hash") == ph:
            return s
    return sols[0] if sols else None


def auto_solve_deck(deck, targets=None, max_hand=2, budget=20000,
                    max_solutions=6, verify=False):
    targets = targets if targets is not None else xyz_targets(deck)
    t0 = time.time()
    results = [solve_target(deck, t, max_hand=max_hand, budget=budget,
                            max_solutions=max_solutions, verify=verify)
               for t in targets]
    verified = sum(1 for r in results for x in r["tactics"]
                   if x["status"] == "engine_verified")
    compiled = sum(r["n_compiled"] for r in results)
    return {
        "targets": targets, "results": results,
        "stats": {"targets": len(targets), "compiled_tactics": compiled,
                  "verified_tactics": verified,
                  "sec": round(time.time() - t0, 2)},
    }
