"""Section 5-6: real-opening one-interference experiment (A/B/C/D)."""
from collections import Counter

from ..r4.coverage import visible_board_key
from ..r4.search import run_search
from .criteria import (best_terminal, classify_search, criteria_of,
                       resource_extension_of_best, terminal_summary)
from .interference_core import evaluate_interference_route
from .io_utils import item_cache


def _route_key(term):
    f = term.get("features") or {}
    c = criteria_of(f)
    return (int(c["extension"]), int(c["board"]), f.get("field_monsters", 0) +
            f.get("szone_count", 0), f.get("activation_count", 0),
            f.get("distinct_cards_accessed", 0), -(term.get("prefix_len") or 0))


def select_routes(terminals, max_routes=2):
    ordered = sorted(terminals, key=_route_key, reverse=True)
    out, seen_sha, seen_board = [], set(), set()
    for t in ordered:
        sha = t.get("prefix_sha256")
        bkey = visible_board_key(t.get("snapshot"))
        if sha in seen_sha:
            continue
        if out and bkey in seen_board:
            continue
        seen_sha.add(sha)
        seen_board.add(bkey)
        out.append(t)
        if len(out) >= max_routes:
            break
    return out


def run_opening(deck_name, spec, root, corpus, cfg, replan_nodes=8,
                replan_time=8.0, max_windows=6, max_options=2, max_routes=2):
    res = run_search(spec, cfg, root=root, corpus=corpus)["result"]
    terms = res.get("terminals", ())
    best = best_terminal(terms)
    routes = []
    for i, t in enumerate(select_routes(terms, max_routes=max_routes)):
        ev = evaluate_interference_route(
            spec, t["prefix"], cfg, root, corpus=corpus,
            max_windows=max_windows, max_options=max_options,
            replan_nodes=replan_nodes, replan_time=replan_time)
        routes.append({
            "route_index": i, "prefix_len": len(t["prefix"]),
            "prefix_sha256": t.get("prefix_sha256"),
            "baseline": terminal_summary(t),
            "interference": ev,
        })
    return {
        "deck": deck_name, "hand": list(spec.get("hand", ())),
        "seed": spec.get("seed"), "opp_hand": list(spec.get("opp_hand", ())),
        "baseline_status": classify_search(res["stats"], terms),
        "baseline_best": terminal_summary(best) if best else None,
        "baseline_counts": {k: sum(1 for t in terms
                                   if criteria_of(t.get("features")).get(k))
                            for k in ("touch", "extension",
                                      "resource_extension", "board")},
        "search": {"nodes": res["stats"].get("nodes_explored"),
                   "decisions": res["stats"].get("decisions"),
                   "elapsed_sec": res["stats"].get("elapsed_sec"),
                   "terminals": len(terms)},
        "routes": routes,
    }


def cached_opening(deck_name, idx, spec, root, corpus, cfg, cache_dir,
                   replan_nodes=8, replan_time=8.0, max_windows=6,
                   max_options=2, max_routes=2):
    key = ("opening", deck_name, idx, spec.get("seed"),
           tuple(spec.get("hand", ())), cfg.node_budget, cfg.time_budget,
           replan_nodes, replan_time, max_windows, max_options, max_routes)
    return item_cache(cache_dir, key, lambda: run_opening(
        deck_name, spec, root, corpus, cfg, replan_nodes=replan_nodes,
        replan_time=replan_time, max_windows=max_windows,
        max_options=max_options, max_routes=max_routes))


def _crit(norm):
    return (norm or {}).get("criteria") or {}


def summarize_opening(rec):
    rows, route_summaries = [], []
    for route in rec.get("routes", []):
        ev = route["interference"]
        meta = ev["meta"]
        rrows = ev["rows"]
        rows.extend(rrows)
        c_status = Counter()
        b_status = Counter()
        c_ext = c_board = b_ext = c_rext = b_rext = 0
        c_eval = b_eval = 0
        for r in rrows:
            if not r.get("ok"):
                continue
            rp = r.get("replan") or {}
            st = rp.get("status")
            st = st.get("primary") if isinstance(st, dict) else st
            if rp.get("ran"):
                c_status[st] += 1
                c_eval += 1
                cn = rp.get("norm") or {}
                c_ext += int(bool(_crit(cn).get("extension")))
                c_board += int(bool(_crit(cn).get("board")))
                c_rext += int(resource_extension_of_best(cn))
            fx = r.get("fixed") or {}
            if fx:
                b_eval += 1
                b_status[fx.get("fixed_status", "terminal_after")] += 1
                b_ext += int(bool(_crit(fx).get("extension")))
                b_rext += int(resource_extension_of_best(fx))
        route_summaries.append({
            "route_index": route["route_index"],
            "windows_total": meta.get("windows_total"),
            "windows_sampled": meta.get("windows_sampled"),
            "forced_windows": meta.get("forced_windows"),
            "options_total": meta.get("options_total"),
            "options_sampled": meta.get("options_sampled"),
            "rows": len(rrows),
            "apply_failures": sum(1 for r in rrows if not r.get("ok")),
            "c_status": dict(c_status), "c_evaluated": c_eval,
            "c_found_extension": c_ext, "c_found_resource_extension": c_rext,
            "c_found_board": c_board,
            "b_status": dict(b_status), "b_evaluated": b_eval,
            "b_found_extension": b_ext,
            "b_found_resource_extension": b_rext,
            "c_differs_from_b": sum(1 for r in rrows
                                    if r.get("c_differs_from_b")),
            "full_info": ev.get("full_info"),
            "public": ev.get("public"),
            "sensitive_windows_total": meta.get("blocked_at"),
        })
    c_ext = sum(r["c_found_extension"] for r in route_summaries)
    c_eval = sum(r["c_evaluated"] for r in route_summaries)
    b_ext = sum(r["b_found_extension"] for r in route_summaries)
    b_eval = sum(r["b_evaluated"] for r in route_summaries)
    c_rext = sum(r["c_found_resource_extension"] for r in route_summaries)
    b_rext = sum(r["b_found_resource_extension"] for r in route_summaries)
    return {
        "deck": rec.get("deck"), "seed": rec.get("seed"),
        "baseline_status": rec.get("baseline_status"),
        "baseline_best_criteria": (rec.get("baseline_best") or {}).get("criteria"),
        "baseline_best_activation": (rec.get("baseline_best") or {}).get(
            "activation_count"),
        "routes": route_summaries,
        "rows_total": len(rows),
        "c_evaluated": c_eval, "c_found_extension": c_ext,
        "c_found_resource_extension": c_rext,
        "c_found_rate": (c_ext / c_eval) if c_eval else None,
        "b_evaluated": b_eval, "b_found_extension": b_ext,
        "b_found_resource_extension": b_rext,
        "b_found_rate": (b_ext / b_eval) if b_eval else None,
    }
