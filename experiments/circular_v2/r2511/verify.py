"""R25.11 P11/P15: model-vs-solver/engine sampling check on selected decks."""
import argparse
import concurrent.futures as CF
import json
import time

import numpy as np

from experiments.circular_v2.r2511 import paths as P
from experiments.circular_v2.r2511 import verify_lib as VL


def run(args):
    P.utf8_stdio(); P.ensure()
    z = np.load(P.OUT / (args.tag + "_arrays.npz"))
    meta = P.read_json(args.tag + "_summary.json")
    vecs, PU, PL, keys = z["vecs"], z["P_U"], z["P_L"], meta["conditions"]
    decks = VL.select_decks(PU, PL, vecs, keys)
    jobs = []
    seeds = {}
    for d in decks:
        for j in range(args.n):
            sd = VL.seed_for(args.tag, d["name"], j)
            seeds[(d["name"], j)] = sd
            jobs.append((d["name"], d["vec"], j, sd, args.budget))
    t0 = time.time()
    out = []
    with CF.ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, r in enumerate(ex.map(VL.job, jobs, chunksize=4)):
            out.append(r)
            if (i + 1) % 20 == 0:
                print("progress %d/%d" % (i + 1, len(jobs)), flush=True)
    ex_idx = keys.index("expand") if "expand" in keys else None
    summary = {}
    for d in decks:
        rs = [r for r in out if r["deck"] == d["name"]]
        n = len(rs)
        k_exp = sum(1 for r in rs if r["has_expand"])
        engs = [r["engine"] for r in rs if r.get("engine")]
        eng_ok = sum(1 for e in engs if e.get("ok"))
        row = d["row"]
        summary[d["name"]] = {
            "vec": d["vec"], "slots": d["slots"], "n_sampled": n,
            "solver_expand_count": k_exp,
            "solver_expand_freq": k_exp / n if n else None,
            "wilson95": VL.wilson(k_exp, n),
            "model_expand_U": float(PU[row, ex_idx]) if ex_idx is not None
            else None,
            "model_expand_L": float(PL[row, ex_idx]) if ex_idx is not None
            else None,
            "engine_routes_checked": len(engs),
            "engine_ok": eng_ok,
            "engine_ok_rate": eng_ok / len(engs) if engs else None,
            "status_counts": {s: sum(1 for r in rs if r["status"] == s)
                              for s in set(r["status"] for r in rs)},
            "sample_seed_policy": "sha256(tag|name|j) first 4 bytes",
        }
    res = {"sample_size_per_deck": args.n, "budget": args.budget,
           "deck_selection": decks, "summary": summary,
           "jobs": out, "seconds": round(time.time() - t0, 2),
           "notes": [
               "natural 5-card samples drawn uniformly from concrete 40-card "
               "deck for each selected vector (fixed seeds recorded)",
               "solver budget frozen: max_expansions=%d; statuses reported"
               % args.budget,
               "engine replay verifies zones of one representative route per "
               "sample; engine failures treated as model-vs-engine gap"]}
    P.write_json("engine_acceptance.json", res)
    print(json.dumps({k: {kk: v[kk] for kk in (
        "solver_expand_freq", "model_expand_U", "model_expand_L",
        "engine_ok_rate")} for k, v in summary.items()},
        ensure_ascii=False)[:1500])
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="count_enumeration_strict")
    ap.add_argument("--n", type=int, default=25)
    ap.add_argument("--budget", type=int, default=200)
    ap.add_argument("--workers", type=int, default=10)
    run(ap.parse_args(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
