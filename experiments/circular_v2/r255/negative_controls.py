"""Negative controls for R25.5 discovery and verification."""
from collections import Counter
import json

from experiments.circular_v2.r255 import counterfactual as CF
from experiments.circular_v2.r255 import deckbuild as DB, engine_verify as EV
from experiments.circular_v2.r255 import paths as P, planner as PL
from experiments.circular_v2.r255 import semantics as SM, synthesize as SY

FF = 38339996
FIGHTER = 64612053
FOOLISH = 81439173
ONE_FOR_ONE = 2295440


def _find_plan(start, uni, pred=None, opts=None):
    o = {"max_depth": 3, "max_states": 120, "max_plans": 8, "target_cap": 3}
    if opts:
        o.update(opts)
    r = PL.plan_from_start(start, uni, o)
    for p in r.get("plans") or ():
        if pred is None or pred(p):
            return p
    return None


def case_same_attribute_no_demand():
    # FF and Ash Blossom are both FIRE; no supply/demand between them.
    r = PL.plan_from_start([FF], [FF, 14558128], {
        "max_depth": 3, "max_states": 80, "max_plans": 8, "target_cap": 2})
    linked = [p for p in r["plans"]
              if 14558128 in (p.get("cards") or ()) and p.get("deps")]
    return {"case": "same_attribute_no_demand",
            "cards": [FF, 14558128], "attribute": "FIRE",
            "plans_found": len(r["plans"]),
            "plans_using_ash_with_dependency": len(linked),
            "negative_satisfied": not linked}


def case_cost_send_vs_by_effect():
    p = _find_plan([ONE_FOR_ONE], [ONE_FOR_ONE, 36577931],
                   lambda x: any(s.get("costs") for s in x["steps"]))
    trig = [s for s in (p["steps"] if p else ())
            if s.get("card") == 36577931]
    v = SY.verify_plan(p) if p else None
    no_chain = True
    if v and v.get("tactic", {}).get("engine"):
        ev = v["tactic"]["engine"].get("events") or []
        no_chain = not any(e.get("kind") == "chain_activate" and
                           int(e.get("code") or 0) == 36577931 for e in ev)
    return {"case": "cost_send_not_effect_send",
            "tactic_cards": [ONE_FOR_ONE, 36577931],
            "trigger_steps_for_36577931": len(trig),
            "engine_no_chain_activate_36577931": no_chain,
            "level": v and v["level"], "status": v and v["status"],
            "negative_satisfied": bool(p and not trig and no_chain)}


def case_wrong_initial_state_wolf():
    p = _find_plan([ONE_FOR_ONE], [ONE_FOR_ONE, 58996430],
                   lambda x: any(s.get("costs") for s in x["steps"]))
    trig = [s for s in (p["steps"] if p else ())
            if s.get("card") == 58996430]
    return {"case": "wrong_source_zone_wolf",
            "note": "Wolf triggers only when sent from DECK; 一对一 sends from HAND as cost",
            "trigger_steps_for_wolf": len(trig),
            "negative_satisfied": p is not None and not trig}


def case_no_deck_target():
    best = None
    for cand in PL.plan_from_start([FF], [FF, FIGHTER], {
            "max_depth": 3, "max_states": 250, "max_plans": 20,
            "target_cap": 2})["plans"]:
        if len(cand["steps"]) >= 2:
            v = SY.verify_plan(cand)
            if v["ok"]:
                best = (cand, v)
                break
    if not best:
        return {"case": "no_deck_support_target", "negative_satisfied": False,
                "reason": "no verified base tactic"}
    p, v = best
    cf = CF.remove_card_test(v["compile"], FIGHTER,
                             v["compile"]["engine_steps"],
                             v["compile"]["checks"], v["compile"]["opp_env"])
    return {"case": "no_deck_support_target",
            "base_cards": p["cards"], "removed": FIGHTER,
            "counterfactual_fails": cf["counterfactual_fails"],
            "failure": cf.get("failure"),
            "negative_satisfied": bool(cf["counterfactual_fails"])}


def case_hopt_blocks_second_use():
    deck, _ = DB.build_deck({FF: 3, FIGHTER: 1}, {})
    hand = [FF, FF, DB.neutral_fillers()[0], DB.neutral_fillers()[1],
            DB.neutral_fillers()[2]]
    # trim duplicated filler if hand card not in deck: use deck fillers
    main_fill = [c for c in deck["main"] if c in DB.neutral_fillers()][:3]
    hand = [FF, FF] + main_fill
    steps = [
        {"op": "trigger", "card": FF, "effect": "e2", "search": [FIGHTER]},
        {"op": "trigger", "card": FF, "effect": "e2", "search": [FIGHTER]},
    ]
    opp_env = {"opp_actions": [{"op": "activate", "card": 85087012,
                                "effect": "e1"}],
               "opp_mzone": [{"code": 85087012, "position": 1,
                              "sequence": 0}],
               "opp_hand": [], "opp_deck": DB.build_deck({89631139: 3}, {})[0][
                   "main"]}
    res = EV.replay(deck, hand, steps,
                    opp_actions=opp_env["opp_actions"],
                    opp_mzone=opp_env["opp_mzone"],
                    opp_deck=opp_env["opp_deck"], seed=7, label="neg_hopt")
    ck = EV.check_outcome(res, [
        {"id": "act1", "kind": "chain_activated", "cid": FF},
        {"id": "act2", "kind": "chain_activated", "cid": FF}])
    return {"case": "hopt_blocks_second_use",
            "engine_ok": res["ok"],
            "unclosed_steps": res["unclosed_steps"],
            "mismatch": (res.get("mismatch") or {}).get("reason"),
            "second_chain_check": ck.get("act2"),
            "negative_satisfied": ck.get("act2") is False}


def case_no_independent_combo():
    p = _find_plan([FOOLISH], [FOOLISH, 4939890])
    deps = (p or {}).get("deps") or []
    return {"case": "single_chain_requires_dependency",
            "plan_cards": p and p.get("cards"),
            "plan_deps": deps,
            "note": "two-card tactic only counted when dependency/support chain exists",
            "negative_satisfied": bool(p and deps)}


def run_all_negatives():
    out = []
    for fn in (case_same_attribute_no_demand,
               case_cost_send_vs_by_effect,
               case_wrong_initial_state_wolf,
               case_no_deck_target,
               case_hopt_blocks_second_use,
               case_no_independent_combo):
        try:
            out.append(fn())
        except Exception as exc:
            out.append({"case": fn.__name__, "error": type(exc).__name__ +
                        ":" + str(exc), "negative_satisfied": False})
    return {"schema": "r255_negative_controls_v1",
            "cases": out,
            "n_satisfied": sum(1 for x in out if x.get("negative_satisfied")),
            "n_total": len(out)}
