"""Resource accounting and counterfactual engine experiments for R13."""
import copy

from .common import Ctx, write_json, OUT, card_name
from .exp_util import (WITCH, base_cfg, solvec, plan_brief, verify_brief)
from .engine_verify import verify_plan
from .cegar import cegar_discover


def _strip_witch(plan, remove_card=False):
    p = copy.deepcopy(plan)
    def keep(s):
        if s.get("card") != WITCH:
            return True
        if (s.get("prov") or {}).get("rule") == "v2:activate":
            return False
        if remove_card and s.get("op") == "set_trap":
            return False
        return True
    p["steps"] = [s for s in p["steps"] if keep(s)]
    p["schedule"] = [s for s in p["schedule"] if keep(s)]
    p["chain"] = [c for c in p.get("chain") or () if c.get("card") != WITCH]
    if remove_card:
        for key in ("hand", "hand_ids"):
            if key in p["initial"]:
                if key == "hand":
                    p["initial"][key] = [h for h in p["initial"][key]
                                         if h.get("card") != WITCH]
                else:
                    p["initial"][key] = [c for c in p["initial"][key]
                                         if c != WITCH]
    return p


def ledger(spec, rec):
    fin = rec.get("final") or {}
    z = fin.get("zones") or {}
    ev = rec.get("events_full") or rec.get("events") or []
    moves = []
    for e in ev:
        if e.get("kind") == "move":
            fr, to = e.get("from") or {}, e.get("to") or {}
            moves.append({"code": e.get("code"),
                          "from": [fr.get("player"), fr.get("location")],
                          "to": [to.get("player"), to.get("location")]})
    acts = [e for e in ev if e.get("kind") == "chain_activate"]
    witch_i = next((i for i, e in enumerate(ev)
                    if e.get("kind") == "chain_activate" and
                    e.get("code") == WITCH), None)
    after = ev[witch_i + 1:] if witch_i is not None else []
    destroyed_opp = [{"code": e.get("code"), "from_loc":
                      (e.get("from") or {}).get("location")}
                     for e in after if e.get("kind") == "move" and
                     (e.get("from") or {}).get("player") == 1 and
                     (e.get("to") or {}).get("location") in (16, 32)]
    final_counts = {side: {loc: len(z.get(side, {}).get(loc) or ())
                           for loc in ("hand", "mzone", "szone", "grave",
                                       "removed")} for side in ("0", "1")}
    return {
        "initial_hand": spec.get("hand"), "initial_hand_names":
            [card_name(c) for c in spec.get("hand") or ()],
        "initial_field": {"our_mzone": [x.get("code") for x in
                                        spec.get("mzone") or ()],
                          "our_szone": [x.get("code") for x in
                                        spec.get("szone") or ()],
                          "opp_mzone": [x.get("code") for x in
                                        spec.get("opp_mzone") or ()],
                          "opp_szone": [x.get("code") for x in
                                        spec.get("opp_szone") or ()]},
        "initial_opp_hand_count": len(spec.get("opp_hand") or ()),
        "final_counts": final_counts, "lp": fin.get("lp"),
        "chain_activates": [{"code": e.get("code"),
                             "controller": e.get("controller")} for e in acts],
        "witch_attributed_opp_destroyed": {
            "count": len(destroyed_opp),
            "cards": destroyed_opp,
            "note": "moves from opponent hand/field to grave/removed "
                    "occurring after target card chain_activate"},
        "moves_count": len(moves),
    }


def _run(plan, replay=False, keep=True, **kw):
    res = verify_plan(plan, replay=replay, keep_record=keep, **kw)
    v = res["verification"]
    out = {"verified_level": v["verified_level"], "levels": v["levels"],
           "failure_reason": v["failure_reason"],
           "target_activated": v["target_activated"],
           "init_counts": v["init_counts"], "final_counts": v["final_counts"],
           "lp": v["lp"], "event_kinds": v["event_kinds"]}
    if keep and "record" in res:
        out["ledger"] = ledger(res["record"].get("spec") or {}, res["record"])
        out["policy"] = res["record"].get("policy")
        out["actions"] = res["record"].get("actions")
        out["events"] = res["record"].get("events_full")
    return out


def run_counterfactual(ctx):
    out = {"meta": {"target_card": WITCH, "seed": 7}}
    cfg_d = base_cfg("D")
    plans, st = solvec(ctx, WITCH, cfg_d, effect_id="e3", max_plans=6)
    chosen = next(p for p in plans if 423585 in p["initial"]["hand_ids"])
    out["A_full_route"] = _run(chosen, replay=True, keep=True)
    out["A_full_route"]["plan"] = plan_brief(chosen)

    p_b = _strip_witch(chosen, remove_card=False)
    out["B_same_initial_no_witch_activation"] = _run(
        p_b, replay=False, keep=True)
    out["B_note"] = ("same initial hand/state; W is set but its activation "
                     "is skipped at the chain prompt")

    p_c = _strip_witch(chosen, remove_card=True)
    out["C_without_witch_card_alternative_line"] = _run(
        p_c, replay=False, keep=True)
    out["C_note"] = ("same field, hand without W; the remaining 3-card line "
                     "still negates own summon but destroys 0 opponent cards")

    # D: remove a component and re-plan
    cfg_dr = base_cfg("D", forbidden_cards={7672244}, max_nodes=1500,
                      time_limit=15.0)
    ps_dr, st_dr = solvec(ctx, WITCH, cfg_dr, effect_id="e3",
                          max_plans=4)
    d_row = {"forbidden": [7672244], "stats": st_dr,
             "plans_found": len(ps_dr), "plans": []}
    for p in ps_dr[:3]:
        d_row["plans"].append({
            "hand": [h["card"] for h in p["initial"]["hand"]],
            "explanation_zh": p.get("explanation_zh"),
            "verify": verify_brief(p, replay=False)})
    cg_dr = cegar_discover(ctx, WITCH, cfg_dr, effect_id="e3", max_iter=3,
                           max_plans=2, verify_replay=True)
    d_row["cegar"] = {"final": bool(cg_dr["final"]), "rules": cg_dr["rules"],
                      "log": cg_dr["log"]}
    out["D_remove_component_replan"] = d_row

    # E: substitute a component automatically (remove activator / negator)
    e_row = {}
    for name, forbidden in (("remove_activator_423585", {423585}),
                            ("remove_negator_78700060", {78700060})):
        cfg = base_cfg("D", forbidden_cards=forbidden, max_nodes=1500,
                       time_limit=15.0)
        ps, st = solvec(ctx, WITCH, cfg, effect_id="e3", max_plans=4)
        row = {"forbidden": sorted(forbidden), "stats": st,
               "plans_found": len(ps), "verified": []}
        for p in ps[:3]:
            v = verify_brief(p, replay=True)
            row["verified"].append({
                "hand": [h["card"] for h in p["initial"]["hand"]],
                "verified_level": v["verified_level"],
                "failure_reason": v["failure_reason"],
                "resource_check": v["resource_check"]})
        e_row[name] = row
    out["E_substitute_component"] = e_row
    return out


def main():
    ctx = Ctx()
    res = run_counterfactual(ctx)
    write_json(OUT / "counterfactual.json", res)
    print("wrote counterfactual.json")


if __name__ == "__main__":
    main()
