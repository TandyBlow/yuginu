"""Experiment sections for goal-less search and resource modeling."""
from .card_data import CIRC, NINE, NINE_NAMES, DAL, SPLASH, HEAT, RIBO, LAP
from .scenarios import make_scenario
from .goaless_search import explore_goaless
from .goaless_analysis import (board_groups, pareto, feature_ranges,
                               interference_summary, summarize_removal, board_sig)
from .goaless_parallel import run_jobs


def search_summary(res):
    st = dict(res["stats"])
    boards = list(board_groups(res["terminals"]).values())
    p = pareto(boards)
    return {
        "stats": st,
        "terminal_count": len(res["terminals"]),
        "board_count": len(boards),
        "pareto_frontier_size": p["frontier_size"],
        "dominated_count": len(p["dominated"]),
        "feature_ranges": feature_ranges(boards),
        "interference": interference_summary(boards),
        "top_level_status": "exhausted" if not st["budget"] else "budget_exhausted",
        "budget_hit": st["budget"],
    }


def run_budget_series(spec, budgets, timeout=120.0, root=None):
    rows, largest = [], None
    for nodes in budgets:
        res = explore_goaless(spec, mode="optimized", max_nodes=nodes,
                              timeout=timeout, root=root, collect_snapshots=True,
                              measure_memory=True)
        row = search_summary(res)
        row["budget_nodes"] = nodes
        rows.append(row)
        largest = (res, nodes)
    return rows, largest


def _job(spec, **kwargs):
    base = {"mode": "optimized", "timeout": 60.0, "collect_snapshots": True,
            "measure_memory": False}
    base.update(kwargs)
    return (dict(spec), base)


def run_removal_matrix(root=None, budget=300, workers=4):
    base_spec = make_scenario()
    jobs = [_job(base_spec, max_nodes=budget)]
    for rem in NINE:
        spec = make_scenario(name=f"goaless_remove_{rem}", remove=rem)
        jobs.append(_job(spec, max_nodes=budget))
    results = run_jobs(jobs, workers=workers)
    base_res = results[0]
    base_sum = search_summary(base_res)
    rows = []
    for idx, rem in enumerate(NINE):
        spec = make_scenario(name=f"goaless_remove_{rem}", remove=rem)
        res = results[idx + 1]
        row = {
            "card_id": rem, "card": NINE_NAMES[rem],
            "removed_from": ("initial_hand" if rem == CIRC else
                             ("extra_deck" if rem in {DAL, SPLASH, HEAT, RIBO, LAP}
                              else "main_deck")),
            "initial_hand": spec["hand"], "initial_deck": spec["deck"],
            "initial_extra": spec["extra"],
            "search": search_summary(res),
            "comparison": summarize_removal(res["terminals"], base_res["terminals"]),
        }
        rows.append(row)
    return {"baseline": {"budget_nodes": budget, "summary": base_sum},
            "removals": rows}


def run_interference_matrix(root=None, budget=300, workers=3):
    specs = [("passive", make_scenario(opp="passive")),
             ("send", make_scenario(opp="send")),
             ("negate", make_scenario(opp="negate"))]
    jobs = [_job(s, max_nodes=budget) for _, s in specs]
    results = run_jobs(jobs, workers=workers)
    out = {}
    for (name, spec), res in zip(specs, results):
        out[name] = {
            "opponent_setup": {
                "opp_hand": spec["opp_hand"], "opp_mzone": spec["opp_mzone"],
                "opp_szone": spec["opp_szone"], "opp_policy": spec["opp_policy"],
            },
            "summary": search_summary(res),
            "conditional_note": "results are conditional on this fixed opponent setup; no probabilities assigned",
        }
    return out


def collect_small_scenarios():
    from .scenarios import make_scenario as mk
    from .card_data import SIGMA, DIA, RIBO

    def spec(ov):
        s = mk()
        s.update(ov)
        return s
    return {
        "T1": spec({"hand": [CIRC], "deck": [SIGMA], "extra": [], "turn_limit": 1}),
        "T3": spec({"hand": [SIGMA], "deck": [DIA], "extra": [RIBO], "turn_limit": 1}),
    }


def verify_modes(root=None):
    from .goaless_analysis import board_sig
    out = {}
    for name, spec in collect_small_scenarios().items():
        rows = {}
        for tag, mode, sym, dedup in (
            ("conservative", "conservative", False, False),
            ("conservative_dedup", "conservative", False, True),
            ("optimized", "optimized", {"unselect": True, "position": False, "place": False}, True),
            ("optimized_position_place", "optimized", True, True),
        ):
            r = explore_goaless(spec, mode=mode, symmetry_prune=sym, dedup_states=dedup,
                                max_nodes=50000, timeout=120, root=root,
                                collect_snapshots=True, measure_memory=False)
            sigs = {board_sig(t) for t in r["terminals"] if t.get("snapshot")}
            rows[tag] = {"stats": r["stats"], "boards": sigs}
        base = rows["conservative"]["boards"]
        out[name] = {}
        for tag, row in rows.items():
            out[name][tag] = {
                "nodes": row["stats"]["nodes_explored"],
                "elapsed_sec": row["stats"]["elapsed_sec"],
                "boards": len(row["boards"]),
                "missing_vs_conservative": len(base - row["boards"]),
                "extra_vs_conservative": len(row["boards"] - base),
                "pruned_duplicate_states": row["stats"]["pruned_duplicate_states"],
                "pruned_symmetry_options": row["stats"]["pruned_symmetry_options"],
                "budget": row["stats"]["budget"],
            }
    orders = {}
    spec = collect_small_scenarios()["T3"]
    order_sets = {}
    for order in ("default", "natural", "reverse", "label"):
        r = explore_goaless(spec, mode="optimized", max_nodes=50000, timeout=120,
                            order=order, root=root, collect_snapshots=True,
                            measure_memory=False)
        order_sets[order] = {board_sig(t) for t in r["terminals"] if t.get("snapshot")}
        orders[order] = {"nodes": r["stats"]["nodes_explored"],
                         "boards": len(order_sets[order])}
    base = order_sets["default"]
    for order in orders:
        orders[order]["diff_vs_default"] = [len(base - order_sets[order]),
                                            len(order_sets[order] - base)]
    out["order_stability_T3"] = orders
    return out


def run_order_diversity(spec, root=None, nodes=800, orders=("default", "label", "reverse")):
    rows = {}
    sig_sets = {}
    for order in orders:
        res = explore_goaless(spec, mode="optimized", max_nodes=nodes, timeout=120.0,
                              order=order, root=root, collect_snapshots=True,
                              measure_memory=False)
        boards = list(board_groups(res["terminals"]).values())
        sig_sets[order] = {board_sig(t) for t in boards if t.get("snapshot")}
        fr = feature_ranges(boards)
        rows[order] = {
            "nodes": res["stats"]["nodes_explored"],
            "elapsed_sec": res["stats"]["elapsed_sec"],
            "boards": len(boards),
            "frontier_size": pareto(boards)["frontier_size"],
            "budget": res["stats"]["budget"],
            "draw_count_max": fr.get("draw_count", {}).get("max"),
            "draw_boards": sum(1 for t in boards
                               if t.get("features") and t["features"]["draw_count"] > 0),
            "lp_values": fr.get("lp", {}).get("values"),
            "negated_edges_max": fr.get("negated_effects", {}).get("max"),
            "opponent_hand_lost_max": fr.get("opponent_hand_lost", {}).get("max"),
            "field_monsters_max": fr.get("field_monsters", {}).get("max"),
            "overlay_material_max": fr.get("overlay_material_count", {}).get("max"),
            "field_links_max": fr.get("field_links", {}).get("max"),
            "hand_count_max": fr.get("hand_count", {}).get("max"),
        }
    base = sig_sets.get("default", set())
    for order in rows:
        rows[order]["boards_missing_vs_default"] = len(base - sig_sets[order])
        rows[order]["boards_new_vs_default"] = len(sig_sets[order] - base)
    return {"budget_nodes": nodes, "orders": rows}
