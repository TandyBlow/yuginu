"""CLI: independent frozen-R18 searcher validation over the 21 cases."""
import argparse
import json
import multiprocessing as mp
import time
from pathlib import Path

from . import audit_h1, paths, validate_r18_core as C
from .validate_r18_report import summarize, write_report


def _cache_path(task):
    key = (f"{task['case']['case_id']}|{task['config']}|"
           f"{task['budget']}|{task['time_limit']}")
    return paths.CACHE / "r18_validation" / (key.replace("|", "__") + ".json")


def _wrapped(task):
    cp = _cache_path(task)
    if cp.exists() and not task.get("force"):
        return paths.read_json(cp)
    rec = C.run_one(task)
    paths.write_json(cp, rec)
    return rec


def _run(tasks, workers, force=False):
    for t in tasks:
        t["force"] = force
    # Only pass picklable task dicts; run sequentially if workers <= 1.
    if workers <= 1:
        return [_wrapped(t) for t in tasks]
    ctx = mp.get_context("spawn")
    with ctx.Pool(processes=workers) as pool:
        return list(pool.imap_unordered(_wrapped, tasks, chunksize=1))


def build_tasks(cases, include_extra=True, extended=False):
    tasks = C.tasks_for(cases, C.CORE_CONFIGS, C.BUDGET_STEPS)
    if include_extra:
        tasks += C.tasks_for(cases, C.EXTRA_CONFIGS,
                             [(400, 5.0)])
    if extended:
        tasks += C.tasks_for(cases, ["H1_v2_order", "raw_dfs"],
                             [C.EXTENDED_STEP])
    return tasks


def run_validation(workers=8, include_extra=True, extended=True,
                   force=False, max_cases=None):
    t0 = time.perf_counter()
    cases = C.load_cases()
    if max_cases:
        cases = cases[:max_cases]
    freeze = C.freeze_manifest()
    audit = audit_h1.run_audit()
    tasks = build_tasks(cases, include_extra=include_extra, extended=extended)
    rows = _run(tasks, workers, force=force)
    rows.sort(key=lambda r: (r["config"], r["budget"], r["case_id"]))
    ref_sigs = C.reference_signatures()
    for r in rows:
        ref = ref_sigs.get(r["case_id"])
        r["different_from_reference"] = (
            bool(r.get("route_sig")) and r["route_sig"] != ref)
    out = summarize(rows, cases)
    out["freeze"] = freeze
    out["audit"] = audit
    out["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    paths.write_json(paths.OUT / "r18_validation.json", out)
    paths.write_csv(paths.OUT / "r18_validation.csv", rows)
    md = write_report(out, rows, cases)
    paths.write_json(paths.OUT / "r18_validation_summary.json",
                     {k: v for k, v in out.items()
                      if k not in ("audit", "freeze")})
    return {"summary": paths.rel(paths.OUT / "r18_validation_summary.json"),
            "report": paths.rel(md),
            "rows": len(rows), "elapsed_sec": out["elapsed_sec"]}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--no-extra", action="store_true")
    p.add_argument("--no-extended", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--max-cases", type=int)
    a = p.parse_args(argv)
    print(json.dumps(run_validation(
        workers=a.workers, include_extra=not a.no_extra,
        extended=not a.no_extended, force=a.force,
        max_cases=a.max_cases), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
