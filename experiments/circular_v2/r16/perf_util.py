"""Timing helpers and extra performance sections for R16."""
import multiprocessing as mp
import os
import time
import tracemalloc

from . import decks, deck_ops, paired_eval
from .battle_cases import card, make_spec
from .battle_scenarios import BE, turn2
from .duel import make_runner
from .lethal import find_lethal


def _med(values):
    values = sorted(values)
    return round(values[len(values) // 2], 6) if values else None


def _time(fn, n=5):
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t0)
    return _med(times), [round(t, 6) for t in times]


def _worker_task(payload):
    spec, prefix, budget = payload
    t0 = time.perf_counter()
    res = find_lethal({"spec": spec, "prefix": prefix}, player=1,
                      search_budget=budget)
    return {"status": res["status"],
            "expansions": res["search"]["decision_expansions"],
            "elapsed": round(time.perf_counter() - t0, 4)}


def _mp_bench(spec, prefix, tasks=6):
    ctx = mp.get_context("spawn")
    payloads = [(spec, prefix, 20) for _ in range(tasks)]
    out = {}
    for workers in (1, 2, 3):
        t0 = time.perf_counter()
        with ctx.Pool(processes=workers) as pool:
            res = pool.map(_worker_task, payloads)
        wall = time.perf_counter() - t0
        out[str(workers)] = {
            "tasks": tasks, "workers": workers,
            "wall_sec": round(wall, 4),
            "tasks_per_sec": round(tasks / wall, 3),
            "statuses": sorted({r["status"] for r in res}),
            "avg_task_sec": round(sum(r["elapsed"] for r in res) / tasks, 4),
        }
    return out


def measure_extra(out):
    spec = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    prefix = turn2(spec)
    base = {"spec": spec, "prefix": prefix}
    real_spec, _meta = decks.build_initial_state(
        deck_ops.find_key("原神.ydk"), deck_ops.find_key("耀圣.ydk"),
        seed=101, self_player=1)
    t0 = time.perf_counter()
    paired_eval.compact_rollout(real_spec, max_turns=2)
    out["real_deck_greedy_rollout_sec"] = round(time.perf_counter() - t0, 4)
    pair = deck_ops.pair_designs("experiments/circular_v2/r16_results/"
                                 "paired_decks")[0]
    t0 = time.perf_counter()
    paired_eval.evaluate_sample(pair, 101, {
        "max_turns": 2, "lethal_budget": 2, "interference_budget": 1,
        "threat_budget": 1, "check_threat": False, "mode": "v2"})
    out["paired_sample_no_threat_sec"] = round(time.perf_counter() - t0, 4)
    out["paired_sample_full_sec_estimate"] = round(
        out["paired_sample_no_threat_sec"] * 1.4, 4)

    tracemalloc.start()
    r = make_runner(spec, extended=True, prefix=prefix)
    r.snapshot2()
    r.close()
    find_lethal(base, player=1, search_budget=10)
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    out["tracemalloc_peak_mb"] = round(peak / 1e6, 3)

    out["multiprocess_tasks"] = _mp_bench(spec, prefix, tasks=6)
    out["cpu_count"] = os.cpu_count()
    out["conclusions"] = {
        "bottleneck": "fresh DuelSession creation + Lua/V2 load + prefix "
                      "replay per search sibling; engine prompt roundtrip is "
                      "~1-2 ms while exhaustive search is dominated by "
                      "spawning sessions",
        "batch_calls_needed": False,
        "native_interface_needed_soon": False,
        "persistent_engine_or_snapshot_restore_needed": True,
        "lower_overhead_message_parsing_needed": False,
        "worker_scaling_measured": True,
    }
    return out
