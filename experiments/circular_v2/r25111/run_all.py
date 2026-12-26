"""R25.11.1 end-to-end audit driver."""
import argparse
import subprocess
import sys
import time

from experiments.circular_v2.r25111 import paths as P

STEPS = [
    ("expand", ["-m", "experiments.circular_v2.r25111.expand_audit"]),
    ("capability", ["-m", "experiments.circular_v2.r25111.capability_audit"]),
    ("terminal_probes", ["-m", "experiments.circular_v2.r25111.terminal_probes"]),
    ("engine_probe", ["-m", "experiments.circular_v2.r25111.engine_probe"]),
    ("discover", ["-m", "experiments.circular_v2.r25111.discover"]),
    ("cross_archetype", ["-m", "experiments.circular_v2.r25111.cross_archetype"]),
    ("reoptimize", ["-m", "experiments.circular_v2.r25111.reoptimize"]),
    ("reports", ["-m", "experiments.circular_v2.r25111.reports"]),
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    log = []
    for name, cmd in STEPS:
        if args.only and name not in args.only.split(","):
            continue
        t0 = time.time()
        p = subprocess.run([sys.executable] + cmd,
                           cwd=str(P.OUT.parents[2]))
        log.append({"step": name, "exit": p.returncode,
                    "seconds": round(time.time() - t0, 2)})
        if p.returncode != 0:
            raise SystemExit("step failed: %s" % name)
    P.write_json("run_all_manifest.json", {"steps": log})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
