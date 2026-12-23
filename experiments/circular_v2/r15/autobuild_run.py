"""Run R15 exact reference ranking and independent budgeted autobuild."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
import random
import time

from . import common
from .autobuild_core import (ALL_DECKS, DECK_SIZE, CAP, POOL, OPPONENT,
                             HAND_SIZE, HORIZON, LP, SELF_POLICY,
                             OPP_POLICY, eval_exact_reference, eval_interval,
                             starts, to_counts)
from .autobuild_search import local_search, mixed_search
from .autobuild_analysis import analyze

CHUNK = 50
SEEDS = (1, 2, 3, 4, 5)


def _ref_chunk(decks):
    return [eval_exact_reference(d) for d in decks]


def _start_job(payload):
    name, start_deck, seed, diag = payload
    t0 = time.perf_counter()
    initial = eval_interval(start_deck)
    ls = local_search(start_deck, max_steps=8, paired_diag=diag,
                      diag_seed=seed * 17)
    mx = mixed_search(tuple(ls["final"]), seed=seed,
                      n2=16, n3=16, prune_budget=80, max_rounds=2)
    return {
        "start_name": name, "seed": seed, "start_deck": list(start_deck),
        "initial_W": initial["L"],
        "single_stage": ls, "mixed_stage": mx,
        "final": mx["final"], "final_W": mx["W"],
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def run_reference(out_dir=None, workers=None, force=False, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    cache_dir = common.ensure_dir(common.CACHE_DIR)
    chunks = [ALL_DECKS[i:i + CHUNK] for i in range(0, len(ALL_DECKS), CHUNK)]
    workers = workers or min(8, os.cpu_count() or 4)
    rows = []
    t0 = time.perf_counter()
    todo = []
    for ci, chunk in enumerate(chunks):
        path = cache_dir / ("autobuild_ref_chunk_%03d.json" % ci)
        if path.exists() and not force:
            rows.extend(common.read_json(path))
        else:
            todo.append((ci, chunk, path))
    if todo:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_ref_chunk, ch): (ci, path)
                    for ci, ch, path in todo}
            for fut in as_completed(futs):
                ci, path = futs[fut]
                part = fut.result()
                common.write_json(path, part)
                rows.extend(part)
                if verbose:
                    print("reference chunk %d done (%d rows)" % (ci, len(part)))
    rows.sort(key=lambda r: (-r["W"], r["deck"]))
    elapsed = round(time.perf_counter() - t0, 3)
    if verbose:
        print("reference rows=%d top_W=%.6f elapsed=%.2fs" %
              (len(rows), rows[0]["W"], elapsed))
    return rows, elapsed


def run(workers=None, seeds=SEEDS, force=False, verbose=True, out_dir=None):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t_all = time.perf_counter()
    rows, ref_elapsed = run_reference(force=force, verbose=verbose,
                                      workers=workers)
    pool_workers = workers or min(8, os.cpu_count() or 4)
    payloads = []
    for name, deck in sorted(starts().items()):
        payloads.append((name, deck, 0, True))
    for seed in seeds:
        rnd = random.Random(seed)
        deck = ALL_DECKS[rnd.randrange(len(ALL_DECKS))]
        payloads.append(("random_seed_%d" % seed, deck, seed, False))
    t_b = time.perf_counter()
    jobs = []
    with ProcessPoolExecutor(max_workers=pool_workers) as ex:
        futs = [ex.submit(_start_job, p) for p in payloads]
        for fut in as_completed(futs):
            job = fut.result()
            jobs.append(job)
            if verbose:
                print("builder %-18s seed=%d init=%.4f final=%.4f" %
                      (job["start_name"], job["seed"], job["initial_W"],
                       job["final_W"]))
    jobs.sort(key=lambda j: (j["start_name"], j["seed"]))
    builder_elapsed = round(time.perf_counter() - t_b, 3)
    exact_by_deck = {tuple(r["deck"]): r["W"] for r in rows}
    analysis = analyze(rows, jobs, exact_by_deck)
    total_elapsed = round(time.perf_counter() - t_all, 3)
    out = {
        "schema": "r15_autobuild_v1",
        "config": {
            "pool": list(POOL), "deck_size": DECK_SIZE, "cap": CAP,
            "opponent": OPPONENT, "hand_size": HAND_SIZE,
            "horizon": HORIZON, "lp": LP,
            "self_policy": SELF_POLICY, "opp_policy": OPP_POLICY,
            "legal_decks": len(ALL_DECKS),
            "objective": "maximize W=P(self win within horizon); no diversity "
                         "reward, no duplicate penalty, no card strength table",
        },
        "reference_rows": len(rows),
        "reference_top_rows": rows[:30],
        "reference_elapsed_sec": ref_elapsed,
        "builder_elapsed_sec": builder_elapsed,
        "total_elapsed_sec": total_elapsed,
        "jobs": jobs,
        "analysis": analysis,
    }
    common.write_json(out_dir / "autobuild.json", out)
    return out
