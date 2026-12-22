"""Multiprocessing dispatch and parallel-throughput probe."""
import multiprocessing
import time

from .config import SearchConfig
from .search import run_search


def _job(payload):
    spec, cfg_dict = payload
    cfg = SearchConfig(**cfg_dict)
    t0 = time.perf_counter()
    out = run_search(spec, cfg)
    return {"elapsed_sec": round(time.perf_counter() - t0, 4),
            "nodes": out["summary"]["stats"]["nodes_explored"],
            "boards": out["summary"]["coverage"]["distinct_visible_boards"]}


def parallel_probe(spec, workers=4, jobs=4, nodes=60, timeout=30.0):
    cfg = SearchConfig(node_budget=nodes, time_budget=timeout,
                       resource_eval="light", workers=1)
    payloads = [(dict(spec), cfg.as_dict()) for _ in range(jobs)]
    t0 = time.perf_counter()
    serial = [_job(p) for p in payloads[:1]]
    serial_wall = time.perf_counter() - t0
    t1 = time.perf_counter()
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=min(workers, jobs)) as pool:
        parts = pool.map(_job, payloads, chunksize=1)
    wall = time.perf_counter() - t1
    return {
        "workers": min(workers, jobs), "jobs": jobs, "nodes_per_job": nodes,
        "serial_one_job": serial[0], "serial_wall_sec": round(serial_wall, 3),
        "parallel_wall_sec": round(wall, 3),
        "worker_elapsed_sum": round(sum(p["elapsed_sec"] for p in parts), 3),
        "parallel_nodes": sum(p["nodes"] for p in parts),
        "serial_nodes": serial[0]["nodes"],
        "spawn_and_ipc_overhead_sec": round(
            wall - max(p["elapsed_sec"] for p in parts), 3),
        "parts": parts,
    }
