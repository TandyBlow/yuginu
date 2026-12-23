"""R15 experiment CLI: stages, resume/cache, multiprocessing and custom deck runs."""
import argparse
import json
import os
from pathlib import Path
import time

from . import common
from .run_r15_custom import custom_cli

ALL_STAGES = ("r14", "r14_regression", "ref", "interval", "hidden_info",
              "paired", "paired_mc", "paired_interval", "incremental",
              "budget", "adaptive", "anytime", "autobuild", "synergy",
              "multi_opponent", "target", "real")
OUTPUTS = {
    "r14": "r14_statistics_corrected.json",
    "r14_regression": "r14_regression.json",
    "hidden_info": "hidden_info.json",
    "ref": "reference_scenarios.json",
    "interval": "interval_validation.json",
    "paired": "paired_exact.json",
    "paired_mc": "paired_mc.json",
    "paired_interval": "paired_interval_bounds.json",
    "incremental": "incremental_reuse.json",
    "budget": "budget_accuracy.json",
    "adaptive": "adaptive_budget.json",
    "anytime": "anytime_ci_demo.json",
    "autobuild": "autobuild.json",
    "synergy": "synergy_experiment.json",
    "multi_opponent": "multi_opponent.json",
    "target": "target_constraint.json",
    "real": "real_transfer.json",
}



def _run_stage(stage, args, out_dir):
    t0 = time.perf_counter()
    if stage == "r14":
        from . import r14_stats
        r14_stats.run(out_dir=out_dir)
    elif stage == "r14_regression":
        from . import r14_regression
        r14_regression.run(out_dir=out_dir, workers=args.workers)
    elif stage == "ref":
        from . import ref_scenarios
        ref_scenarios.run(out_dir=out_dir)
    elif stage == "interval":
        from . import interval_validate
        interval_validate.run(out_dir=out_dir)
    elif stage == "hidden_info":
        from . import hidden_info
        hidden_info.run(out_dir=out_dir)
    elif stage == "paired":
        from . import pair_exact
        pair_exact.run(out_dir=out_dir)
    elif stage == "paired_mc":
        from . import pair_mc
        pair_mc.run(out_dir=out_dir)
    elif stage == "paired_interval":
        from . import pair_interval
        pair_interval.run(out_dir=out_dir)
    elif stage == "incremental":
        from . import incremental
        incremental.run(out_dir=out_dir)
    elif stage == "budget":
        from . import budget_truth, budget_accuracy
        p = out_dir / "budget_truth_set.json"
        if args.force or not p.exists():
            budget_truth.run(out_dir=out_dir)
        budget_accuracy.run(out_dir=out_dir, truth=common.read_json(p))
    elif stage == "adaptive":
        from . import adaptive_budget
        adaptive_budget.run(out_dir=out_dir)
    elif stage == "anytime":
        from . import anytime_ci
        anytime_ci.run(out_dir=out_dir)
    elif stage == "autobuild":
        from . import autobuild_run
        autobuild_run.run(workers=args.workers, force=args.force,
                          out_dir=out_dir, verbose=True)
    elif stage == "synergy":
        from . import synergy_experiment
        synergy_experiment.run(out_dir=out_dir)
    elif stage == "multi_opponent":
        from . import multi_opponent
        multi_opponent.run(out_dir=out_dir, workers=args.workers)
    elif stage == "target":
        from . import target_constraint
        target_constraint.run(out_dir=out_dir, workers=args.workers)
    elif stage == "real":
        from . import real_transfer
        real_transfer.run(out_dir=out_dir)
    else:
        raise ValueError("unknown stage " + stage)
    return round(time.perf_counter() - t0, 4)


def main(argv=None):
    ap = argparse.ArgumentParser(description="R15 circular_v2 experiment runner")
    ap.add_argument("--stages", default=None,
                    help="comma-separated stages; default all")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--pool", default=None)
    ap.add_argument("--initial-deck", "--deck", dest="initial_deck",
                    default=None)
    ap.add_argument("--opponent", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--order", default=None)
    ap.add_argument("--horizon", type=int, default=None)
    ap.add_argument("--lp", type=int, default=None)
    ap.add_argument("--hand-size", type=int, default=None)
    ap.add_argument("--budget", type=int, default=None)
    ap.add_argument("--replacements", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--target", default=None)
    ap.add_argument("--q", type=float, default=None)
    args = ap.parse_args(argv)
    out_dir = common.ensure_dir(Path(args.out_dir) if args.out_dir
                                else common.OUT_DIR)
    t_start = time.perf_counter()
    cpu_start = time.process_time()
    summary = {
        "schema": "r15_run_summary_v1",
        "stages_run": [], "stages_skipped": [], "stage_times": {},
        "workers": args.workers or min(8, os.cpu_count() or 4),
        "out_dir": str(out_dir),
    }
    if args.initial_deck is not None:
        custom_cli(args, out_dir, summary)
    else:
        stages = [s.strip() for s in (args.stages or ",".join(ALL_STAGES)).split(",")
                  if s.strip()]
        for stage in stages:
            if stage not in OUTPUTS:
                raise SystemExit("unknown stage: " + stage)
            out_path = out_dir / OUTPUTS[stage]
            if args.resume and out_path.exists() and not args.force:
                summary["stages_skipped"].append(stage)
                continue
            print("=== stage", stage, "===")
            summary["stage_times"][stage] = _run_stage(stage, args, out_dir)
            summary["stages_run"].append(stage)
    summary["wall_seconds"] = round(time.perf_counter() - t_start, 3)
    summary["cpu_seconds"] = round(time.process_time() - cpu_start, 3)
    summary["peak_rss_mb"] = common.peak_rss_mb()
    summary["rss_mb"] = common.rss_mb()
    common.write_json(out_dir / "run_r15_summary.json", summary)
    print("summary:", json.dumps({k: summary[k] for k in
                                  ("stages_run", "stages_skipped",
                                   "wall_seconds", "cpu_seconds",
                                   "peak_rss_mb")}))
    return summary


if __name__ == "__main__":
    main()
