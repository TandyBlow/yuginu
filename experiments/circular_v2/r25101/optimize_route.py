"""CLI: generic route auto-improvement (replace searched entity, reuse suffix)."""
import argparse
import json

from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_opt as RO
from experiments.circular_v2.r2510 import pool as PL


def load_route(path, route_id=None):
    doc = json.load(open(path, encoding="utf-8"))
    if isinstance(doc, list):
        if route_id:
            for r in doc:
                if r.get("route_id") == route_id:
                    return r
            raise KeyError(route_id)
        return doc[0]
    if isinstance(doc, dict) and doc.get("routes") and not doc.get("steps"):
        routes = doc["routes"]
        if route_id:
            for r in routes:
                if r.get("route_id") == route_id:
                    return r
            raise KeyError(route_id)
        return routes[0]
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--route-id", default=None)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--experiments", default="all")
    ap.add_argument("--max-verify", type=int, default=200)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    route = load_route(args.route, args.route_id)
    pool = PL.load_pool(args.pool)
    exps = RO.EXPERIMENTS if args.experiments == "all" else \
        tuple(x.strip() for x in args.experiments.split(",") if x.strip())
    res = RO.optimize_route(pool, route, experiments=exps,
                            do_verify=args.verify,
                            max_verify=args.max_verify)
    out = args.out or str(P.OUT / ("optimize_%s.json" % route["route_id"]))
    P.write_json(out, res)
    print("route=%s status=%s candidates=%s route_successes=%s verified=%s "
          "sec=%.1f" % (route["route_id"], res["status"],
                        res.get("candidate_count"),
                        res.get("n_route_successes"), res.get("n_verified"),
                        res["seconds"]))
    for e in exps:
        r = res["experiments"].get(e) or {}
        print(" %s %s verified=%d rejected=%d" % (
            e, r.get("goal"), r.get("verified_count", 0),
            r.get("engine_rejected_count", 0)))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
