"""Per-deck tactic discovery and executable-tactic evaluation for R21."""
import json
import multiprocessing as mp
import time
from collections import Counter
from pathlib import Path

from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r20 import audit_common as AC
from ..r20 import discovery_worker as DW
from ..r20 import plan_runner
from . import library as L
from . import paths

TRAIN_SEEDS = tuple(range(20001, 20049))
_PROC = {}


def seed_task(task):
    cp = Path(task["cache_path"])
    if cp.exists() and not task.get("force"):
        return paths.read_json(cp)
    rec = DW.discover_task(dict(task, force=task.get("force", False)))
    return rec


def discover_deck(deck, opp, seeds=None, workers=12, budget=400,
                  time_limit=5.0, group="R21", force=False,
                  cache_dir=None):
    """Search each training seed with H1 and extract verified tactics."""
    t0 = time.perf_counter()
    seeds = list(seeds or TRAIN_SEEDS)
    deck_sha = paths.sha_file(deck)[:12]
    cdir = paths.ensure(cache_dir or (paths.CACHE / "discover" / deck_sha))
    tasks = []
    for seed in seeds:
        key = f"s{int(seed)}_b{int(budget)}_t{time_limit:.1f}.json"
        tasks.append({
            "cache_path": str(cdir / key), "self_deck": str(deck),
            "opp_deck": str(opp), "seed": int(seed), "group": group,
            "budget": int(budget), "time_limit": float(time_limit),
            "strategy": "train", "category": "train", "force": force})
    if workers <= 1:
        res = [seed_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool:
            res = list(pool.imap_unordered(seed_task, tasks, chunksize=1))
    res.sort(key=lambda r: r["seed"])
    tactics = [r["new_tactic"] for r in res if r.get("new_tactic")]
    out = {
        "deck": paths.rel(deck), "opp": paths.rel(opp),
        "seeds": len(seeds), "workers": workers,
        "budget": int(budget), "time_limit": float(time_limit),
        "wins": sum(1 for r in res if r.get("win")),
        "statuses": dict(Counter(r.get("status") for r in res)),
        "n_tactics": len(tactics),
        "tactics": tactics,
        "wins_by_seed": [r["seed"] for r in res if r.get("win")],
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    return out


def _lib_cached(library_path):
    key = str(library_path)
    if key not in _PROC:
        _PROC[key] = L.load_library(key)
    return _PROC[key]


def plan_eval_task(task):
    """Evaluate every matched tactic plan on one seed; cache per task key."""
    cp = None
    if task.get("cache_path"):
        cp = Path(task["cache_path"])
        if cp.exists():
            try:
                c = paths.read_json(cp)
                if c.get("cache_key") == task.get("cache_key"):
                    return c
            except Exception:
                pass
    corpus = shared_corpus_instance()
    lib = _lib_cached(task["library_path"])
    spec, meta = AC.build_spec(task["deck"], task["opp"], task["seed"])
    opening = [int(c) for c in meta["expected_self_opening"]] + \
        [int(meta["expected_next_draw_self"])]
    root = prefix_to_turn(spec, player=1, corpus=corpus).get("prefix") or []
    dc = Counter(int(c) for c in spec["deck"])
    ec = Counter(int(c) for c in spec["extra"])
    matched = L.match_tactics(opening, dc, ec, lib)
    rows, wins = [], []
    for t in matched[:int(task.get("max_tactics", 6))]:
        plan = {"plan_id": t["plan_id"], "tactic_id": t["tactic_id"],
                "ops": t["ops"]}
        try:
            r = plan_runner.run_plan(
                spec, plan, viewer=1, root_prefix=root, tier="T1",
                max_nodes=int(task.get("max_nodes", 200)),
                time_limit=float(task.get("time_limit", 4.0)),
                corpus=corpus)
            ok = bool(r.get("ok"))
            rows.append({"tactic_id": t["tactic_id"], "ok": ok,
                         "status": r.get("status"),
                         "failure_class": r.get("failure_class")})
            if ok:
                wins.append(t["tactic_id"])
        except Exception as exc:
            rows.append({"tactic_id": t["tactic_id"], "ok": False,
                         "status": "ERROR", "error": str(exc)})
    rec = {"cache_key": task.get("cache_key"), "seed": task["seed"],
           "opening_hand": opening, "n_matched": len(matched),
           "tried": rows, "winning_tactics": wins}
    if cp is not None:
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(rec, ensure_ascii=False, default=str),
                      encoding="utf-8")
    return rec


def executable_tactics(deck, opp, seeds, library_path, workers=12,
                       max_tactics=6, cache_dir=None):
    """Return the set of library tactics with >=1 verified T1 plan win."""
    t0 = time.perf_counter()
    lib = L.load_library(library_path)
    lib_sha = paths.sha_obj([{"tactic_id": t["tactic_id"], "ops": t["ops"]}
                             for t in lib])
    cdir = paths.ensure(cache_dir or (paths.CACHE / "exec_eval"))
    tasks = []
    for seed in seeds:
        key = paths.cache_key({
            "deck": paths.sha_file(deck), "opp": paths.sha_file(opp),
            "seed": int(seed), "lib": lib_sha, "max_tactics": max_tactics,
            "max_nodes": 200, "time_limit": 4.0})
        tasks.append({
            "deck": str(deck), "opp": str(opp), "seed": int(seed),
            "library_path": str(library_path), "max_tactics": max_tactics,
            "cache_key": key, "cache_path": str(cdir / f"{key[:20]}.json")})
    if workers <= 1:
        res = [plan_eval_task(t) for t in tasks]
    else:
        pending, res = [], []
        for t in tasks:
            if Path(t["cache_path"]).exists():
                try:
                    c = paths.read_json(t["cache_path"])
                    if c.get("cache_key") == t["cache_key"]:
                        res.append(c)
                        continue
                except Exception:
                    pass
            pending.append(t)
        if pending:
            ctx = mp.get_context("spawn")
            with ctx.Pool(processes=workers) as pool:
                res += list(pool.imap_unordered(plan_eval_task, pending,
                                                chunksize=1))
    wins = Counter()
    for r in res:
        for tid in r.get("winning_tactics") or []:
            wins[tid] += 1
    return {
        "deck": paths.rel(deck), "n_seeds": len(seeds),
        "seeds_with_match": sum(1 for r in res if r.get("n_matched")),
        "seeds_with_plan_win": sum(1 for r in res if r.get("winning_tactics")),
        "winning_tactics": dict(wins),
        "executable_ids": sorted(wins),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def merge_libraries(*libs):
    seen, out = set(), []
    for lib in libs:
        for t in lib or []:
            tid = t.get("tactic_id")
            if tid in seen:
                continue
            seen.add(tid)
            out.append(t)
    return out
