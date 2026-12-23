"""Sensitivity of the D-group discovery to opponent initial hand size."""
from .common import Ctx, write_json, OUT
from .exp_util import base_cfg, solvec, SEED, WITCH


def main():
    ctx = Ctx()
    rows = {}
    for oh in (0, 1, 2, 3, 5):
        cfg = base_cfg("D", opp_hand=oh, max_nodes=2500, time_limit=15.0)
        plans, st = solvec(ctx, WITCH, cfg, effect_id="e3", max_plans=4)
        rows["opp_hand_%d" % oh] = {
            "plans_found": len(plans),
            "nodes": st["nodes"], "budget_exhausted": st["exhausted"],
            "elapsed_sec": st["elapsed_sec"],
            "assumptions": sorted({a for p in plans for a in p["assumptions"]}),
        }
    write_json(OUT / "opp_hand_sensitivity.json",
               {"meta": {"seed": SEED, "target_card": WITCH,
                         "effect": "e3"}, "rows": rows})
    print("wrote opp_hand_sensitivity.json")


if __name__ == "__main__":
    main()
