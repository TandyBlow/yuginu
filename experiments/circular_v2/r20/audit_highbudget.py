"""Higher-budget H1 pass on representative unsolved audit samples."""
import json
import multiprocessing as mp
import time
from pathlib import Path

from . import audit_common as C
from . import paths
from . import taxonomy as T

BUDGETS = (("1500", 1500, 15.0), ("5000", 5000, 45.0))


def _run_task(task):
    st = C.state()
    corpus = st["corpus"]
    spec, meta = C.build_spec(task["self_deck"], task["opp_deck"],
                              task["seed"])
    root, _snap, _st = C.root_and_info(spec, corpus)
    results = {}
    first = None
    for label, budget, tl in BUDGETS:
        r = C.search_attempt(spec, root, 1, budget, tl, corpus)
        results[label] = r
        if r["win"]:
            first = label
            break
    rec = {"profile": task["profile"], "variant": task["variant"],
           "seed": task["seed"], "matched": task["matched"],
           "kind": task.get("kind"), "budget_results": results,
           "first_win_budget": first}
    cp = Path(task["cache_path"])
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(rec, ensure_ascii=False, default=str),
                  encoding="utf-8")
    rec["cache_path"] = task["cache_path"]
    return rec


def select_unsolved(records, n_matched=2, n_unmatched=1):
    out = []
    keys = sorted({(r["profile"], r["variant"]) for r in records})
    for prof, var in keys:
        rs = [r for r in records if r["profile"] == prof and
              r["variant"] == var and not r.get("win_confirmed") and
              not r.get("proven_no_win")]
        rs.sort(key=lambda r: r["seed"])
        m = [r for r in rs if r.get("matched")][:n_matched]
        u = [r for r in rs if not r.get("matched")][:n_unmatched]
        for kind, r in [("matched_unresolved", x) for x in m] + \
                [("unmatched_unresolved", x) for x in u]:
            out.append({"profile": r["profile"], "variant": r["variant"],
                        "seed": r["seed"], "self_deck": r["self_deck"],
                        "opp_deck": r["opp_deck"], "matched": r["matched"],
                        "kind": kind,
                        "cache_path": str(paths.CACHE / "highbudget" /
                                          f"{r['profile']}_{r['variant']}_"
                                          f"{r['seed']}.json")})
    return out


def _refresh_summary(doc):
    recs = doc["records"]
    doc["summary"] = T.summarize(recs)
    doc["decompose"] = T.decompose(recs)
    for key, old in (doc.get("by_variant") or {}).items():
        prof, var = key.split(":")
        rs = [r for r in recs if r["profile"] == prof and
              r["variant"] == var]
        if rs:
            old.update(T.summarize(rs))
            old["decompose"] = T.decompose(rs)


def run_high_budget(workers=14, force=False):
    t0 = time.perf_counter()
    doc = paths.read_json(paths.OUT / "audit_predictions.json")
    tasks = select_unsolved(doc["records"], n_matched=1, n_unmatched=2)
    paths.ensure(paths.CACHE / "highbudget")
    cached, pending = [], []
    for t in tasks:
        cp = Path(t["cache_path"])
        if cp.exists() and not force:
            cached.append(paths.read_json(cp))
        else:
            pending.append(t)
    new = []
    if pending:
        if workers <= 1:
            C.init_worker()
            new = [_run_task(t) for t in pending]
        else:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers, initializer=C.init_worker) as pool:
                new = list(pool.imap_unordered(_run_task, pending,
                                               chunksize=1))
    results = cached + new
    by_key = {(r["profile"], r["variant"], r["seed"]): r for r in results}
    for rec in doc["records"]:
        res = by_key.get((rec["profile"], rec["variant"], rec["seed"]))
        if not res:
            continue
        br = res["budget_results"]
        labels = list(br.keys())
        last = labels[-1]
        win = any(v["win"] for v in br.values())
        proven = any(v.get("status") == "PROVEN_NO_LETHAL"
                     for v in br.values())
        win_label = next((k for k, v in br.items() if v["win"]), None)
        rec["higher_budget"] = {
            "attempted": True, "budget": int(last), "win": bool(win),
            "verified_ok": bool(win), "status": br[last].get("status"),
            "win_budget": win_label, "proven_no_lethal": proven,
            "results": br, "kind": res.get("kind")}
        if win:
            rec["win_confirmed"] = True
            rec.setdefault("wins", []).append(
                f"G_higher_budget:{win_label}")
            hh = rec.setdefault("H", {"n_verified_wins": 0, "methods": [],
                                      "all_verified": True})
            hh["n_verified_wins"] = len(rec.get("wins") or [])
            hh["methods"] = list(rec.get("wins") or [])
        if proven:
            rec["proven_no_win"] = True
        rec["wrong_condition_confirmed"] = bool(
            rec.get("matched") and rec.get("proven_no_win"))
        rec["taxonomy"] = T.classify(rec)
    _refresh_summary(doc)
    doc["higher_budget"] = {
        "selected": len(tasks), "completed": len(results),
        "budgets": [{"label": l, "budget": b, "time_limit": tl}
                    for l, b, tl in BUDGETS],
        "wins": sum(1 for r in results
                    if any(v["win"] for v in r["budget_results"].values())),
        "proven_no_lethal": sum(
            1 for r in results
            if any(v.get("status") == "PROVEN_NO_LETHAL"
                   for v in r["budget_results"].values()))}
    paths.write_json(paths.OUT / "audit_predictions.json", doc)
    paths.write_json(paths.OUT / "higher_budget_audit.json",
                     {"summary": doc["higher_budget"], "results": results,
                      "elapsed_sec": round(time.perf_counter() - t0, 2)})
    return doc["higher_budget"]
