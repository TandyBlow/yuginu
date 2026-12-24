"""Helpers for the three-round DB/deck optimization iteration."""
import multiprocessing as mp
from collections import Counter

from ..r16 import decks
from ..r19 import coverage as CV
from ..r19 import optimizer as O
from . import iterate_worker as IW
from . import optimizer_r20 as OPT
from . import paths


def _slim_current(db):
    for t in db.get("tactics") or []:
        for cl in t.get("clauses") or []:
            cl.pop("_role_ok", None)
    return db


def _profile_tactics(db, profile):
    groups = O.PROFILES[profile]["groups"]
    ts = [t for t in db["tactics"] if t.get("ok") and
          t.get("deck_group") in groups and not t.get("random_required")]
    return ts


def _static_percent(tactics_full, deck_path):
    yd = decks.parse_ydk(str(deck_path))
    dc = Counter(int(c) for c in yd["main"])
    ec = Counter(int(c) for c in yd["extra"])
    return CV.CoverageEngine(O.slim_tactics(tactics_full)).evaluate(
        dc, extra_counts=ec)["percent"]


def _opt_worker(task):
    counts = (Counter({int(k): int(v)
                       for k, v in task["start_counts"].items()})
              if task.get("start_counts") else None)
    res = OPT.optimize_once(task["profile"], task["cap"], counts,
                            max_rounds=task["max_rounds"],
                            use_two_card=False, db_path=task["db_path"])
    ydk, _main = OPT.write_r20_ydk(
        task["profile"], task["cap"],
        Counter({int(k): int(v) for k, v in res["counts"].items()}),
        res["extra"], suffix=task["suffix"])
    res["ydk"] = paths.rel(ydk)
    res["ydk_sha256"] = paths.sha_file(ydk)
    return res


def _eval_pool(tactics, new_plans, tasks, workers):
    ctx = mp.get_context("spawn")
    with ctx.Pool(processes=workers, initializer=IW.init_iter,
                  initargs=(O.slim_tactics(tactics), new_plans)) as pool:
        return list(pool.imap_unordered(IW.eval_task, tasks, chunksize=1))


def _summary_eval(res, control, profile):
    rs = [r for r in res if r["profile"] == profile and
          r["variant"] == control]
    n = len(rs)
    return {
        "n": n, "matched": sum(1 for r in rs if r["matched"]),
        "plan_win": sum(1 for r in rs if r["plan_win"]),
        "search_win_unmatched": sum(
            1 for r in rs if r["search_win"] and not r["matched"]),
        "any_win": sum(1 for r in rs if r["plan_win"] or r["search_win"]),
        "proven_no_win": sum(
            1 for r in rs if r["search_status"] == "PROVEN_NO_LETHAL"),
    }
