"""Experiment A: targetless search with persisted config, seed, trace, state."""
import hashlib
from pathlib import Path

from ..r4.search import run_search
from ..r5.io_utils import save_json, to_jsonable
from .core import ensure_results, r6_cfg, read_json, sha256_file, write_json
from .incremental import snapshot_state
from .inputs import build_runs


def _prefix_sha(prefix):
    raw = __import__("json").dumps(prefix, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def compact_terminal(t):
    snap = t.get("snapshot")
    return {
        "state_hash": t.get("state_hash"),
        "termination": t.get("termination"),
        "terminations": t.get("terminations"),
        "reason": t.get("reason"), "depth": t.get("depth"),
        "prefix_len": t.get("prefix_len"),
        "prefix_sha256": t.get("prefix_sha256"),
        "prefix": to_jsonable(t.get("prefix") or []),
        "prompt": t.get("prompt"), "auto": t.get("auto"),
        "available_actions": to_jsonable(t.get("available_actions") or []),
        "features": to_jsonable(t.get("features") or {}),
        "state": snapshot_state(snap) if snap is not None else None,
    }


def run_one(root, corpus, run, cfg, out_dir):
    res = run_search(run["spec"], cfg, root=root, corpus=corpus)["result"]
    terms = [compact_terminal(t) for t in res.get("terminals", ())]
    data = {
        "schema": "r6_search_a_run_v1",
        "key": run["key"], "group": run["group"], "deck": run["deck"],
        "note": run["note"], "hand": run["hand"], "seed": run["seed"],
        "config": cfg.as_dict(),
        "spec": to_jsonable(run["spec"]),
        "stats": to_jsonable(res.get("stats") or {}),
        "root_hash": res.get("root_hash"),
        "terminals_count": len(terms),
        "terminals": terms,
        "acceptance_loaded": False,
    }
    path = out_dir / f"{run['key']}.json"
    save_json(path, data)
    return {"key": run["key"], "group": run["group"], "deck": run["deck"],
            "hand": run["hand"], "seed": run["seed"],
            "path": str(path.relative_to(out_dir.parent)),
            "sha256": sha256_file(path), "bytes": path.stat().st_size,
            "stats": {k: res.get("stats", {}).get(k) for k in
                      ("nodes_explored", "decisions", "elapsed_sec",
                       "terminals", "budget", "blocked_states", "error_states")},
            "terminals_count": len(terms)}


def run_search_a(root, corpus, results_dir=None, keys=None, cfg=None):
    results_dir = Path(results_dir or ensure_results())
    out_dir = results_dir / "search_a"
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = cfg or r6_cfg(node_budget=300, time_budget=30.0)
    runs = build_runs(root)
    if keys:
        runs = [r for r in runs if r["key"] in set(keys)]
    index = {"schema": "r6_search_a_index_v1",
             "config": cfg.as_dict(), "runs": [], "acceptance_loaded": False,
             "note": "targetless search artifacts; acceptance evaluator reads these after freeze"}
    for run in runs:
        rec = run_one(root, corpus, run, cfg, out_dir)
        index["runs"].append(rec)
        print(f"[A] {run['key']}: nodes={rec['stats']['nodes_explored']} "
              f"terms={rec['terminals_count']} sec={rec['stats']['elapsed_sec']}")
    idx_path = results_dir / "search_a_index.json"
    index["index"] = write_json(idx_path, index)
    return index


def verify_frozen(results_dir=None, index_path=None):
    """Return index plus sha check; call before loading acceptance cases."""
    results_dir = Path(results_dir or ensure_results())
    index = read_json(index_path or results_dir / "search_a_index.json")
    bad = []
    for rec in index.get("runs", ()):
        p = results_dir / rec["path"]
        if not p.exists() or sha256_file(p) != rec["sha256"]:
            bad.append(rec["key"])
    index["hash_ok"] = not bad
    index["hash_bad"] = bad
    return index


if __name__ == "__main__":
    import sys
    from ..native_duel import find_root
    from .card_overlay import make_overlay_corpus
    root = find_root()
    corpus = make_overlay_corpus(root=root)
    try:
        keys = sys.argv[1:] or None
        out = run_search_a(root, corpus, keys=keys)
        print("runs", len(out["runs"]), "index", out["index"])
    finally:
        corpus.close()
