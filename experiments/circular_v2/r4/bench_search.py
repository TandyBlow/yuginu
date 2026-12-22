"""Search-mode benchmarks, script-source comparison, and overhead probes."""
import json
import time
import tracemalloc

from ..goaless_probes import rss_kb
from ..native_duel import DuelSession, find_root
from .config import SearchConfig
from .coverage import visible_board_key
from .search import run_search


def _root_fingerprint(spec, cfg, root):
    s = DuelSession(spec, mode=cfg.pruning_mode, root=root, extended=True,
                    script_source=cfg.script_source, strict_scripts=True)
    try:
        ev = s.advance()
        p = ev["prompt"]
        from ..choice_filter import prompt_choices, p0_legal_choices
        from ..goaless_options import resolve_spec
        raw, _ = prompt_choices(p)
        legal, meta = p0_legal_choices(p, resolve_spec(spec, cfg.pruning_mode,
                                                       cfg.symmetry_prune()))
        return {"prompt": p["name"], "raw": len(raw),
                "legal": [c["label"] for c in legal],
                "raw_labels": [c["label"] for c in raw],
                "meta": meta,
                "scripts": [r for r in s.script_records if r["source"] != "inline"],
                "fallbacks": sorted(s.fallback_scripts),
                "source": s.script_source}
    finally:
        s.close()


def compare_script_sources(spec, root, budget=80, seed=7):
    root = root or find_root()
    out = {}
    for source in ("lua", "v2"):
        cfg = SearchConfig(script_source=source, search_algorithm="dfs",
                           action_order="default", node_budget=budget,
                           time_budget=60.0, seed=seed, resource_eval="light")
        fp = _root_fingerprint(spec, cfg, root)
        tracemalloc.start()
        t0 = time.perf_counter()
        res = run_search(spec, cfg, root=root)
        elapsed = time.perf_counter() - t0
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        s = res["summary"]
        boards = {visible_board_key(t.get("snapshot")) for t in res["result"]["terminals"]
                  if t.get("snapshot")}
        out[source] = {
            "config": cfg.as_dict(), "elapsed_sec": round(elapsed, 4),
            "search_elapsed_sec": s["stats"]["elapsed_sec"],
            "nodes": s["stats"]["nodes_explored"],
            "decisions": s["stats"]["decisions"],
            "coverage": s["coverage"],
            "boards": len(boards),
            "board_set_sha256": __import__("hashlib").sha256(
                json.dumps(sorted(boards), ensure_ascii=True).encode()).hexdigest(),
            "root": fp,
            "python_peak_kb": round(peak / 1024, 1),
            "python_retained_kb": round(cur / 1024, 1),
            "budget_hit": s["stats"]["budget"],
            "script_hashes": {r["path"]: r["sha256"] for r in fp["scripts"]},
            "script_bytes": sum(r.get("bytes", 0) for r in fp["scripts"]),
            "fallbacks": fp["fallbacks"],
        }
    lua_paths = set(out["lua"]["script_hashes"])
    v2_paths = set(out["v2"]["script_hashes"])
    out["diff"] = {
        "same_loaded_paths": lua_paths == v2_paths,
        "only_lua": sorted(lua_paths - v2_paths),
        "only_v2": sorted(v2_paths - lua_paths),
        "same_root_legal_actions": out["lua"]["root"]["legal"] == out["v2"]["root"]["legal"],
        "same_boards": out["lua"]["board_set_sha256"] == out["v2"]["board_set_sha256"],
        "same_script_source": out["lua"]["root"]["source"] == "lua"
                              and out["v2"]["root"]["source"] == "v2",
    }
    return out


def search_modes(spec, root, nodes=80):
    root = root or find_root()
    modes = {
        "pure": dict(collect_snapshots=False, resource_eval="none"),
        "state": dict(collect_snapshots=True, resource_eval="none"),
        "resource": dict(collect_snapshots=True, resource_eval="light"),
        "full": dict(collect_snapshots=True, resource_eval="full"),
    }
    out = {}
    for name, kw in modes.items():
        cfg = SearchConfig(node_budget=nodes, time_budget=60.0, **kw)
        t0 = time.perf_counter()
        res = run_search(spec, cfg, root=root)
        elapsed = time.perf_counter() - t0
        s = res["summary"]
        out[name] = {
            "config": cfg.as_dict(), "elapsed_sec": round(elapsed, 4),
            "nodes": s["stats"]["nodes_explored"],
            "decisions": s["stats"]["decisions"],
            "replay_sec": s["stats"].get("replay_sec"),
            "settle_sec": s["stats"].get("settle_sec"),
            "coverage": s["coverage"],
            "python_peak_kb": s["stats"].get("python_peak_kb"),
            "rss_kb": list(rss_kb()),
            "ca_peak": (s.get("ca") or {}).get("stable_peak"),
        }
    return out


def tracemalloc_overhead(spec, root, nodes=60):
    root = root or find_root()
    out = {}
    for label, enabled in (("off", False), ("on", True)):
        if enabled:
            tracemalloc.start()
        t0 = time.perf_counter()
        cfg = SearchConfig(node_budget=nodes, time_budget=60.0,
                           collect_snapshots=True, resource_eval="light")
        res = run_search(spec, cfg, root=root)
        elapsed = time.perf_counter() - t0
        cur, peak = tracemalloc.get_traced_memory() if enabled else (0, 0)
        if enabled:
            tracemalloc.stop()
        out[label] = {"elapsed_sec": round(elapsed, 4),
                      "peak_kb": round(peak / 1024, 1),
                      "retained_kb": round(cur / 1024, 1),
                      "nodes": res["summary"]["stats"]["nodes_explored"]}
    out["slowdown_ratio"] = round(out["on"]["elapsed_sec"] / max(1e-9, out["off"]["elapsed_sec"]), 3)
    return out


def json_overhead(spec, root, nodes=80):
    cfg = SearchConfig(node_budget=nodes, time_budget=60.0,
                       collect_snapshots=True, resource_eval="light")
    res = run_search(spec, cfg, root=root)
    terminals = res["result"]["terminals"]
    t0 = time.perf_counter()
    payload = json.dumps({"terminals": terminals}, ensure_ascii=False)
    dt = time.perf_counter() - t0
    t0 = time.perf_counter()
    json.loads(payload)
    load = time.perf_counter() - t0
    return {"terminals": len(terminals), "json_bytes": len(payload),
            "dumps_ms": round(dt * 1000, 3), "loads_ms": round(load * 1000, 3)}
