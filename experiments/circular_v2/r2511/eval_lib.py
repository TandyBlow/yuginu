"""Evaluate rich/poor terminal profiles and condition masks for templates."""
import argparse
import json
import time

from experiments.circular_v2.r2511 import conditions as COND
from experiments.circular_v2.r2511 import paths as P
from experiments.circular_v2.r2511 import template_state as TS

_POOL = {}


def _pool():
    if "p" not in _POOL:
        from experiments.circular_v2.r25101 import formal_patch as FP
        from experiments.circular_v2.r25102 import decks as DK
        FP.patch_formal()
        _POOL["p"] = DK.fresh_pool()
    return _POOL["p"]


def eval_chunk(args):
    templates, mode = args
    pool = _pool()
    TS._CACHE.clear()
    out = []
    for t in templates:
        rich = TS.eval_template(pool, t, mode, 127)
        poor = TS.eval_template(pool, t, mode, 0)
        out.append({"tid": t.get("tid"), "rich": rich, "poor": poor})
    return out


def run(args):
    P.utf8_stdio()
    P.ensure()
    src = P.read_json(args.lib)
    templates = src.pop("templates")
    del src
    chunks = [templates[i:i + args.chunk]
              for i in range(0, len(templates), args.chunk)]
    t0 = time.time()
    results = []
    if args.workers <= 1:
        for ch in chunks:
            results.extend(eval_chunk((ch, args.mode)))
    else:
        import concurrent.futures as CF
        with CF.ProcessPoolExecutor(max_workers=args.workers) as ex:
            for i, r in enumerate(ex.map(eval_chunk,
                                         [(ch, args.mode) for ch in chunks])):
                results.extend(r)
                if (i + 1) % 10 == 0:
                    print("progress %d/%d" % (i + 1, len(chunks)),
                          flush=True)
    spec = COND.discover_spec([r["rich"] for r in results] +
                              [r["poor"] for r in results])
    cidx = COND.condition_index(spec)
    by_tid = {r["tid"]: r for r in results}
    del results
    out_tpl = []
    for t in templates:
        r = by_tid.pop(t["tid"], None)
        if r is None:
            continue
        exp = int(t.get("depth") or 0) > 0
        mr = COND.feature_mask(r["rich"], exp, cidx)
        mp = COND.feature_mask(r["poor"], exp, cidx)
        t2 = dict(t)
        t2["mask_rich"] = mr
        t2["mask_poor"] = mp
        if args.keep_profiles:
            t2["prof_rich"] = r["rich"]
            t2["prof_poor"] = r["poor"]
        if args.keep_vectors:
            t2["vec_rich"] = COND.coord_vector(r["rich"])
            t2["vec_poor"] = COND.coord_vector(r["poor"])
        out_tpl.append(t2)
    out = {"meta": {"mode": args.mode, "n_templates": len(out_tpl),
                    "seconds": round(time.time() - t0, 2),
                    "conditions": cidx["keys"], "spec": spec},
           "templates": out_tpl}
    meta = P.write_json_compact(args.out, out)
    P.write_json(args.out.replace(".json", "_meta.json"),
                 {"meta": out["meta"], "n_conditions": len(cidx["keys"])})
    print(json.dumps({"out": meta, "n_conditions": len(cidx["keys"]),
                      "seconds": out["meta"]["seconds"]}, ensure_ascii=False))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", default="route_lib_strict.json")
    ap.add_argument("--mode", default="strict")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--chunk", type=int, default=400)
    ap.add_argument("--out", default="route_profiles_strict.json")
    ap.add_argument("--keep-profiles", type=int, default=0)
    ap.add_argument("--keep-vectors", type=int, default=0)
    args = ap.parse_args(argv)
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
