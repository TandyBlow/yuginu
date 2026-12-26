"""Full R25.11.2 pipeline: library, engine verify, counts, probes, analyses."""
import argparse
import time

from experiments.circular_v2.r25112 import bounds
from experiments.circular_v2.r25112 import budget
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import copy_analysis
from experiments.circular_v2.r25112 import enumerate_counts as EC
from experiments.circular_v2.r25112 import filler_check
from experiments.circular_v2.r25112 import identity
from experiments.circular_v2.r25112 import manifest
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import probe_caesar
from experiments.circular_v2.r25112 import probe_desirae
from experiments.circular_v2.r25112 import probe_desirae_grave
from experiments.circular_v2.r25112 import probe_lacrima
from experiments.circular_v2.r25112 import probe_rex
from experiments.circular_v2.r25112 import replacement
from experiments.circular_v2.r25112 import route_lib
from experiments.circular_v2.r25112 import single_starts
from experiments.circular_v2.r25112 import verify


def _ns(**kw):
    return argparse.Namespace(**kw)


def _stage(name, fn, stages, t0):
    t1 = time.time()
    print("=== STAGE %s ===" % name, flush=True)
    fn()
    stages.append({"stage": name, "seconds": round(time.time() - t1, 2)})
    print("=== DONE %s %.1fs ===" % (name, time.time() - t0), flush=True)


def run(args):
    P.utf8_stdio()
    P.ensure()
    t0 = time.time()
    stages = []

    def add(name, fn):
        _stage(name, fn, stages, t0)

    add("identity", identity.run)
    if not args.skip_build:
        for mode in K.MODES:
            add("route_lib_" + mode, lambda m=mode: route_lib.build(_ns(
                mode=m, tag=args.tag, filler=args.filler,
                workers=args.workers, expansions=args.expansions,
                time_limit=args.time_limit, max_depth=14, max_states=8000,
                limit=0, only="", force=args.force)))
    if not args.skip_verify:
        add("verify", lambda: verify.run(_ns(
            mode="", variant="", tag=args.tag, filler=args.filler,
            workers=args.workers, caps="", limit=0, only="")))
    add("enumerate_counts", lambda: EC.run(_ns(
        tag=args.tag, filler=args.filler, mode="strict",
        mainmode=False, variant="")))
    if not args.skip_probes:
        add("probe_caesar", probe_caesar.run)
        add("probe_desirae", probe_desirae.run)
        add("probe_desirae_grave", probe_desirae_grave.run)
        add("probe_rex", probe_rex.run)
        add("probe_lacrima", probe_lacrima.run)
    if not args.skip_p0:
        p0 = P.OUT / "p0_single_starts.json"
        if args.force or not p0.exists():
            add("single_starts", single_starts.run)
        else:
            print("skip single_starts (exists; use --force)", flush=True)
    add("budget", budget.run)
    add("copy_analysis", copy_analysis.run)
    add("replacement", replacement.run)
    add("bounds", bounds.run)
    add("filler_check", filler_check.run)
    doc = {"tag": args.tag, "filler": args.filler,
           "seconds": round(time.time() - t0, 2), "stages": stages,
           "commands": [
               "python -m experiments.circular_v2.r25112.run_all",
               "python -m experiments.circular_v2.r25112.enumerate_counts",
               "python -m experiments.circular_v2.r25112.verify",
               "python -m experiments.circular_v2.r25112.explain --counts "
               "1,1,1,1"],
           "force": bool(args.force)}
    P.write_json("run_all_manifest.json", doc)
    m = manifest.run()
    print("RUN_ALL DONE", doc["seconds"], "results",
          len(m["results"]), flush=True)
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="main")
    ap.add_argument("--filler", default="A")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=2500)
    ap.add_argument("--time-limit", type=float, default=30.0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-verify", action="store_true")
    ap.add_argument("--skip-probes", action="store_true")
    ap.add_argument("--skip-p0", action="store_true")
    run(ap.parse_args(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
