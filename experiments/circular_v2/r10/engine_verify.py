"""Independent paired real-engine opening verification (held-out seeds)."""
import csv
import json
import time
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import specs, validation
from . import loader, routes as R, semantics_r10, verify_summary as VS

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "engine_verify"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"
FULL_GOAL = R.FULL
CONFIG = {"goal": "r10_full_goal_v1", "max_routes": 8,
          "max_expansions": 1000, "time_limit": 5.0,
          "algorithm": "greedy", "heuristic": "goal_count"}


def _load_decks():
    data = json.loads(REOPT.read_text(encoding="utf-8"))
    c = data["candidates"]
    names = [n for n in ("original", "program_r9", "expanded_full",
                         "corrected_consistency") if n in c]
    return names, {n: {int(k): int(v) for k, v in c[n]["main_counts"].items()}
                   for n in names}


def _freeze(names, decks, seeds, path, extras):
    obj = {"schema": "r10_engine_verify_freeze_v1",
           "decks": {n: {"counts": {str(k): int(v) for k, v in
                                    sorted(decks[n].items())},
                         "deck_hash": specs.deck_hash({
                             "main": [c for c, v in sorted(decks[n].items())
                                      for _ in range(int(v))],
                             "extra": extras[n]})}
                     for n in names},
           "config": CONFIG, "goal": FULL_GOAL,
           "seeds": [int(s) for s in seeds],
           "routes_version": "r10_corrected_plus_discovered"}
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("decks") != obj["decks"] or old.get("seeds") != obj["seeds"]:
            raise ValueError("freeze mismatch: do not change frozen decks/seeds")
    else:
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    return obj


def _eval_one(sp, goal, routes_by_goal, tactics, src, facts):
    rec = validation.evaluate_opening(
        sp, goal, routes_by_goal, tactics, src, facts,
        goal_name="full", max_routes=CONFIG["max_routes"],
        max_expansions=CONFIG["max_expansions"],
        time_limit=CONFIG["time_limit"])
    return rec


def _compact_rec(deck, seed, rec):
    return {
        "deck": deck, "seed": int(seed), "hand": rec.get("hand"),
        "math_any": bool(rec.get("math_any")),
        "math_feasible_routes": rec.get("math_feasible_routes"),
        "fixed_verified": bool(rec.get("fixed_verified")),
        "replan_verified": bool(rec.get("replan_verified")),
        "alternative_found_by_replan": bool(rec.get("alternative_found_by_replan")),
        "outcome": rec.get("outcome"),
        "fixed_attempts": [{"status": a.get("status"),
                            "failure": a.get("failure"),
                            "assignment": a.get("assignment")}
                           for a in (rec.get("fixed_attempts") or ())],
        "replan": (None if rec.get("replan") is None else {
            "status": rec["replan"].get("status"),
            "failure": rec["replan"].get("failure"),
            "goal_missing": rec["replan"].get("goal_missing")}),
        "engines_verified": bool(rec.get("fixed_verified") or
                                 rec.get("replan_verified")),
    }


def run(out_dir=None, seeds=None, dev_seeds=None, checkpoint_every=10):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    names, decks = _load_decks()
    seeds = list(seeds if seeds is not None else range(900000, 900300))
    freeze_path = out_dir / "freeze_r10.json"
    world = loader.load_world(apply_semantics=True, include_r10=True)
    extras = {n: (world["original_extra"] if n == "original"
                  else world["extra"]) for n in names}
    _freeze(names, decks, seeds, freeze_path, extras)
    semantics_r10.apply()
    src = SemanticSource("raw_lua_only")
    tactics = {tid: rec["tactic"] for tid, rec in world["tactics"].items()}
    for r in world["routes"]:
        tactics.setdefault(r.get("route_id"), r.get("tactic"))
        tactics.setdefault(r.get("tactic_id"), r.get("tactic"))
    progress = out_dir / "progress.jsonl"
    done = {}
    if progress.exists():
        for line in progress.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done[(r["deck"], r["seed"])] = r
    goal = FULL_GOAL
    t0 = time.perf_counter()
    facts_cache = {}
    new_since = 0
    for n in names:
        extra = world["original_extra"] if n == "original" else world["extra"]
        routes = R.routes_for_goal(world["routes"], world["goals"]["full"],
                                   extra_codes=extra)
        rb = {"full": routes}
        for seed in seeds:
            if (n, seed) in done:
                continue
            sp = specs.opening_from_counts(decks[n], extra, seed)
            key = tuple(sorted(core.semantic_scope(sp)))
            if key not in facts_cache:
                facts_cache[key] = src.load_all(list(key))
            rec = _eval_one(sp, goal, rb, tactics, src, facts_cache[key])
            crec = _compact_rec(n, seed, rec)
            done[(n, seed)] = crec
            with progress.open("a", encoding="utf-8") as f:
                f.write(json.dumps(crec, ensure_ascii=False) + "\n")
            new_since += 1
            if checkpoint_every and new_since % checkpoint_every == 0:
                pass
    all_recs = [done[(n, s)] for n in names for s in seeds if (n, s) in done]
    summary = VS.summarize(names, seeds, done, all_recs)
    result = {"schema": "r10_engine_verify_v1",
              "freeze": json.loads(freeze_path.read_text(encoding="utf-8")),
              "config": CONFIG, "seeds": [int(s) for s in seeds],
              "decks": names, "summary": summary,
              "elapsed_sec": round(time.perf_counter() - t0, 3),
              "records": all_recs}
    path = out_dir / "engine_verify.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    _write_csv(out_dir / "engine_verify.csv", all_recs)
    src.close()
    return result, path


def _write_csv(path, recs):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["deck", "seed", "math_any", "math_routes",
                    "fixed_verified", "replan_verified", "outcome", "hand"])
        for r in recs:
            w.writerow([r["deck"], r["seed"], r["math_any"],
                        ";".join(r.get("math_feasible_routes") or ()),
                        r["fixed_verified"], r["replan_verified"],
                        r["outcome"],
                        " ".join(str(x) for x in r.get("hand") or ())])


def run_dev(out_dir=None, seeds=range(700000, 700004)):
    return run(out_dir=out_dir or (OUT / "dev"), seeds=seeds)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=900000)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--dev", action="store_true")
    args = ap.parse_args()
    if args.dev:
        seeds = range(700000, 700000 + args.n)
        r, p = run(out_dir=OUT / "dev", seeds=seeds)
    else:
        seeds = range(args.start, args.start + args.n)
        r, p = run(seeds=seeds)
    print(json.dumps({"path": str(p), "elapsed": r["elapsed_sec"],
                      "summary": r["summary"]}))
