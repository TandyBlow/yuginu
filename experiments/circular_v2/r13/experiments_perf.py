"""Performance, comparison and small exhaustive-completeness measurements."""
import time

from .common import Ctx, read_json, write_json, OUT, rss_mb
from .exp_util import base_cfg, solvec, verify_brief, plan_brief, SEED, \
    WITCH
from .planner import Solver
from .cegar import cegar_discover
from . import util_lists as U


def _brief_plan(plan):
    b = plan_brief(plan)
    return {"hand": [h["card"] for h in b["hand"]],
            "effect": b["target_effect"],
            "steps": len(b["schedule"]),
            "chain": len(b["chain"]),
            "variables": len(b["variables"] or {})}


def _verify_all(plans):
    out = []
    for p in plans:
        v = verify_brief(p, replay=False)
        out.append({"plan": _brief_plan(p), "verified_level":
                    v["verified_level"], "failure_reason":
                    v["failure_reason"], "levels": v["levels"]})
    return out


def variant_runs(ctx):
    rows = {}
    # full object-binding planner (no CEGAR rules)
    cfg = base_cfg("D")
    plans, st = solvec(ctx, WITCH, cfg, effect_id="e3", max_plans=6)
    rows["r13_full_object_binding"] = {
        "cfg": "D (both empty, max_hand 5, max_turns 3, seed 7)",
        "stats": st, "plans_found": len(plans),
        "verifications": _verify_all(plans)}
    # no time constraints
    cfg_nt = base_cfg("D", ignore_time_constraints=True)
    plans_nt, st_nt = solvec(ctx, WITCH, cfg_nt, effect_id="e3",
                             max_plans=6)
    rows["r13_no_time_constraints"] = {
        "cfg": "D + ignore_time_constraints=True", "stats": st_nt,
        "plans_found": len(plans_nt),
        "all_target_activation_turns": sorted(set(
            s["turn"] for p in plans_nt for s in p["schedule"]
            if s.get("card") == WITCH and s.get("op") == "activate_card")),
        "verifications": _verify_all(plans_nt)}
    # no CEGAR (top plan fails) vs CEGAR loop
    t0 = time.perf_counter()
    cg = cegar_discover(ctx, WITCH, base_cfg("D"), effect_id="e3",
                        max_iter=4, max_plans=2, verify_replay=True)
    cegar_wall = round(time.perf_counter() - t0, 3)
    all_stats = [x.get("stats") for x in cg["log"]]
    rows["r13_cegar"] = {
        "cfg": "D + CEGAR loop", "iterations": len(cg["log"]),
        "rules_learned": [{"kind": r["kind"], "card": r["card"],
                           "effect": r["effect"]} for r in cg["rules"]],
        "final_verified": (cg["final"]["verification"]["verified_level"]
                           if cg["final"] else None),
        "wall_sec": cegar_wall,
        "iteration_stats": all_stats,
        "verification_events": [
            [(a["hand"], a["verified_level"], a["failure_reason"])
             for a in x.get("attempts") or ()] for x in cg["log"]]}
    # R12 baseline summary from diagnosis JSON
    try:
        diag = read_json(OUT / "r12_diagnosis.json")
        base = diag.get("baseline_instrumentation", {}).get("summary", {})
        rows["r12_baseline_d3"] = {
            "elapsed_sec": base.get("elapsed_sec"),
            "rss_mb": base.get("rss_mb"),
            "expansions": base.get("expansions"),
            "budget_exhausted": base.get("budget_exhausted"),
            "truncated": base.get("truncated"),
            "routes": 162, "routes_with_key_cards": {
                "79473793": 0, "41420027": 0, "31036355": 0}}
    except Exception as exc:
        rows["r12_baseline_d3"] = {"error": str(exc)}
    return rows


def domain_metrics(ctx):
    s = Solver(ctx, base_cfg("D"))
    act = U.summon_activators(ctx)
    spells = U.simple_spells(ctx)
    cc = ctx.provs("op", "control_change")
    cs = ctx.provs("op", "control_swap")
    ev_entries = {}
    for prof in (s.profile_of(WITCH, "e1"), s.profile_of(WITCH, "e2"),
                 s.profile_of(WITCH, "e3")):
        for item in prof["events"] + prof["events_any"]:
            for ev in item.get("events") or ():
                rows = s.event_entries(ev)
                ev_entries[ev] = {"provider_rows": len(rows),
                                  "distinct_cards": len({
                                      r[0]["card_id"] for r in rows})}
    prod = 1
    for k, v in ev_entries.items():
        prod *= max(1, v["provider_rows"])
    prod *= max(1, len(act) + len(spells)) * max(1, len(cc) + len(cs))
    return {
        "provider_rows_by_event": ev_entries,
        "summon_activators": len(act),
        "simple_spells": len(spells),
        "control_change_rows": len(cc),
        "control_swap_rows": len(cs),
        "naive_option_product_estimate": prod,
        "note": "product before constraint propagation; target event/other "
                "requirements not included",
    }


def completeness_rows(ctx):
    out = {}
    for mh in (1, 2, 3, 4):
        cfg = base_cfg("D", max_hand=mh, max_nodes=3000, time_limit=20.0)
        plans, st = solvec(ctx, WITCH, cfg, effect_id="e3", max_plans=4)
        out["hand_le_%d" % mh] = {
            "plans_found": len(plans),
            "nodes": st["nodes"], "budget_exhausted": st["exhausted"],
            "elapsed_sec": st["elapsed_sec"],
            "search_completed_normally": not st["exhausted"]}
    for nodes in (20, 200, 3000):
        cfg = base_cfg("D", max_hand=4, max_nodes=nodes, time_limit=20.0)
        plans, st = solvec(ctx, WITCH, cfg, effect_id="e3", max_plans=4)
        out["budget_nodes_%d_hand4" % nodes] = {
            "plans_found": len(plans), "nodes": st["nodes"],
            "budget_exhausted": st["exhausted"],
            "elapsed_sec": st["elapsed_sec"]}
    return out


def main():
    ctx = Ctx()
    t0 = time.time()
    _ = solvec(ctx, WITCH, base_cfg("D", max_nodes=150, time_limit=5.0),
               effect_id="e3", max_plans=1)
    t0 = time.time()
    res = {
        "meta": {"seed": SEED, "target_card": WITCH, "rss_mb": rss_mb()},
        "variants": variant_runs(ctx),
        "domains": domain_metrics(ctx),
        "completeness": completeness_rows(ctx),
    }
    res["meta"]["elapsed_sec"] = round(time.time() - t0, 2)
    write_json(OUT / "perf.json", res)
    print("wrote perf.json", res["meta"]["elapsed_sec"])


if __name__ == "__main__":
    main()
