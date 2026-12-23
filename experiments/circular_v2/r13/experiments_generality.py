"""Generality sweep over target cards from the V2 relation index."""
import time

from .common import Ctx, card_meta, write_json, OUT
from .exp_util import base_cfg, solvec, plan_brief, verify_brief, SEED
from . import schema

TARGETS = [
    (36458063, "known_r12_target"),
    (78700060, "known_r12_card"),
    (79473793, "known_r12_card"),
    (47297616, "known_r12_card"),
    (41420027, "known_r12_card"),
    (31036355, "known_r12_card"),
    (14087893, "known_r12_card"),
    (12580477, "known_r12_card"),
    (29762407, "known_r12_card"),
    (36521307, "regression_zhanji_yuanwu"),
    (87804365, "regression_chaojieceng"),
    (13597785, "regression_yaosheng_luxina"),
    (2511, "held_out"),
    (96540, "held_out"),
    (1804528, "held_out"),
    (96012004, "held_out"),
    (44818, "held_out"),
    (365213, "held_out"),
    (5861892, "held_out"),
    (17330916, "held_out"),
]


def card_profiles(ctx, cid):
    card = ctx.card(cid) or {}
    out = []
    for e in card.get("effects") or ():
        p = schema.profile(ctx, cid, e.get("effect_id"))
        if not p:
            continue
        out.append({
            "effect": e.get("effect_id"), "kind": p["kind"],
            "card_type": p["card_type"], "active": p["active"],
            "mandatory": p["mandatory"],
            "events": len([x for x in p["events"] + p["events_any"]
                           if x.get("events")]),
            "targets": len(p["targets"]), "exists": len(p["exists"]),
            "costs": len(p["costs"]), "other_reqs": len(p["other_reqs"]),
            "ops": len(p["provisions"]["ops"]),
            "caps": [c.get("name") for c in p["provisions"]["caps"]],
            "events_out": [e2.get("event")
                           for e2 in p["provisions"]["events"]],
        })
    return out


def run_card(ctx, cid, tag, cfg):
    t0 = time.perf_counter()
    profs = card_profiles(ctx, cid)
    active_ev = [p for p in profs
                 if p["active"] and p["card_type"] != "pendulum"
                 and p["events"] > 0]
    row = {"card": cid, "name": card_meta(cid).get("name"),
           "type_bits": card_meta(cid).get("type"),
           "tag": tag, "profiles": profs,
           "active_event_profiles": [p["effect"] for p in active_ev]}
    if not active_ev:
        row["outcome"] = "no_active_effect_with_event"
        row["elapsed_sec"] = round(time.perf_counter() - t0, 3)
        return row
    plans, stats = solvec(ctx, cid, cfg, max_plans=3)
    row["stats"] = stats
    row["plans_found"] = len(plans)
    row["plans"] = []
    for pl in plans[:2]:
        brief = plan_brief(pl)
        v = verify_brief(pl, replay=False)
        row["plans"].append({"effect": pl.get("target_effect"),
                             "hand": [h["card"] for h in brief["hand"]],
                             "steps": [(s["op"], s["card"], s["effect"])
                                       for s in brief["schedule"]],
                             "verified_level": v["verified_level"],
                             "failure_reason": v["failure_reason"],
                             "levels": v["levels"],
                             "resource_check": v["resource_check"]})
    if not plans:
        row["outcome"] = ("budget_exhausted_no_plan"
                          if stats.get("exhausted") else "search_complete_no_plan")
    else:
        best = max(row["plans"], key=lambda x: x["verified_level"])
        row["outcome"] = "plan_found_engine_" + best["verified_level"]
        row["best_level"] = best["verified_level"]
    row["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    return row


def main():
    ctx = Ctx()
    cfg = base_cfg("D", max_nodes=700, time_limit=8.0, max_plans=3,
                   max_providers=40, max_targeting=10)
    cfg_public = {k: (sorted(v) if isinstance(v, set) else v)
                  for k, v in cfg.items() if k != "cegar_rules"}
    rows = []
    t0 = time.time()
    for cid, tag in TARGETS:
        row = run_card(ctx, cid, tag, cfg)
        rows.append(row)
        print(cid, row["name"], row["outcome"],
              "t=%.2f" % row["elapsed_sec"], flush=True)
    summary = {
        "targets": len(rows),
        "with_active_event_profiles": sum(
            1 for r in rows if r.get("active_event_profiles")),
        "plans_found_cards": sum(1 for r in rows if r.get("plans_found")),
        "engine_L5_plus_cards": sum(
            1 for r in rows if (r.get("best_level") or "").startswith(
                ("L5", "L6"))),
        "elapsed_sec": round(time.time() - t0, 2),
    }
    out = {"meta": {"seed": SEED, "cfg": cfg_public,
                    "targets_list": [c for c, _ in TARGETS]},
           "summary": summary, "rows": rows}
    write_json(OUT / "generality.json", out)
    print("summary", summary)


if __name__ == "__main__":
    main()
