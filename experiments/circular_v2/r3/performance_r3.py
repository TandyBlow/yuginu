"""Round-3 search performance/coverage matrix and strategy probes."""
import multiprocessing
import time

from ..goaless_analysis import board_groups, board_sig
from ..goaless_probes import memory_probe, parallel_probe, v2_static_probe
from .search_r3 import run_search, run_iterative_deepening, run_multistart

KEYS = (
    "order", "budget", "nodes", "unique_states", "terminals", "boards",
    "distinct_terminal_ca_vectors", "distinct_stable_ca_vectors",
    "stable_peak", "unstable_peak", "terminal_value_max", "terminal_value_min",
    "terminal_by_rank", "stable_by_rank", "pruned_duplicate_states",
    "pruned_cycles", "pruned_symmetry_options", "pruned_filler_options",
    "pruned_battle_options", "pruned_shuffle_options", "elapsed_sec",
)


def _compact(out):
    s = out["summary"]
    h = s["ca_hook"]
    row = {
        "order": s.get("order"), "budget": None,
        "nodes": s["stats"]["nodes_explored"],
        "unique_states": s["stats"]["unique_states"],
        "terminals": s["terminal_count"], "boards": s["distinct_boards"],
        "distinct_terminal_ca_vectors": s["distinct_terminal_ca_vectors"],
        "distinct_stable_ca_vectors": s["distinct_stable_ca_vectors"],
        "stable_peak": h["stable_peak"], "unstable_peak": h["unstable_peak"],
        "terminal_value_max": s["terminal_value_max"],
        "terminal_value_min": s["terminal_value_min"],
        "terminal_by_rank": s["terminal_by_rank"],
        "stable_by_rank": h["stable_by_rank"],
        "pruned_duplicate_states": s["stats"].get("pruned_duplicate_states", 0),
        "pruned_cycles": s["stats"].get("pruned_cycles", 0),
        "pruned_symmetry_options": s["stats"].get("pruned_symmetry_options", 0),
        "pruned_filler_options": s["stats"].get("pruned_filler_options", 0),
        "pruned_battle_options": s["stats"].get("pruned_battle_options", 0),
        "pruned_shuffle_options": s["stats"].get("pruned_shuffle_options", 0),
        "elapsed_sec": s["stats"]["elapsed_sec"],
        "budget_hit": s["stats"]["budget"],
    }
    return row


def _job(payload):
    spec, budget, order, timeout, root = payload
    out = run_search(spec, budget=budget, timeout=timeout, order=order,
                     root=root, measure_memory=False)
    row = _compact(out)
    row["budget"] = budget
    return row


def run_order_budget_matrix(spec, budgets=(200, 600, 1200),
                            orders=("default", "rotate"), timeout=120.0,
                            root=None, workers=4):
    jobs = [(dict(spec), b, o, timeout, root)
            for b in budgets for o in orders]
    t0 = time.perf_counter()
    if workers <= 1 or len(jobs) <= 1:
        rows = [_job(j) for j in jobs]
    else:
        ctx = multiprocessing.get_context("spawn")
        with ctx.Pool(processes=workers) as pool:
            rows = pool.map(_job, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 3)
    return {
        "rows": rows, "budgets": list(budgets), "orders": list(orders),
        "workers": workers, "wall_sec": wall,
        "worker_elapsed_sum": round(sum(r["elapsed_sec"] for r in rows), 3),
    }


def _hash_overlap(a, b):
    sa, sb = set(a), set(b)
    return {"a": len(sa), "b": len(sb), "intersection": len(sa & sb),
            "union": len(sa | sb)}


def state_cache_overlap(spec, budget=300, timeout=120.0, root=None):
    out = {}
    hashes = {}
    boards = {}
    for order in ("default", "rotate"):
        r = run_search(spec, budget=budget, timeout=timeout, order=order,
                       root=root, measure_memory=False)
        hashes[order] = r["result"]["all_hashes"]
        boards[order] = {board_sig(t) for t in r["result"]["terminals"]
                         if t.get("snapshot")}
    out["states_default_rotate"] = _hash_overlap(hashes["default"], hashes["rotate"])
    out["boards_default_rotate"] = _hash_overlap(boards["default"], boards["rotate"])
    return out


def _hook_peak(hooks):
    vals = [h.stable_peak["value"] for h in hooks if h.stable_peak is not None]
    return max(vals) if vals else None


def run_strategies(spec, budget=600, timeout=120.0, root=None,
                   do_parallel=True):
    out = {}
    itd = run_iterative_deepening(spec, budget=budget, timeout=timeout,
                                  order="rotate", root=root)
    out["iterative_deepening"] = {
        "iterations": itd["iterations"],
        "terminals_union": len(itd["terminals_union"]),
        "stable_peak": _hook_peak(itd["hooks"]),
    }
    ms = run_multistart(spec, budget=budget, timeout=timeout, root=root, depth=1)
    out["multistart"] = {
        "branches": ms["branches"],
        "terminals_union": len(ms["terminals_union"]),
        "stable_peak": _hook_peak(ms["hooks"]),
    }
    nov = run_search(spec, budget=budget, timeout=timeout, order="novelty",
                     root=root, measure_memory=False)
    out["novelty"] = _compact(nov)
    out["novelty"]["budget"] = budget
    rows = []
    for _ in range(2):
        r = run_search(spec, budget=min(300, budget), timeout=timeout,
                       order="default", root=root, measure_memory=False)
        row = _compact(r)
        row["budget"] = min(300, budget)
        rows.append(row)
    stable_rows = [{k: v for k, v in r.items() if k != "elapsed_sec"}
                   for r in rows]
    out["repeat_default"] = {
        "runs": rows,
        "same_metrics": stable_rows[0] == stable_rows[1],
    }
    out["memory"] = memory_probe(spec, nodes=60, timeout=60.0, root=root)
    out["v2_static"] = v2_static_probe(root)
    if do_parallel:
        out["parallel"] = parallel_probe(spec, total_nodes=240,
                                         timeout=90.0, root=root)
    return out


def exhaustive_small(root=None, orders=("default", "reverse")):
    from ..scenarios import make_scenario
    from ..card_data import CIRC, SIGMA
    spec = make_scenario(name="r3_small_exhaustive")
    spec.update({"hand": [CIRC], "deck": [SIGMA], "extra": [], "turn_limit": 1})
    out, sets = {}, {}
    for order in orders:
        r = run_search(spec, budget=50000, timeout=60.0, order=order,
                       root=root, measure_memory=False)
        s = r["summary"]
        sets[order] = {board_sig(t) for t in r["result"]["terminals"]
                       if t.get("snapshot")}
        out[order] = {
            "nodes": s["stats"]["nodes_explored"],
            "budget": s["stats"]["budget"],
            "boards": s["distinct_boards"],
            "terminals": s["terminal_count"],
            "stable_peak": s["ca_hook"]["stable_peak"],
        }
    base = next(iter(sets.values()))
    for order in orders:
        out[order]["missing_vs_first"] = len(base - sets[order])
        out[order]["extra_vs_first"] = len(sets[order] - base)
    return out


def upper_bounds(spec):
    own = len(spec.get("hand", ())) + len(spec.get("deck", ())) + len(spec.get("extra", ()))
    opp = len(spec.get("opp_hand", ())) + len(spec.get("opp_deck", ())) + len(spec.get("opp_extra", ()))
    return {
        "own_total_cards": own, "opp_total_cards": opp,
        "no_control_change_upper_bound": own,
        "universal_upper_bound": own + opp,
        "branch_and_bound_note": "trivial bounds far above observed CA; no state was pruned by B&B",
    }
