"""R16 experiment suite orchestrator and result persistence."""
import json
import os
import sys
import time

from . import suite_battle, suite_decision, suite_solver

DEFAULT_OUT = "experiments/circular_v2/r16_results"

SECTIONS = {
    "inventory": lambda d: suite_battle.run_inventory(d),
    "battle": lambda d: suite_battle.run_battle(d),
    "solver": lambda d: suite_solver.run_solver(d),
    "interference": lambda d: suite_solver.run_interference(d),
    "threat": lambda d: suite_solver.run_threat(d),
    "interval": lambda d: suite_decision.run_interval(d),
    "incremental": lambda d: suite_decision.run_incremental(d),
    "search": lambda d: suite_decision.run_search(d),
}


def run_suite(out_dir=DEFAULT_OUT, sections=None):
    os.makedirs(out_dir, exist_ok=True)
    chosen = list(sections) if sections else list(SECTIONS)
    summary = {"schema": "r16_suite_v1", "out_dir": out_dir,
               "sections": {}, "errors": {}}
    existing = os.path.join(out_dir, "suite_summary.json")
    if sections and os.path.exists(existing):
        with open(existing, encoding="utf-8") as fh:
            old = json.load(fh)
        summary["sections"] = old.get("sections", {})
        summary["errors"] = old.get("errors", {})
    t_all = time.perf_counter()
    for name in chosen:
        if name not in SECTIONS:
            raise SystemExit(f"unknown section {name}; choices="
                             f"{sorted(SECTIONS)}")
        t0 = time.perf_counter()
        try:
            brief = SECTIONS[name](out_dir)
            summary["sections"][name] = {
                "elapsed_sec": round(time.perf_counter() - t0, 2),
                "brief": brief}
            print(f"[ok] {name} {summary['sections'][name]['elapsed_sec']}s",
                  flush=True)
        except Exception as exc:
            summary["errors"][name] = f"{type(exc).__name__}: {exc}"
            print(f"[error] {name}: {summary['errors'][name]}", flush=True)
        summary["elapsed_sec"] = round(time.perf_counter() - t_all, 2)
        with open(os.path.join(out_dir, "suite_summary.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=1, default=str)
    return summary


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--sections", default="")
    args = ap.parse_args()
    secs = [x for x in args.sections.split(",") if x] or None
    res = run_suite(args.out, secs)
    print(json.dumps({"elapsed_sec": res["elapsed_sec"],
                      "errors": res["errors"],
                      "sections": list(res["sections"])},
                     ensure_ascii=False, indent=1))
