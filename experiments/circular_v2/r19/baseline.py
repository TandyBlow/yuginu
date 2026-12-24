"""CLI and summaries for the P0 natural random-opening baseline."""
import argparse
import json
import multiprocessing as mp
import time
from collections import Counter

from . import baseline_core as BC
from . import paths


def _cache_path(task):
    return paths.CACHE / "baseline" / (
        f"{task['deck_key']}__seed{task['seed']}__b{task['budget']}"
        f"__t{task['time_limit']}.json")


def _wrapped(task):
    cp = _cache_path(task)
    if cp.exists() and not task.get("force"):
        return paths.read_json(cp)
    rec = BC.run_sample(task)
    rec["category"] = BC.classify(rec)
    paths.write_json(cp, rec)
    return rec


def _tasks(decks, seeds, budget, time_limit):
    return [{"deck_key": d, "seed": s, "budget": budget,
             "time_limit": time_limit} for d in decks for s in seeds]


def run_baseline(decks=None, samples=30, start_seed=1, budget=120,
                 time_limit=15.0, workers=8, force=False, tag="b120"):
    decks = decks or list(BC.BASE_DECKS)
    seeds = list(range(start_seed, start_seed + samples))
    tasks = _tasks(decks, seeds, budget, time_limit)
    t0 = time.perf_counter()
    for t in tasks:
        t["force"] = force
    if workers <= 1:
        recs = [_wrapped(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool:
            recs = list(pool.imap_unordered(_wrapped, tasks, chunksize=1))
    recs.sort(key=lambda r: (r["deck_key"], r["seed"]))
    summary = summarize(recs)
    out = {"budget": budget, "time_limit": time_limit, "tag": tag,
           "n": len(recs), "summary": summary, "records": recs,
           "elapsed_sec": round(time.perf_counter() - t0, 2)}
    paths.write_json(paths.OUT / "baseline.json", out)
    rows = []
    for r in recs:
        rows.append({
            "deck_key": r["deck_key"], "seed": r["seed"],
            "category": r["category"], "status": r["search"]["status"],
            "found": r["search"]["found"], "replay_ok": r["search"]["replay_ok"],
            "route_len": r["search"]["route_len"],
            "expansions": r["search"]["expansions"],
            "engine_steps": r["search"]["engine_steps"],
            "search_sec": r["search"]["elapsed_sec"],
            "first_action": (r["search"]["first_own_action"] or {}).get("canon"),
            "policy_greedy": r["policy_greedy"]["status"],
            "policy_belief": r["policy_belief_root"]["status"],
            "deterministic": r["deterministic"]["route_is_deterministic"],
            "opening_hand": " ".join(str(x) for x in r["opening_hand"]),
        })
    paths.write_csv(paths.OUT / "baseline.csv", rows)
    paths.write_json(paths.OUT / "baseline_summary.json", {
        "budget": budget, "time_limit": time_limit, "tag": tag,
        "n": len(recs), "summary": summary,
        "elapsed_sec": out["elapsed_sec"]})
    return {"summary": summary, "n": len(recs),
            "elapsed_sec": out["elapsed_sec"]}


def summarize(recs):
    out = {}
    for deck in sorted(set(r["deck_key"] for r in recs)):
        rs = [r for r in recs if r["deck_key"] == deck]
        n = len(rs)
        cats = Counter(r["category"] for r in rs)
        conf = cats["win_confirmed"]
        unknown = n - conf - cats["proven_no_win"]
        pol0 = Counter(r["policy_greedy"]["status"] for r in rs)
        pol1 = Counter(r["policy_belief_root"]["status"] for r in rs)
        det = sum(1 for r in rs
                  if r["deterministic"]["route_is_deterministic"])
        out[deck] = {
            "n": n, "categories": dict(cats),
            "modeA_found_rate": round(conf / n, 4) if n else 0.0,
            "modeA_found_ci95": paths.wilson(conf, n),
            "modeA_unknown_frac": round(unknown / n, 4) if n else 0.0,
            "modeA_win_interval": [round(conf / n, 4),
                                   round((conf + unknown) / n, 4)] if n else [0, 0],
            "mean_expansions": round(
                sum((r["search"]["expansions"] or 0) for r in rs) / n, 1),
            "mean_search_sec": round(
                sum(r["search"]["elapsed_sec"] for r in rs) / n, 3),
            "mean_engine_steps": round(
                sum((r["search"]["engine_steps"] or 0) for r in rs) / n, 1),
            "modeB_greedy_status": dict(pol0),
            "modeB_greedy_win": sum(1 for r in rs
                                    if r["policy_greedy"]["win"] is not None
                                    and r["policy_greedy"]["win"]["status"] == "WIN_SELF"),
            "modeB_belief_status": dict(pol1),
            "modeB_belief_win": sum(
                1 for r in rs if r["policy_belief_root"]["status"] == "WIN_SELF"
                or (r["policy_belief_root"]["win"] or {}).get("status") == "WIN_SELF"),
            "modeC_deterministic_routes": det,
            "modeC_deterministic_of_found": round(det / conf, 4) if conf else 0.0,
        }
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--decks", nargs="+", default=None)
    p.add_argument("--samples", type=int, default=30)
    p.add_argument("--start-seed", type=int, default=1)
    p.add_argument("--budget", type=int, default=120)
    p.add_argument("--time-limit", type=float, default=15.0)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--force", action="store_true")
    p.add_argument("--tag", default="b120")
    a = p.parse_args(argv)
    print(json.dumps(run_baseline(
        decks=a.decks, samples=a.samples, start_seed=a.start_seed,
        budget=a.budget, time_limit=a.time_limit, workers=a.workers,
        force=a.force, tag=a.tag), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
