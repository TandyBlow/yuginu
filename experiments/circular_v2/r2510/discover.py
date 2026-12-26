"""CLI: discover routes from a target card in the full pool."""
import argparse

from . import engine_verify as EV, paths as P, pool as PL, search as S


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=98567237)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--beam", type=int, default=40)
    ap.add_argument("--depth", type=int, default=9)
    ap.add_argument("--time", type=float, default=20.0)
    ap.add_argument("--max-routes", type=int, default=60)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--max-verify", type=int, default=12)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    pool = PL.load_pool(args.pool)
    res = S.run_search(pool, args.target, opts={}, beam=args.beam,
                       max_depth=args.depth, time_limit=args.time,
                       max_routes=args.max_routes)
    verified, failed = [], []
    if args.verify:
        for r in res["routes"][:args.max_verify]:
            v = EV.verify_route(pool, r)
            rr = dict(r)
            rr["engine_verify"] = v
            if v["ok"]:
                verified.append(rr)
            else:
                failed.append(rr)
            print("验证", r["route_id"], "ok=", v["ok"],
                  "class=", r["route_class"],
                  "tier=", r["yield"]["tier"])
    res["verified"] = verified
    res["verification_failures"] = failed
    out = args.out or str(P.OUT / ("discover_%d.json" % args.target))
    P.write_json(out, res)
    print("搜索: %d 条路线, 耗时 %.2fs, 停止=%s, 验证通过 %d/%d" % (
        res["n_routes"], res["stats"]["seconds"], res["stats"]["stop_reason"],
        sum(1 for r in verified if r["engine_verify"]["ok"]),
        len(verified) if args.verify else 0))
    for r in res["routes"][:5]:
        print("-", r["route_id"], r["route_class"], "tier", r["yield"]["tier"],
              "core", r["core_relevance"], "depth", r["depth"])
        for line in (r.get("narration") or [])[:6]:
            print("   ", line)
    print("写入:", out)


if __name__ == "__main__":
    main()
