"""Re-run selected R19 acceptance samples to check B reproducibility."""
import json
import multiprocessing as mp
import time
from pathlib import Path

from . import audit_common as C
from . import paths


def _repro_task(task):
    st = C.state()
    corpus = st["corpus"]
    spec, _meta = C.build_spec(task["self_deck"], task["opp_deck"],
                               task["seed"])
    root, _snap, _st = C.root_and_info(spec, corpus)
    r = C.search_attempt(spec, root, 1, 400, 5.0, corpus)
    rec = {"profile": task["profile"], "variant": task["variant"],
           "seed": task["seed"], "rerun": r,
           "stored_category": task["stored_category"],
           "stored_status": task["stored_status"]}
    cp = Path(task["cache_path"])
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(rec, ensure_ascii=False, default=str),
                  encoding="utf-8")
    return rec


def run_repro(workers=14, per_pair=2):
    t0 = time.perf_counter()
    doc = paths.read_json(paths.OUT / "audit_predictions.json")
    tasks = []
    keys = sorted({(r["profile"], r["variant"]) for r in doc["records"]})
    for prof, var in keys:
        rs = [r for r in doc["records"] if r["profile"] == prof and
              r["variant"] == var and
              not (r.get("search") or {}).get("win")]
        rs.sort(key=lambda r: r["seed"])
        for r in rs[:per_pair]:
            tasks.append({
                "profile": prof, "variant": var, "seed": r["seed"],
                "self_deck": r["self_deck"], "opp_deck": r["opp_deck"],
                "stored_category": (r.get("search") or {}).get("category"),
                "stored_status": (r.get("search") or {}).get("status"),
                "cache_path": str(paths.CACHE / "repro" /
                                  f"{prof}_{var}_{r['seed']}.json")})
    paths.ensure(paths.CACHE / "repro")
    results = []
    pending = []
    for t in tasks:
        cp = Path(t["cache_path"])
        if cp.exists():
            results.append(paths.read_json(cp))
        else:
            pending.append(t)
    if pending:
        if workers <= 1:
            C.init_worker()
            results += [_repro_task(t) for t in pending]
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers, initializer=C.init_worker) as pool:
                results += list(pool.imap_unordered(_repro_task, pending,
                                                    chunksize=1))
    for r in results:
        rr = r["rerun"]
        win_cat = "win_confirmed" if rr["win"] else (
            "proven_no_win" if rr.get("status") == "PROVEN_NO_LETHAL"
            else "budget_exhausted" if rr.get("status") == "BUDGET_EXHAUSTED"
            else "other")
        r["rerun_category"] = win_cat
        r["category_match"] = (win_cat == r["stored_category"])
        r["status_match"] = rr.get("status") == r["stored_status"]
    out = {"n": len(results),
           "category_match": sum(1 for r in results if r["category_match"]),
           "status_match": sum(1 for r in results if r["status_match"]),
           "results": results,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    doc["b_reproducibility"] = out
    paths.write_json(paths.OUT / "audit_predictions.json", doc)
    paths.write_json(paths.OUT / "audit_repro_check.json", out)
    return out
