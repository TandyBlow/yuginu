"""P14: run frozen formal discovery + generic improvement on other themes."""
import time

from experiments.circular_v2.r25101 import dependency as DEP
from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_opt as RO
from experiments.circular_v2.r25101 import route_model as RM
from experiments.circular_v2.r25101 import verify as VF

TARGETS = [
    (36521307, "斩机圆武", "resolved_by_name"),
    (87804365, "斩机超阶乘", "closest_db_match_to_超阶乘至拉普拉斯"),
    (13597785, "耀圣之花诗 卢西娜", "closest_db_match_to_耀圣小红"),
    (81439173, "愚蠢的埋葬", "resolved_by_name"),
    (37617348, "救援ACE队 消防栓", "starter_choice_for_救援ACE"),
    (9396662, "冰结界的镜魔师", "resolved_by_name"),
    (36458063, "魔女的一击", "resolved_by_name"),
]


def _summ(r):
    rv = r.get("resource_vector") or RM.route_resources(r)
    return {"route_id": r.get("route_id"), "route_class": r.get("route_class"),
            "depth": r.get("depth"), "opening_slots": rv.get("opening_slots"),
            "normal_used": rv.get("normal_used"),
            "final_zones": r.get("final_zones"),
            "steps": r.get("steps")}


def run(pool, time_limit=15.0, max_expansions=200, max_depth=7,
        max_candidates=120, verify=True):
    FP.patch_formal()
    out = {"targets": [], "note": "frozen formal algorithm/options; no "
           "replacement answers supplied"}
    for cid, name, note in TARGETS:
        t0 = time.time()
        row = {"cid": cid, "name": name, "resolve_note": note}
        try:
            res = FS.run_formal(
                pool, cid, opts=FP.formal_opts(), max_depth=max_depth,
                max_expansions=max_expansions, frontier_cap=150,
                per_branch_cap=10, time_limit=time_limit,
                routes_per_branch=2, experiment="generalize_%d" % cid)
            routes = sorted(res["routes"], key=lambda r: (
                RM.route_resources(r).get("opening_slots", 99),
                RM.route_resources(r).get("normal_used", True),
                r.get("route_id")))
            row.update({
                "search_status": res["status"],
                "stats": {k: res["stats"].get(k) for k in
                          ("expanded", "visited", "stop_reason", "seconds")},
                "n_routes": len(routes),
                "top_routes": [_summ(r) for r in routes[:3]],
            })
            if routes:
                plan = DEP.replacement_plan(pool, routes[0])
                row["replacement_plan"] = {
                    k: plan.get(k) for k in ("ok", "entity", "search_step",
                                             "roles", "reason")}
                if not plan.get("ok"):
                    row["optimize"] = {"status": FK.UNSUPPORTED,
                                       "reason": plan.get("reason")}
                else:
                    cands = RO.candidate_cids(pool, plan["search_filter"])
                    row["candidate_count"] = len(cands)
                    if len(cands) > max_candidates:
                        row["optimize"] = {
                            "status": FK.BUDGET_EXHAUSTED,
                            "reason": "candidate_filter_too_large_for_this_round",
                            "n_candidates": len(cands)}
                    else:
                        opt = RO.optimize_route(
                            pool, routes[0], do_verify=True,
                            max_verify=5)
                        row["optimize"] = {
                            "status": opt["status"],
                            "candidate_count": opt.get("candidate_count"),
                            "route_successes": opt.get("n_route_successes"),
                            "seconds": opt.get("seconds"),
                            "experiments": {
                                e: {"verified": opt["experiments"][e]
                                    ["verified_count"],
                                    "rejected": opt["experiments"][e]
                                    ["engine_rejected_count"]}
                                for e in opt["experiments"]},
                        }
                if verify:
                    try:
                        v = VF.verify_route(pool, routes[0])
                        row["engine_verify_top"] = {
                            "status": v["status"],
                            "ok": bool(v["engine_verify"].get("ok")),
                            "failure": VF._failure(v["engine_verify"])}
                    except Exception as exc:
                        row["engine_verify_top"] = {"status": FK.UNSUPPORTED,
                                                    "error": repr(exc)}
            else:
                row["optimize"] = {"status": FK.NOT_ATTEMPTED,
                                   "reason": "no_route_found"}
        except Exception as exc:
            row["error"] = repr(exc)
        row["seconds"] = round(time.time() - t0, 2)
        out["targets"].append(row)
        print(" %s(%d): routes=%d status=%s opt=%s sec=%.1f" % (
            name, cid, row.get("n_routes", -1),
            row.get("search_status"), (row.get("optimize") or {}).get(
                "status"), row["seconds"]), flush=True)
    return out


def main(argv=None):
    P.utf8_stdio()
    P.ensure()
    from experiments.circular_v2.r2510 import pool as PL
    pool = PL.load_pool("all")
    res = run(pool)
    P.write_json("generalization_r25101.json", res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
