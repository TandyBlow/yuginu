"""CLI: derive further uses of discovered end-board cards."""
import argparse
import json

from experiments.circular_v2.r25101 import endpoint as EP
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r2510 import pool as PL


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--route-id", default=None)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    doc = json.load(open(args.route, encoding="utf-8"))
    if isinstance(doc, list):
        routes = doc
    elif isinstance(doc, dict) and doc.get("routes") and not doc.get("steps"):
        routes = doc["routes"]
    else:
        routes = [doc]
    route = None
    for r in routes:
        if args.route_id and r.get("route_id") != args.route_id:
            continue
        route = r
        break
    if route is None:
        raise SystemExit("route not found")
    pool = PL.load_pool(args.pool)
    res = EP.run_route(pool, route)
    out = args.out or str(P.OUT / ("continue_%s.json" % route["route_id"]))
    P.write_json(out, res)
    print("route=%s replay_ok=%s" % (route["route_id"], res["replay_ok"]))
    for p in res.get("engine_tian_fusion_probes") or ():
        print(" 天国之乱 + %s: ok=%s executed=%s mismatch=%s" % (
            p.get("extra_add"), p.get("ok"), p.get("executed"),
            str(p.get("mismatch"))[:120]))
    print("legal_now:", res.get("legal_now"))
    print("opponent_turn_actions:", [x for x in
                                     res.get("opponent_turn_actions") or []
                                     if x.get("card") in (28803166, 2463794,
                                                          19000848)])
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
