"""Small probes for memory, V2 static data, and parallel throughput."""
import ctypes
from ctypes import wintypes
import json
import sqlite3
import time
from pathlib import Path

from .card_data import NINE_PATHS
from .goaless_search import explore_goaless
from .goaless_parallel import parallel_explore


class _ProcMem(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def rss_kb():
    try:
        k32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcMem), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        pm = _ProcMem()
        pm.cb = ctypes.sizeof(_ProcMem)
        ok = psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(),
                                        ctypes.byref(pm), pm.cb)
        return (int(pm.WorkingSetSize // 1024), int(pm.PeakWorkingSetSize // 1024)) if ok else (None, None)
    except Exception:
        return (None, None)


def v2_static_probe(root):
    dbp = Path(root) / "script_model/_out/v2.sqlite3"
    if not dbp.exists():
        return {"available": False}
    db = sqlite3.connect(f"file:{dbp}?mode=ro", uri=True)
    out = {"available": True, "scripts": {}}
    try:
        for path in sorted(NINE_PATHS):
            row = db.execute("select status, json from v2_script where path=?", (path,)).fetchone()
            if row is None:
                out["scripts"][path] = {"found": False}
                continue
            status, js = row
            text = js or ""
            out["scripts"][path] = {
                "found": True, "status": status, "bytes": len(text),
                "has_functions": '"functions"' in text,
                "has_top_body": '"top_body"' in text,
                "has_effects": '"effects"' in text,
                "set_count_limit_mentions": text.count("SetCountLimit"),
            }
    finally:
        db.close()
    out["note"] = ("V2 JSON keeps per-effect bodies; SetCountLimit/hard once-per-turn "
                   "markers are present as static text for downstream search hints")
    return out


def memory_probe(spec, nodes=60, timeout=60.0, root=None):
    before, peak_before = rss_kb()
    t0 = time.perf_counter()
    res = explore_goaless(spec, mode="optimized", max_nodes=nodes, timeout=timeout,
                          root=root, collect_snapshots=True, measure_memory=True)
    elapsed = time.perf_counter() - t0
    after, peak_after = rss_kb()
    return {
        "rss_before_kb": before, "rss_after_kb": after,
        "rss_peak_before_kb": peak_before, "rss_peak_after_kb": peak_after,
        "rss_peak_delta_kb": (peak_after - peak_before) if peak_before and peak_after else None,
        "python_peak_kb": res["stats"]["python_peak_kb"],
        "python_retained_kb": res["stats"]["python_retained_kb"],
        "nodes": res["stats"]["nodes_explored"], "elapsed_sec": round(elapsed, 3),
        "engine_state_save_restore_api": False,
        "note": "ocgcore exports no save/restore/clone; each node replays a prefix or reuses one live session",
    }


def parallel_probe(spec, total_nodes=600, timeout=90.0, root=None):
    t0 = time.perf_counter()
    serial = explore_goaless(spec, mode="optimized", max_nodes=total_nodes,
                             timeout=timeout, root=root, collect_snapshots=True,
                             measure_memory=False)
    serial_wall = time.perf_counter() - t0
    t1 = time.perf_counter()
    par = parallel_explore(spec, total_nodes=total_nodes, timeout=timeout, workers=4)
    par_wall = time.perf_counter() - t1
    merged = par["merged"]
    s_nodes = serial["stats"]["nodes_explored"]
    p_nodes = merged["stats"]["nodes_explored"]
    return {
        "budget_nodes": total_nodes,
        "serial": {"wall_sec": round(serial_wall, 3), "nodes": s_nodes,
                   "terms": len(serial["terminals"])},
        "parallel": {"wall_sec": round(par_wall, 3), "nodes": p_nodes,
                     "terms": len(merged["terminals"]), "workers": merged["stats"]["workers"],
                     "root_choices": par["root_choices"],
                     "tasks": par.get("tasks"),
                     "per_worker_nodes": merged["stats"]["per_worker_nodes"],
                     "worker_elapsed_sum": merged["stats"]["worker_elapsed_sum"]},
        "throughput": {
            "serial_nodes_per_sec": round(s_nodes / serial_wall, 2) if serial_wall else None,
            "parallel_nodes_per_sec": round(p_nodes / par_wall, 2) if par_wall else None,
        },
    }
