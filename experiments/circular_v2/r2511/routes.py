"""Route-library builder (R25.11)."""
import argparse
import concurrent.futures as CF
import json
import time
from collections import Counter

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import paths as P
from experiments.circular_v2.r2511.route_compile import (
    _fresh_pool, _self_hand_fn, compact_steps, compile_template, hand_key,
    make_hand, sig_of, solve_one)


def default_cfg(expansions=600, time_limit=15.0, max_depth=12,
                max_states=2000):
    return {"max_expansions": int(expansions),
            "time_limit": float(time_limit), "max_depth": int(max_depth),
            "max_states": int(max_states)}


def build(args):
    P.utf8_stdio()
    P.ensure()
    cfg = default_cfg(args.expansions, args.time_limit, args.max_depth,
                      args.max_states)
    hands = [h for h in K.all_hand_multisets() if sum(h) > 0]
    if args.limit:
        hands = hands[:int(args.limit)]
    jobs = [(h, args.mode, cfg) for h in hands]
    t0 = time.time()
    results = []
    cfg["store_steps"] = bool(args.store_steps)
    if args.workers <= 1:
        for j in jobs:
            results.append(solve_one(j))
    else:
        with CF.ProcessPoolExecutor(max_workers=int(args.workers)) as ex:
            for i, r in enumerate(ex.map(solve_one, jobs, chunksize=2)):
                results.append(r)
                if (i + 1) % 50 == 0:
                    print("progress %d/%d" % (i + 1, len(jobs)), flush=True)
    all_tpl = {}
    hand_evidence = {}
    status_count = Counter()
    invalid_total = 0
    for r in results:
        hk = hand_key(r["hvec"])
        status_count[r["status"]] += 1
        invalid_total += r["invalid_states"]
        hand_evidence[hk] = {
            "hvec": r["hvec"], "hand": r["hand"], "status": r["status"],
            "stats": r["stats"], "n_states": r["n_states"],
            "n_templates": r["n_templates"],
            "invalid_states": r["invalid_states"],
            "invalid_examples": r["invalid_examples"]}
        for t in r["templates"]:
            sg = sig_of({k: v for k, v in t.items()
                         if k not in ("source_hand", "solver_status")})
            if sg not in all_tpl:
                all_tpl[sg] = t
            else:
                all_tpl[sg]["source_hand"] = list(t["source_hand"])
    templates = list(all_tpl.values())
    for i, t in enumerate(templates):
        t["tid"] = "T%05d" % i
    out = {
        "meta": {"mode": args.mode, "cfg": cfg,
                 "n_hands": len(hands), "n_templates": len(templates),
                 "n_states": sum(r["n_states"] or 0 for r in results),
                 "invalid_states": invalid_total,
                 "status_counts": dict(status_count),
                 "seconds": round(time.time() - t0, 2),
                 "solver_status_counts": dict(Counter(
                     r["status"] for r in results)),
                 "hand_space_size": len(K.all_hand_multisets())},
        "templates": templates,
        "hand_evidence": hand_evidence,
    }
    name = args.out or ("route_lib_%s.json" % args.mode)
    meta = P.write_json(name, out)
    print(json.dumps({"out": meta, "templates": len(templates),
                      "invalid": invalid_total,
                      "seconds": out["meta"]["seconds"]}, ensure_ascii=False))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="strict",
                    choices=["strict", "cost_only"])
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--expansions", type=int, default=600)
    ap.add_argument("--time-limit", type=float, default=15.0)
    ap.add_argument("--max-depth", type=int, default=12)
    ap.add_argument("--max-states", type=int, default=2000)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="")
    ap.add_argument("--store-steps", action="store_true")
    args = ap.parse_args(argv)
    build(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
