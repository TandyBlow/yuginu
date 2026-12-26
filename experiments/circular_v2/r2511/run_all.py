"""R25.11 end-to-end pipeline driver (cold-start friendly)."""
import argparse
import subprocess
import sys
import time

from experiments.circular_v2.r2511 import paths as P

STEPS = [
    ("routes", ["-m", "experiments.circular_v2.r2511.routes",
                "--mode", "strict", "--workers", "14",
                "--expansions", "500", "--time-limit", "10",
                "--max-depth", "12", "--max-states", "1500",
                "--out", "route_lib_strict.json"]),
    ("eval", ["-m", "experiments.circular_v2.r2511.eval_lib",
              "--lib", "route_lib_strict.json", "--mode", "strict",
              "--workers", "14", "--chunk", "2000",
              "--out", "route_profiles_strict.json"]),
    ("audit", ["-m", "experiments.circular_v2.r2511.audit"]),
    ("prune", ["-m", "experiments.circular_v2.r2511.prune",
               "--profiles", "route_profiles_strict.json",
               "--out", "route_pruned_strict.json"]),
    ("enumerate", ["-m", "experiments.circular_v2.r2511.enumerate_counts",
                   "--pruned", "route_pruned_strict.json"]),
    ("optimize", ["-m", "experiments.circular_v2.r2511.optimize_counts"]),
    ("contribution", ["-m", "experiments.circular_v2.r2511.contribution"]),
    ("prob", ["-m", "experiments.circular_v2.r2511.probability_validation"]),
    ("verify", ["-m", "experiments.circular_v2.r2511.verify"]),
    ("reports", ["-m", "experiments.circular_v2.r2511.reports"]),
]
NEED = {"routes": "route_lib_strict.json",
        "eval": "route_profiles_strict.json",
        "enumerate": "route_pruned_strict.json",
        "prune": "route_profiles_strict.json",
        "verify": "engine_acceptance.json",
        "reports": "engine_acceptance.json"}


def run(step, args, check=True):
    t0 = time.time()
    cmd = [sys.executable] + args
    p = subprocess.run(cmd, cwd=str(P.V2.parent.parent))
    rec = {"step": step, "seconds": round(time.time() - t0, 2),
           "exit": p.returncode}
    print("STEP", step, rec, flush=True)
    if check and p.returncode != 0:
        raise SystemExit("step failed: %s (exit %d)" % (step, p.returncode))
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-existing", type=int, default=1)
    args = ap.parse_args(argv)
    log = []
    for name, cmd in STEPS:
        if args.only and name not in args.only.split(","):
            continue
        req = NEED.get(name)
        if args.skip_existing and req and (P.OUT / req).exists():
            log.append({"step": name, "skipped": "exists " + req})
            continue
        log.append(run(name, cmd))
        P.write_json("run_all_manifest.json", {"steps": log})
    P.write_json("run_all_manifest.json", {"steps": log})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
