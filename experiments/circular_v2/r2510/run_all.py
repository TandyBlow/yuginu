"""CLI: run the R25.10 pipeline end-to-end and persist structured results."""
import argparse
import time

from . import deck_build as DB, engine_verify as EV, experiments as EXP, forward as FW
from . import freeze as FR, generality as GEN, grow as GR, interference as IF
from . import necessity as NEC, paths as P, perf as PERF, pool as PL, search as S


def _merge_routes(a, b):
    out, seen = [], set()
    for r in list(a) + list(b):
        if r["route_id"] in seen:
            continue
        seen.add(r["route_id"])
        out.append(r)
    return out


def run_stage(stage, target, pool_name, quick=False, verify=True):
    P.ensure()
    pool = PL.load_pool(pool_name)
    FW._proc_groups(pool)
    disc = P.read_json(P.OUT / ("discover_%d.json" % target)) \
        if (P.OUT / ("discover_%d.json" % target)).exists() else None
    verified = list((disc or {}).get("verified") or [])
    vpath = P.OUT / "verified_routes.json"
    if stage not in ("all", "discover") and vpath.exists():
        verified = P.read_json(vpath) or verified
    if stage in ("all", "discover") or disc is None:
        t = time.time()
        res = S.run_search(pool, target, opts={}, beam=35 if quick else 40,
                           max_depth=9, time_limit=12 if quick else 20)
        vr, failed = [], []
        if verify:
            for r in res["routes"][:6 if quick else 12]:
                v = EV.verify_route(pool, r)
                rr = dict(r)
                rr["engine_verify"] = v
                if v["ok"]:
                    vr.append(rr)
                else:
                    failed.append(rr)
        res["verified"] = vr
        res["verification_failures"] = failed
        P.write_json(P.OUT / ("discover_%d.json" % target), res)
        disc = res
        verified = vr
        print("discover: routes=%d verified_ok=%d seconds=%.1f" % (
            res["n_routes"], sum(1 for r in vr if r["engine_verify"]["ok"]),
            time.time() - t))
    if stage in ("all", "experiments"):
        t = time.time()
        edoc = EXP.run_experiments(pool, target, verified,
                                   all_routes=(disc or {}).get("routes"),
                                   quick=quick)
        P.write_json(P.OUT / "experiments.json", edoc)
        print("experiments A-J saved; seconds=%.1f" % (time.time() - t))
    if stage in ("all", "grow"):
        t = time.time()
        gr = GR.run_growth(pool, target, verify=verify,
                           initial_verified=verified)
        P.write_json(P.OUT / "growth.json", gr)
        verified = _merge_routes(verified, gr.get("verified") or [])
        P.write_json(P.OUT / "verified_routes.json", verified)
        print("grow: rounds=%d verified=%d seconds=%.1f" % (
            len(gr.get("rounds") or []), len(verified), time.time() - t))
    if stage in ("all", "analysis"):
        vr = P.read_json(P.OUT / "verified_routes.json") \
            if (P.OUT / "verified_routes.json").exists() else verified
        vr.sort(key=lambda r: (-r["yield"]["tier"], -r["core_relevance"],
                               -r["depth"], -r["score"]))
        inter = IF.run(pool, vr, probe_top=2)
        P.write_json(P.OUT / "interference.json", inter)
        backup = None
        for row in inter.get("resilience") or ():
            if row.get("resilience_gain"):
                backup = row.get("backup_cid")
        analysis = DB.analyze_routes(pool, target, vr)
        plans = DB.make_plans(pool, target, vr, resilience_cid=backup)
        nec = NEC.run(pool, vr, max_routes=1 if quick else 3)
        P.write_json(P.OUT / "analysis.json", {
            "routes_analysis": analysis, "plans": plans})
        P.write_json(P.OUT / "necessity.json", nec)
        print("analysis: verified=%d plans=%d necessity=%s" % (
            len(vr), len(plans.get("plans") or []), nec.get("summary")))
    if stage in ("all", "freeze"):
        vr = P.read_json(P.OUT / "verified_routes.json") \
            if (P.OUT / "verified_routes.json").exists() else verified
        man = FR.build_manifest(target, vr)
        P.write_json(P.OUT / "freeze.json", man)
        nov = FR.compare_with_r259(target, vr)
        P.write_json(P.OUT / "novelty.json", nov)
        print("freeze:", man["freeze_hash"])
    if stage in ("all", "perf"):
        vr = P.read_json(P.OUT / "verified_routes.json") \
            if (P.OUT / "verified_routes.json").exists() else verified
        ok = sum(1 for r in vr if (r.get("engine_verify") or {}).get("ok"))
        pd = PERF.run(pool, target, seconds=6 if quick else 10,
                      verified_ok=ok, verified_total=len(vr))
        P.write_json(P.OUT / "perf.json", pd)
        print("perf: saved, determinism=", pd["determinism"]["equal_route_ids"])
    if stage in ("all", "generality"):
        t = time.time()
        gd = GEN.run(pool, seconds=6 if quick else 10, verify=verify)
        P.write_json(P.OUT / "generality.json", gd)
        print("generality: named=%d holdout=%d seconds=%.1f" % (
            len(gd["named"]), len(gd["holdout"]), time.time() - t))
    if stage in ("all", "reports"):
        from . import reports as REP
        REP.build_all(P.OUT, target)
        print("reports written to", P.OUT)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=98567237)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--stage", default="all")
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    run_stage(args.stage, args.target, args.pool, quick=args.quick)


if __name__ == "__main__":
    main()
