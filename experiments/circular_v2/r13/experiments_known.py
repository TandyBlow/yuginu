"""Check whether the generic R13 solver rediscovers R12 known-event routes."""
from .common import Ctx, write_json, OUT, card_name
from .exp_util import base_cfg, solvec, verify_brief, SEED, WITCH
from .cegar import cegar_discover


def run(ctx):
    cfg = base_cfg("B", max_nodes=5000, time_limit=25.0, max_hand=2,
                   max_providers=40)
    plans, st = solvec(ctx, WITCH, cfg, effect_id="e1", max_plans=80)
    provs, plans_41420027 = {}, []
    for p in plans:
        cards = [s.get("card") for s in p["schedule"]]
        for c in cards:
            if c not in (WITCH, None):
                provs[c] = provs.get(c, 0) + 1
        if 41420027 in cards:
            plans_41420027.append(p)
    out = {
        "meta": {"seed": SEED, "target_card": WITCH,
                 "cfg": {k: (sorted(v) if isinstance(v, set) else v)
                         for k, v in cfg.items() if k != "cegar_rules"}},
        "plans_found": len(plans), "stats": st,
        "provider_card_histogram": provs,
        "known_shenzhi_plans": len(plans_41420027),
    }
    if plans_41420027:
        p = plans_41420027[0]
        v = verify_brief(p, replay=True)
        out["shenzhi_plan"] = {
            "hand": [h["card"] for h in p["initial"]["hand"]],
            "hand_names": [card_name(h["card"]) for h in p["initial"]["hand"]],
            "our_szone": [x["card"] for x in p["initial"]["our_szone"]],
            "opp_szone": [x["card"] for x in p["initial"]["opp_szone"]],
            "effect": p["target_effect"],
            "explanation_zh": p["explanation_zh"],
            "verification": v,
        }
    # CEGAR on the D route to record darklord case and rule scoping
    cfg_dl = base_cfg("D", max_hand=2, max_nodes=2500, time_limit=15.0,
                      max_plans=2,
                      seed_given=[{"side": "opp", "zone": "MZONE",
                                   "card": 47297616, "faceup": True}])
    cg = cegar_discover(ctx, WITCH, cfg_dl, effect_id="e3", max_iter=4,
                        max_plans=2, verify_replay=False)
    out["cegar_darklord_counterexample"] = {
        "rules": cg["rules"], "final": bool(cg["final"]),
        "log": cg["log"]}
    return out


def main():
    ctx = Ctx()
    res = run(ctx)
    write_json(OUT / "known_rediscovery.json", res)
    print("wrote known_rediscovery.json; shenzhi plans:",
          res.get("known_shenzhi_plans"),
          "cegar darklord rules:", len(
              res["cegar_darklord_counterexample"]["rules"]))


if __name__ == "__main__":
    main()
