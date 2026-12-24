"""Repair-budget study: break a required hand card, then repair at 10..1500 nodes."""
import json
import multiprocessing as mp
import time
from collections import Counter

from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r19 import paths as P19
from ..r19 import validate_r18_core as V
from . import audit_common as AC
from . import cross_transfer as CT
from . import paths
from . import plan_runner

BUDGETS = ((10, 0.5), (30, 1.0), (100, 2.0), (400, 5.0), (1500, 15.0))
TACTIC_ID = "T_c337582ddf8d12bd"


def _broken_spec(row):
    cases = {c["case_id"]: c for c in V.load_cases()}
    case = cases[row["target_case"]]
    hand = list(row["hand"])
    spec, _meta = CT.spec_with_hand(case, hand)
    tac = AC.state()["tactics"]
    tac = next(t for t in tac if t["tactic_id"] == TACTIC_ID)
    cl = (tac.get("clauses") or [tac])[0]
    hm = {int(k) for k in (cl.get("hand_min") or {})}
    dmin = {int(k) for k in (cl.get("deck_min") or {})}
    pi = next((i for i in range(min(6, len(spec["deck"])))
               if int(spec["deck"][i]) in hm), 0)
    j = next((x for x in range(6, len(spec["deck"]))
              if int(spec["deck"][x]) not in dmin and
              int(spec["deck"][x]) != int(spec["deck"][pi])), None)
    if j is None:
        j = 6
    removed_code = int(spec["deck"][pi])
    added_code = int(spec["deck"][j])
    spec["deck"][pi], spec["deck"][j] = spec["deck"][j], spec["deck"][pi]
    return spec, {"hand_pos": pi, "removed_code": removed_code,
                  "added_code": added_code, "replacement_pos": j}


def _repair_task(task):
    corpus = shared_corpus_instance()
    spec, swap = _broken_spec(task)
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    plan = AC.state()["plans"][TACTIC_ID]
    out = {"target_case": task["target_case"], "sample": task["sample"],
           "swap": swap, "plan_id": plan.get("plan_id"), "runs": {}}
    for budget, tl in BUDGETS:
        r = plan_runner.run_plan(spec, plan, viewer=1, root_prefix=root,
                                 tier="T1", repair_budget=budget,
                                 repair_time=tl, max_nodes=200,
                                 time_limit=4.0, corpus=corpus)
        out["runs"][str(budget)] = {
            "status": r.get("status"), "ok": bool(r.get("ok")),
            "verified_ok": bool((r.get("verified") or {}).get("ok"))
            if r.get("ok") else False,
            "route_len": r.get("route_len"),
            "executed_ops": r.get("executed_ops"),
            "planned_ops": r.get("planned_ops"),
            "failure_class": r.get("failure_class"),
            "divergence": r.get("divergence"),
            "stats": r.get("stats"),
            "repair": r.get("repair"),
            "elapsed_sec": r.get("elapsed_sec"),
        }
    return out


def run_repair_study(workers=6, rows_subset=None):
    t0 = time.perf_counter()
    AC.init_worker()
    rows = P19.read_json(P19.OUT / "cross_build_transfer.json")
    if rows_subset:
        rows = rows[:rows_subset]
    tasks = [{"target_case": r["target_case"], "sample": r["sample"],
              "hand": r["hand"]} for r in rows]
    if workers <= 1:
        res = [_repair_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers, initializer=AC.init_worker) as pool:
            res = list(pool.imap_unordered(_repair_task, tasks, chunksize=1))
    summary = {}
    for budget, tl in BUDGETS:
        runs = [r["runs"][str(budget)] for r in res]
        summary[str(budget)] = {
            "budget": budget, "time_limit": tl, "n": len(runs),
            "repair_attempted": sum(
                1 for x in runs if (x.get("repair") or {}).get("attempted")),
            "wins_via_repair": sum(
                1 for x in runs if x.get("status") == "WIN_VIA_REPAIR"),
            "any_win": sum(1 for x in runs if x.get("ok")),
            "verified_ok": sum(1 for x in runs if x.get("verified_ok")),
            "mean_repair_sec": round(sum(
                ((x.get("repair") or {}).get("elapsed_sec") or 0)
                for x in runs) / max(1, len(runs)), 3),
            "statuses": dict(Counter(x.get("status") for x in runs)),
        }
    out = {"n_cases": len(res), "budgets": list(BUDGETS),
           "summary": summary, "cases": res,
           "elapsed_sec": round(time.perf_counter() - t0, 2),
           "note": ("T1 plan is run on a hand with one hand_min card swapped "
                    "to the deck; local repair is H1 search from the deepest "
                    "plan prefix with repair_budget nodes and repair_time.")}
    paths.write_json(paths.OUT / "repair_budget_study.json", out)
    return {"summary": summary, "n_cases": len(res),
            "elapsed_sec": out["elapsed_sec"]}
