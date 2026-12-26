"""CLI: complete first-layer discovery with fair-budget forward search."""
import argparse
import time

from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r2510 import pool as PL


def _route_order(r):
    rv = r.get("resource_vector") or {}
    return (rv.get("opening_slots", 99), rv.get("normal_used", True),
            r.get("depth", 99), r.get("route_id"))


def run_discover(target, pool_name="all", opts=None, max_depth=10,
                 frontier_cap=400, per_branch_cap=120, time_limit=120.0,
                 max_expansions=6000, verify=False, max_verify=12,
                 routes_per_branch=4, out=None):
    P.ensure()
    pool = PL.load_pool(pool_name)
    t0 = time.time()
    res = FS.run_formal(
        pool, target, opts=opts, max_depth=max_depth,
        max_expansions=max_expansions, frontier_cap=frontier_cap,
        per_branch_cap=per_branch_cap, time_limit=time_limit,
        routes_per_branch=routes_per_branch, experiment="discover")
    verified, failed = [], []
    if verify:
        ordered = sorted(res["routes"], key=_route_order)
        seen = set()
        for r in ordered:
            if len(verified) + len(failed) >= max_verify:
                break
            if r["route_id"] in seen:
                continue
            seen.add(r["route_id"])
            rec = VF.verify_route(pool, r)
            (verified if rec["engine_verify"].get("ok") else failed).append(rec)
        res["verified"] = verified
        res["verification_failures"] = failed
    res["run_seconds"] = round(time.time() - t0, 2)
    out = out or str(P.OUT / ("discover_%d.json" % target))
    P.write_json(out, res)
    print("搜索: %d 条路线, 停止=%s, 状态=%s, 展开=%d, 时间=%.2fs, 验证 %d/%d" % (
        res["n_routes"], res["stats"]["stop_reason"], res["status"],
        res["stats"]["expanded"], res["stats"]["seconds"],
        len(verified), len(verified) + len(failed)))
    print("首层分支: %d, 覆盖目标: %d" % (
        len(res["first_layer"]),
        len({x["search"][0] for x in res["first_layer"] if x.get("search")})))
    for r in sorted(res["routes"], key=_route_order)[:8]:
        print("-", r["route_id"], r["route_class"], "depth", r["depth"],
              "open", len(r["opening_requirements"]),
              "normal", r["normal_used"])
        for line in (r.get("narration") or [])[:12]:
            print("   ", line)
    print("写入:", out)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=98567237)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--depth", type=int, default=10)
    ap.add_argument("--beam", type=int, default=400)
    ap.add_argument("--per-branch", type=int, default=120)
    ap.add_argument("--max-expansions", type=int, default=6000)
    ap.add_argument("--time", type=float, default=120.0)
    ap.add_argument("--max-verify", type=int, default=12)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    run_discover(args.target, args.pool, max_depth=args.depth,
                 frontier_cap=args.beam, per_branch_cap=args.per_branch,
                 time_limit=args.time, max_expansions=args.max_expansions,
                 verify=args.verify, max_verify=args.max_verify,
                 out=args.out)


if __name__ == "__main__":
    main()
