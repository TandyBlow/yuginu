"""CLI: R25.12 P0 cross-vector validation audit."""
import argparse
import concurrent.futures as CF
import time

from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import p0_aggregate as PA
from experiments.circular_v2.r2512 import p0_solve as PS
from experiments.circular_v2.r2512 import p0_verify as PV
from experiments.circular_v2.r2512 import paths as P


def run_solve(args):
    cfg = {"force": bool(args.force)}
    tasks = PS.all_tasks(mode=args.mode, cfg=cfg)
    t0 = time.time()
    out = []
    with CF.ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, r in enumerate(ex.map(PS.hand_vector_task, tasks)):
            out.append(r)
            if (i + 1) % 10 == 0 or i + 1 == len(tasks):
                print("SOLVE %d/%d %s" % (i + 1, len(tasks), r),
                      flush=True)
    summary = {"mode": args.mode, "n_hands": len(tasks),
               "seconds": round(time.time() - t0, 2),
               "status_counts": {}}
    for r in out:
        s = r.get("status") or "skipped"
        summary["status_counts"][s] = summary["status_counts"].get(s, 0) + 1
    P.write_json("p0_solve_summary_%s.json" % args.mode, summary)
    print("SOLVE DONE", summary, flush=True)
    return summary


def run_verify(args):
    s = PV.verify_all(mode=args.mode, workers=args.workers,
                      force=bool(args.force), only=args.only)
    P.write_json("p0_verify_summary_%s.json" % args.mode, s)
    print("VERIFY DONE", {k: v for k, v in s.items() if k != "results"},
          flush=True)
    return s


def main(argv=None):
    P.utf8_stdio()
    P.ensure()
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all",
                    choices=["solve", "verify", "aggregate", "all"])
    ap.add_argument("--mode", default="strict", choices=list(K.MODES))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    if args.stage in ("solve", "all"):
        run_solve(args)
    if args.stage in ("verify", "all"):
        run_verify(args)
    if args.stage in ("aggregate", "all"):
        agg = PA.aggregate(args.mode)
        from experiments.circular_v2.r2512 import p0_report
        p0_report.write(agg)
        print("AGGREGATE DONE", {v: {c: round(d.get("model", 0), 4)
                                     for c, d in s["caps"].items()
                                     if c == "effective_terminal_any"}
                                 for v, s in agg["summary"].items()},
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
