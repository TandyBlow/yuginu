"""CLI: full R25.12 pipeline (cold start with --force)."""
import argparse
import shutil
import subprocess
import sys
import time

from experiments.circular_v2.r2512 import paths as P

STEPS = [
    "necroquip_probe", "necroquip", "musket_probe", "musket_column",
    "musket_host", "host_resources", "virtual_host", "threshold",
    "threshold_report", "musket_report", "slot_cases", "slot_report",
    "joint_eval", "optimize", "optimize_report", "disruption",
    "acceptance", "acceptance_report", "guide", "round_report",
]


def _run_step(step, args=None):
    cmd = [sys.executable, "-m",
           "experiments.circular_v2.r2512." + step] + (args or [])
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(P.V2.parent.parent))
    return {"step": step, "returncode": r.returncode,
            "seconds": round(time.time() - t0, 2)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    rows = []
    if args.force:
        cache = P.OUT / "cache" / "p0"
        if cache.exists() and cache.is_dir():
            # cache is rebuildable local state and is explicitly rebuilt
            shutil.rmtree(cache)
    audit_args = ["--stage", "all", "--mode", "strict",
                  "--workers", str(args.workers)]
    if args.force:
        audit_args.append("--force")
    rows.append(_run_step("audit", audit_args))
    for step in STEPS:
        rows.append(_run_step(step))
    rows.append(_run_step("verify", ["--full"]))
    doc = {"force": bool(args.force), "steps": rows,
           "all_ok": all(r["returncode"] == 0 for r in rows)}
    P.write_json("run_all_manifest.json", doc)
    print("run_all all_ok =", doc["all_ok"])
    return doc


if __name__ == "__main__":
    main()
