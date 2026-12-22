"""Multi-order search ensembles and merged CA coverage summaries."""
from ..goaless_analysis import board_sig
from .search_r3 import run_search
from .card_advantage import visible_ca, time_rank
from .resource_vectors import vector_of, ca_vector


def _merge_term_rows(rows):
    seen, out = set(), []
    for row in rows:
        key = (row.get("state_hash"), row.get("value"), row.get("prefix_len"))
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def _merge_hook_summaries(summaries):
    stable_by_rank = {}
    stable_peak = None
    unstable_peak = None
    best = {}
    worst = {}
    for s in summaries:
        stable_peak = s["stable_peak"] if stable_peak is None else max(stable_peak, s["stable_peak"])
        if s["unstable_peak"] is not None:
            unstable_peak = s["unstable_peak"] if unstable_peak is None else max(unstable_peak, s["unstable_peak"])
        for rank, v in s["stable_by_rank"].items():
            b = stable_by_rank.setdefault(int(rank), {"count": 0, "max": None, "min": None})
            b["count"] += v["count"]
            b["max"] = v["max"] if b["max"] is None else max(b["max"], v["max"])
            b["min"] = v["min"] if b["min"] is None else min(b["min"], v["min"])
        for rank, item in s["best_by_rank"].items():
            cur = best.get(rank)
            if cur is None or item["value"] > cur["value"]:
                best[rank] = item
        for rank, item in s["worst_by_rank"].items():
            cur = worst.get(rank)
            if cur is None or item["value"] < cur["value"]:
                worst[rank] = item
    return {
        "stable_count": sum(s["stable_count"] for s in summaries),
        "unstable_count": sum(s["unstable_count"] for s in summaries),
        "stable_peak": stable_peak, "unstable_peak": unstable_peak,
        "stable_by_rank": stable_by_rank, "best_by_rank": best,
        "worst_by_rank": worst,
    }


def run_ensemble(spec, budget=1200, orders=("default", "rotate"), timeout=120.0,
                 root=None, track_unstable=False):
    per = max(1, budget // len(orders))
    parts, raw_terms, rows = [], [], []
    boards = set()
    vecs = set()
    for order in orders:
        out = run_search(spec, budget=per, timeout=timeout, order=order,
                         root=root, track_unstable=track_unstable,
                         measure_memory=False)
        parts.append({"order": order, "summary": out["summary"], "result": out["result"]})
        rows.extend(out["summary"]["terminals"])
        raw_terms.extend(out["result"]["terminals"])
        for t in out["result"]["terminals"]:
            if t.get("snapshot") is not None:
                boards.add(board_sig(t))
    merged_rows = _merge_term_rows(rows)
    for r in merged_rows:
        vecs.add(tuple(sorted(ca_vector(r["ca"]).items())))
    by_rank = {}
    for r in merged_rows:
        b = by_rank.setdefault(r["rank"], {"count": 0, "max": None, "min": None})
        b["count"] += 1
        b["max"] = r["value"] if b["max"] is None else max(b["max"], r["value"])
        b["min"] = r["value"] if b["min"] is None else min(b["min"], r["value"])
    hook = _merge_hook_summaries([p["summary"]["ca_hook"] for p in parts])
    return {
        "budget": budget, "per_order_budget": per, "orders": list(orders),
        "per_order": [{"order": p["order"], "budget": per,
                       "nodes": p["summary"]["stats"]["nodes_explored"],
                       "boards": p["summary"]["distinct_boards"],
                       "terminals": p["summary"]["terminal_count"],
                       "value_max": p["summary"]["terminal_value_max"],
                       "budget_hit": p["summary"]["stats"]["budget"]}
                      for p in parts],
        "nodes": sum(p["summary"]["stats"]["nodes_explored"] for p in parts),
        "distinct_boards": len(boards),
        "terminal_count": len(merged_rows),
        "distinct_terminal_ca_vectors": len(vecs),
        "terminal_by_rank": by_rank,
        "terminal_value_max": max((r["value"] for r in merged_rows), default=None),
        "ca_hook": hook,
        "terminals": merged_rows,
        "raw_terminals": raw_terms,
    }
