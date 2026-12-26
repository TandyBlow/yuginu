"""P10: same cold-start formal solver across pools A-F."""
import json
import time

from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_model as RO
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r2510 import pool as PL
from experiments.circular_v2.r2510 import semantics as SM

TARGET = 98567237


def _setcodes(cid, pool=None):
    if pool is not None:
        return set(pool.feat(cid).get("setcodes") or ())
    return set(SM.brief(cid).get("setcodes") or ())


def _all_cards(pool):
    return list(pool.main), list(pool.extra)


def _r2510_components():
    path = P.R2510_OUT / "freeze.json"
    if not path.exists():
        return [], []
    doc = json.loads(path.read_text(encoding="utf-8"))
    comps, routes = set(), []
    for r in doc.get("verified_routes") or ():
        routes.append(r.get("route_id"))
        for c in r.get("components") or ():
            comps.add(int(c))
    return sorted(comps), routes


def build_pools(pool):
    main, extra = _all_cards(pool)
    sc = {c: _setcodes(c, pool) for c in main + extra}
    arche = {c for c in main + extra if 432 in sc.get(c, set())}
    lf = {c for c in main + extra if pool.feat(c)["race"] == 8 and
          pool.feat(c)["attr"] == 16}
    comps, _routes = _r2510_components()
    ext = [c for c in comps if 432 not in sc.get(c, set()) and c != TARGET]
    search_targets, _flt = _legal_searches(pool)
    pools = {}
    def mk(name, keep_main, keep_extra):
        return PL.Pool(name, sorted(set(keep_main)), sorted(set(keep_extra)),
                       actions=pool._actions, source="r25101 subset: " + name)
    pools["A_full"] = pool
    pools["B_target_same_archetype"] = mk(
        "B", [TARGET] + [c for c in main if 432 in sc.get(c, set())],
        [c for c in extra if 432 in sc.get(c, set())])
    pools["C_target_all_light_fiend"] = mk(
        "C", [TARGET] + [c for c in main if c in lf],
        [c for c in extra if c in lf])
    pools["D_no_same_archetype_except_target"] = mk(
        "D", [c for c in main if c == TARGET or c not in arche],
        [c for c in extra if c not in arche])
    pools["E_no_r2510_external"] = mk(
        "E", [c for c in main if c not in extr_set(ext)],
        [c for c in extra if c not in extr_set(ext)])
    pools["F_no_entry_and_search_alt"] = mk(
        "F", [c for c in main if c not in set(comps) | set(search_targets)],
        [c for c in extra if c not in set(comps) | set(search_targets)])
    pools["F_no_entry_and_search_alt"].main = [
        c for c in pools["F_no_entry_and_search_alt"].main if c != TARGET]
    pools["F_no_entry_and_search_alt"].main_set = set(
        pools["F_no_entry_and_search_alt"].main)
    pools["F_no_entry_and_search_alt"].cids = (
        pools["F_no_entry_and_search_alt"].main +
        pools["F_no_entry_and_search_alt"].extra)
    return pools, {"r2510_components": comps, "r2510_external": ext,
                   "search_targets": search_targets}


def extr_set(xs):
    return set(int(x) for x in xs)


def _legal_searches(pool):
    act = next((a for a in pool.actions(TARGET) if a.get("eid") == "e1"),
               {})
    flt = {}
    for m in act.get("moves") or ():
        if m.get("op") == "search":
            flt = m.get("filter") or {}
    return sorted({int(c) for c in pool.query(flt, zone="DECK")}), flt


def _summ_route(r):
    rv = r.get("resource_vector") or RO.route_resources(r)
    return {"route_id": r.get("route_id"), "route_class": r.get("route_class"),
            "depth": r.get("depth"), "opening_slots": rv.get("opening_slots"),
            "normal_used": rv.get("normal_used"),
            "final_zones": r.get("final_zones"),
            "capabilities": r.get("capability_predicates")}


def run(pool=None, time_limit=15.0, max_expansions=250, max_depth=8,
        verify_top=2):
    FP.patch_formal()
    pool = pool or PL.load_pool("all")
    pools, meta = build_pools(pool)
    out = {"target": TARGET, "meta": {
        "r2510_components": meta["r2510_components"],
        "r2510_external": meta["r2510_external"],
        "search_targets_count": len(meta["search_targets"])},
        "pools": {}}
    for name in ("A_full", "B_target_same_archetype",
                 "C_target_all_light_fiend",
                 "D_no_same_archetype_except_target",
                 "E_no_r2510_external", "F_no_entry_and_search_alt"):
        pl = pools[name]
        t0 = time.time()
        res = FS.run_formal(
            pl, TARGET, opts=FP.formal_opts(), max_depth=max_depth,
            max_expansions=max_expansions, frontier_cap=180,
            per_branch_cap=15, time_limit=time_limit,
            routes_per_branch=2, experiment="pool_compare")
        routes = sorted(res["routes"], key=lambda r: (
            RO.route_resources(r).get("opening_slots", 99),
            RO.route_resources(r).get("normal_used", True),
            r.get("route_id")))
        top = routes[:6]
        verified = []
        for r in top[:verify_top]:
            try:
                v = VF.verify_route(pl, r)
                verified.append({"route_id": r["route_id"],
                                 "status": v["status"],
                                 "ok": bool(v["engine_verify"].get("ok")),
                                 "failure": VF._failure(v["engine_verify"])})
            except Exception as exc:
                verified.append({"route_id": r["route_id"],
                                 "status": FK.ENGINE_REJECTED,
                                 "error": repr(exc)})
        out["pools"][name] = {
            "pool_size": {"main": len(pl.main), "extra": len(pl.extra)},
            "stats": {k: res["stats"].get(k) for k in
                      ("expanded", "visited", "stop_reason", "seconds",
                       "dedup_merges", "dominated_prunes")},
            "status": res["status"], "n_routes": res["n_routes"],
            "first_layer_branches": len(res["first_layer"]),
            "first_layer_search_targets": len({
                x["search"][0] for x in res["first_layer"] if x.get("search")}),
            "route_classes": sorted({r.get("route_class") for r in routes}),
            "top_routes": [_summ_route(r) for r in top],
            "verified": verified,
            "seconds": round(time.time() - t0, 2),
            "note": "cold start formal solver, no preset end board",
        }
    return out


def main(argv=None):
    P.utf8_stdio()
    P.ensure()
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--time", type=float, default=15.0)
    ap.add_argument("--max-expansions", type=int, default=250)
    args = ap.parse_args(argv)
    res = run(time_limit=args.time, max_expansions=args.max_expansions)
    P.write_json("pool_compare.json", res)
    for k, v in res["pools"].items():
        print(k, v["status"], "routes", v["n_routes"],
              "first", v["first_layer_search_targets"], "verified",
              [x.get("ok") for x in v["verified"]], v["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
