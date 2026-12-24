"""64-subset opening-hand experiments for representative real winning routes."""
import argparse
import copy
import json
import multiprocessing as mp
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r18 import testset as T
from ..r18.search_runner import run_search
from . import fairness as F
from . import paths
from . import tactic_extract as TE
from . import validate_r18_core as C

FILLERS = {
    "monster": [1929294, 756652, 32864, 549481],
    "spell": [1264320, 83764718],
    "trap": [10529441, 44095762, 29549364],
}


def _kind(code):
    cd = decks.card_data(code) or {}
    t = cd.get("type", 0)
    return "monster" if (t & 1) else ("spell" if (t & 2) else "trap")


def make_subset_spec(spec, mask):
    """Bit i set keeps deck[i]; cleared positions become inert substitutes."""
    s2 = copy.deepcopy(spec)
    deck_codes = set(int(x) for x in spec["deck"])
    used = {}
    fillers = {}
    for i in range(6):
        code = int(spec["deck"][i])
        if mask & (1 << i):
            continue
        k = _kind(code)
        pool = [x for x in FILLERS[k] if x not in deck_codes] or FILLERS[k]
        pick = None
        for f in pool:
            if used.get(f, 0) < 3:
                pick = f
                break
        if pick is None:
            pick = pool[0]
        used[pick] = used.get(pick, 0) + 1
        s2["deck"][i] = pick
        fillers[str(i)] = {"removed": code, "filler": pick}
    return s2, fillers


def _local_replan(spec_mod, route, sem, viewer, budget, time_limit, corpus):
    if sem.get("ok"):
        return {"attempted": False, "found": True, "status": "REPLAY_OK",
                "win": True, "route_len": 0}
    pref = sem.get("prefix") or []
    rec = run_search(spec_mod, prefix=pref, player=viewer, algo="H1",
                     budget=budget, time_limit=time_limit,
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    win = (rec.get("independent_replay") or {})
    ok = bool(rec.get("found") and win.get("ok") and
              (win.get("win") or {}).get("status") == "WIN_SELF")
    return {"attempted": True, "found": bool(rec.get("found")),
            "status": rec.get("status"), "win": ok,
            "prefix_len": len(pref),
            "route_len": len(rec.get("route") or []),
            "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec")}


def run_subset(task):
    cid, mask = task["case_id"], task["mask"]
    cases = {c["case_id"]: c for c in C.load_cases()}
    case = cases[cid]
    spec, meta, prefix = C.prepare(case, shared_corpus_instance())
    route = T.load_answers()["answers"][cid]["route"]
    spec_mod, fillers = make_subset_spec(spec, mask)
    corpus = shared_corpus_instance()
    t0 = time.perf_counter()
    fixed = F.semantic_replay(spec_mod, route, viewer=1, corpus=corpus,
                              exact=True, flexible_hand=False)
    sem = F.semantic_replay(spec_mod, route, viewer=1, corpus=corpus,
                            flexible_hand=True, return_prefix=True)
    sem_prefix = sem.pop("prefix", []) or []
    sem_prefix_len = len(sem_prefix)
    local = _local_replan(spec_mod, route, dict(sem, prefix=sem_prefix),
                          1, task["local_budget"], task["local_time"], corpus)
    adv = prefix_to_turn(spec_mod, player=1, corpus=corpus)
    full = run_search(spec_mod, prefix=adv["prefix"], player=1, algo="H1",
                      budget=task["full_budget"], time_limit=task["full_time"],
                      information_mode="public_info", verify=True,
                      corpus=corpus)
    fwin = (full.get("independent_replay") or {})
    full_ok = bool(full.get("found") and fwin.get("ok") and
                   (fwin.get("win") or {}).get("status") == "WIN_SELF")
    rec = {
        "case_id": cid, "mask": mask, "kept": [i for i in range(6)
                                              if mask & (1 << i)],
        "kept_codes": [int(spec["deck"][i]) for i in range(6)
                       if mask & (1 << i)],
        "fillers": fillers,
        "fixed": {"ok": bool(fixed.get("ok")),
                  "diverged_at": fixed.get("diverged_at"),
                  "reason": fixed.get("reason")},
        "semantic": {"ok": bool(sem.get("ok")),
                     "diverged_at": sem.get("diverged_at"),
                     "reason": sem.get("reason"),
                     "prefix_len": sem_prefix_len},
        "local": local,
        "full": {"found": bool(full.get("found")),
                 "status": full.get("status"), "win": full_ok,
                 "replay_ok": bool(fwin.get("ok")),
                 "route_len": len(full.get("route") or []),
                 "elapsed_sec": (full.get("stats") or {}).get("elapsed_sec"),
                 "conditions": full.get("conditions")},
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    return rec


def _minimal_masks(ok_masks):
    ok = set(ok_masks)
    out = []
    for m in sorted(ok):
        if not any((m & n) == n and n != m for n in ok):
            out.append(m)
    return out


def summarize_case(recs, cid, route_len):
    by = {r["mask"]: r for r in recs}
    fields = {"fixed": lambda r: r["fixed"]["ok"],
              "semantic": lambda r: r["semantic"]["ok"],
              "local": lambda r: r["local"]["win"],
              "full": lambda r: r["full"]["win"]}
    out = {
        "case_id": cid, "route_len": route_len, "subsets": len(recs),
        "fixed_wins": sum(1 for r in recs if fields["fixed"](r)),
        "semantic_wins": sum(1 for r in recs if fields["semantic"](r)),
        "local_wins": sum(1 for r in recs if fields["local"](r)),
        "full_wins": sum(1 for r in recs if fields["full"](r)),
        "full_budget_exhausted": sum(
            1 for r in recs if r["full"]["status"] == "BUDGET_EXHAUSTED"),
        "minimal": {},
    }
    for name, fn in fields.items():
        ms = _minimal_masks([r["mask"] for r in recs if fn(r)])
        out["minimal"][name] = [
            {"mask": m, "kept": [i for i in range(6) if m & (1 << i)],
             "cards": [r["kept_codes"] for r in recs if r["mask"] == m][0]}
            for m in ms]
    # irreducibility under semantic replay
    sem_ok = {r["mask"] for r in recs if fields["semantic"](r)}
    out["proven_irreducible_semantic"] = out["minimal"]["semantic"]
    out["verified_upper_bound_semantic"] = len(sem_ok) > 0
    return out


def run_case(case_id, workers=12, local_budget=120, local_time=3.0,
             full_budget=400, full_time=5.0):
    tasks = [{"case_id": case_id, "mask": m, "local_budget": local_budget,
              "local_time": local_time, "full_budget": full_budget,
              "full_time": full_time} for m in range(64)]
    t0 = time.perf_counter()
    if workers <= 1:
        recs = [run_subset(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool:
            recs = list(pool.imap_unordered(run_subset, tasks, chunksize=1))
    recs.sort(key=lambda r: r["mask"])
    route_len = len(T.load_answers()["answers"][case_id]["route"])
    summ = summarize_case(recs, case_id, route_len)
    out = {"case_id": case_id, "summary": summ, "records": recs,
           "elapsed_sec": round(time.perf_counter() - t0, 2),
           "params": {"local_budget": local_budget,
                      "local_time": local_time,
                      "full_budget": full_budget,
                      "full_time": full_time}}
    paths.write_json(paths.OUT / f"subsets_{case_id}.json", out)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--cases", nargs="+", default=[
        "D1_A_zhanji_vs_yaosheng_seed7",
        "D2_B_yaosheng_vs_zhanji_seed7"])
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--local-budget", type=int, default=120)
    p.add_argument("--local-time", type=float, default=3.0)
    p.add_argument("--full-budget", type=int, default=400)
    p.add_argument("--full-time", type=float, default=5.0)
    a = p.parse_args(argv)
    for cid in a.cases:
        out = run_case(cid, a.workers, a.local_budget, a.local_time,
                       a.full_budget, a.full_time)
        print(json.dumps(out["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
