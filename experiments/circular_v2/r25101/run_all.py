"""Full R25.10.1 pipeline: fresh execution, verification and reports."""
import json
import time

from experiments.circular_v2.r25101 import audit as AUD
from experiments.circular_v2.r25101 import discover as DSC
from experiments.circular_v2.r25101 import endpoint as EP
from experiments.circular_v2.r25101 import generalize as GEN
from experiments.circular_v2.r25101 import heuristic_audit as HA
from experiments.circular_v2.r25101 import interference2 as IF2
from experiments.circular_v2.r25101 import package_compare as PKG
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import perf2 as PF2
from experiments.circular_v2.r25101 import pool_compare as PC
from experiments.circular_v2.r25101 import reports as REP
from experiments.circular_v2.r25101 import repro as RPR
from experiments.circular_v2.r25101 import route_match as RM
from experiments.circular_v2.r25101 import route_opt as RO
from experiments.circular_v2.r25101 import split_audit as SA
from experiments.circular_v2.r25101 import target_scan as TS
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r25101 import virtual_oracle as VO
from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import heuristic_audit
from experiments.circular_v2.r2510 import forward as FW
from experiments.circular_v2.r2510 import pool as PL
from experiments.circular_v2.r25101 import paths as P1

FROZEN_ROUTE = "r2510-2ff7ebb1cbe0"


def _log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def _frozen_route():
    routes = json.loads((P.R2510_OUT / "verified_routes.json")
                        .read_text(encoding="utf-8"))
    for r in routes:
        if r.get("route_id") == FROZEN_ROUTE:
            return r
    return routes[0]


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    t_all = time.time()
    pool = PL.load_pool("all")
    FW._proc_groups(pool)
    _log("pool loaded")

    sa = SA.run_all()
    P.write_json("split_audit.json", sa)
    _log("split_audit done cycles=%s" % sa.get("cycles"))

    P.write_json("heuristic_audit.json", heuristic_audit.run())
    _log("heuristic_audit done")

    P.write_json("reproduction.json", RPR.run())
    _log("repro done")

    aud = AUD.run(pool, quick=True if args.quick else False)
    P.write_json("audit_98567237.json", aud)
    _log("audit done")

    ts = TS.run_scan(pool, verify=True)
    ts["seconds"] = ts.get("seconds")
    P.write_json("target_branch_matrix.json", ts)
    _log("target_scan done counts=%s" % ts.get("counts"))

    t = time.time()
    disc = DSC.run_discover(
        98567237, pool_name="all", max_depth=11, frontier_cap=300,
        per_branch_cap=40, time_limit=120 if args.quick else 240,
        max_expansions=1500 if args.quick else 4000, verify=True,
        max_verify=12, routes_per_branch=3,
        out=str(P.OUT / "discover_98567237.json"))
    _log("formal discover done routes=%s verified=%s in %.1fs" % (
        disc.get("n_routes"), len(disc.get("verified") or []),
        time.time() - t))

    orig = _frozen_route()
    t = time.time()
    opt = RO.optimize_route(
        pool, orig, do_verify=True,
        max_verify=100 if args.quick else 200)
    P.write_json("optimize_%s.json" % orig["route_id"], opt)
    _log("optimize done status=%s verified=%s in %.1fs" % (
        opt.get("status"), opt.get("n_verified"), time.time() - t))

    rep = RM.replay(pool, orig, mapping={96576187: 97651498},
                    drop_extra=True, max_states=8)
    lur = None
    if rep["ok"]:
        rec = FR.record_route(pool, rep["states"][0], orig["target"],
                              experiment="lurrie_route")
        v = VF.verify_route(pool, rec)
        rec["engine_verify"] = {"ok": v["engine_verify"].get("ok")}
        rec["status"] = v["status"]
        lur = rec
        P.write_json("lurrie_route.json", rec)
    _log("lurrie route verified=%s" % (
        bool(lur and lur.get("engine_verify", {}).get("ok"))))

    ep_o = EP.run_route(pool, orig)
    P.write_json("continue_%s.json" % orig["route_id"], ep_o)
    if lur:
        ep_l = EP.run_route(pool, lur)
        P.write_json("continue_lurrie.json", ep_l)
    else:
        ep_l = {}
    P.write_json("endpoint_answers.json",
                 {"answers": EP.answer_15(pool, ep_o, ep_l)})
    _log("endpoint done")

    P.write_json("interference_compare.json", IF2.run(pool, orig))
    _log("interference done")

    P.write_json("pool_compare.json", PC.run(
        pool=pool, time_limit=8 if args.quick else 15,
        max_expansions=120 if args.quick else 250))
    _log("pool_compare done")

    P.write_json("virtual_oracle.json", VO.run())
    P.write_json("package_compare.json", PKG.run())
    _log("virtual/package done")

    P.write_json("generalization_r25101.json", GEN.run(
        pool, time_limit=8 if args.quick else 15,
        max_expansions=100 if args.quick else 200))
    _log("generalize done")

    P.write_json("perf_r25101.json", PF2.run(pool))
    _log("perf done")

    files = REP.build_all()
    manifest = {
        "round": "R25.10.1", "target": 98567237,
        "frozen_route": orig["route_id"],
        "lurrie_route": (lur or {}).get("route_id"),
        "reports": files,
        "seconds": round(time.time() - t_all, 2),
        "statuses": ["VERIFIED", "PROVEN_IMPOSSIBLE", "BUDGET_EXHAUSTED",
                     "UNSUPPORTED", "ENGINE_REJECTED", "NOT_ATTEMPTED",
                     "UNKNOWN"],
    }
    P.write_json("run_all_manifest.json", manifest)
    _log("run_all complete in %.1fs" % (time.time() - t_all))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
