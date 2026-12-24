"""Evaluation setup helpers: methods lists, frozen wins, graph filters."""
import json
import math

from . import paths


def wilson(k, n, z=1.96):
    if n <= 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def _r21_wins():
    p = paths.R21_OUT / "acceptance_r21.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for mode, key in (("P0_h1", "P0_h1__main"),
                      ("P2_plan", "P2_plan__main"),
                      ("P5_online", "P5_online__main")):
        for dk, v in (d.get("results") or {}).get(key, {}).items():
            out[(mode, dk)] = set(v.get("seeds_won") or [])
    return out


def _filter_graph(gr, pred):
    edges = [e for e in gr.get("edges") or [] if pred(e)]
    nodes = gr.get("nodes") or []
    st = dict(gr.get("stats") or {})
    st["n_tactics"] = len(edges)
    st["n_hyperedges"] = len(edges)
    return {"deck_tag": gr.get("deck_tag"), "stats": st,
            "nodes": nodes, "edges": edges}


def _graphs(gr):
    return {
        "full": gr, "empty": _filter_graph(gr, lambda e: False),
        "win_only": _filter_graph(
            gr, lambda e: (e.get("n_win_sources") or 0) > 0),
        "failure_only": _filter_graph(
            gr, lambda e: (e.get("n_fail_sources") or 0) > 0),
        "balanced": _filter_graph(
            gr, lambda e: bool((e.get("conservation") or {}).get(
                "balanced"))),
        "cross": gr, "single": gr, "hyper": gr, "repair": gr,
    }
