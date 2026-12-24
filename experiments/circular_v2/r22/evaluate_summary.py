"""Evaluation summaries and paired statistics."""
import json
import math

from . import graph as GR
from . import paths
from . import stats as ST
from .evaluate_setup import _graphs, _r21_wins, wilson


def _worker(args):
    from .evaluate import _run_method
    tag, seeds, methods, cfg = args
    db = json.loads((paths.OUT / "db" / f"{tag}.json").read_text(
        encoding="utf-8"))
    gr = GR.build_resource_graph(db["tactics"], tag)
    gset = _graphs(gr)
    r21wins = _r21_wins()
    recs = []
    for seed in seeds:
        for m in methods:
            try:
                r = _run_method(tag, seed, m, db, gset, cfg, r21wins)
            except Exception as e:
                r = {"win": False, "status": "exception",
                     "error": f"{type(e).__name__}: {e}"}
            recs.append(dict({"deck": tag, "seed": seed, "method": m}, **r))
    return recs


def summarize(records, methods):
    by = {}
    for r in records:
        k = r["method"]
        d = by.setdefault(k, {"n": 0, "wins": 0, "verified": 0,
                              "win_seeds": [], "statuses": {},
                              "not_applicable": 0, "elapsed_sum": 0.0,
                              "cross_traj_wins": 0})
        if r.get("win") is None:
            d["not_applicable"] += 1
            continue
        d["n"] += 1
        d["win_seeds"].append(r["seed"]) if r.get("win") else None
        d["wins"] += 1 if r.get("win") else 0
        d["verified"] += 1 if r.get("verified") else 0
        st = str(r.get("status"))
        d["statuses"][st] = d["statuses"].get(st, 0) + 1
        d["elapsed_sum"] += float(r.get("elapsed") or 0.0)
        if r.get("win") and r.get("provenance"):
            d["cross_traj_wins"] += 1
    for k, d in by.items():
        d["win_rate"] = round(d["wins"] / d["n"], 4) if d["n"] else None
        d["ci95"] = wilson(d["wins"], d["n"]) if d["n"] else None
        d["mean_elapsed"] = round(d["elapsed_sum"] / d["n"], 4) \
            if d["n"] else None
    paired = {}
    for i, a in enumerate(methods):
        for b in methods[i + 1:]:
            sa = set(by.get(a, {}).get("win_seeds") or [])
            sb = set(by.get(b, {}).get("win_seeds") or [])
            if not by.get(a, {}).get("n") or not by.get(b, {}).get("n"):
                continue
            ms = ST.mcnemar_from_sets(sa, sb)
            paired[f"{a}__vs__{b}"] = ms
    return {"methods": {k: {kk: vv for kk, vv in v.items()
                            if kk != "win_seeds"}
                        for k, v in by.items()},
            "paired": paired}


def _chunks(seeds, workers):
    if workers <= 1:
        return [list(seeds)]
    n = max(1, math.ceil(len(seeds) / (workers * 2)))
    return [list(seeds[i:i + n]) for i in range(0, len(seeds), n)]
