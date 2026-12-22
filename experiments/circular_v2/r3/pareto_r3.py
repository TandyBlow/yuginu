"""Round-2 Pareto reproduction and dimension-removal comparison."""
import hashlib
from ..goaless_analysis import board_groups, board_sig, tactic_signature, dominates
from ..goaless_options import DIRECTION_KEYS
from ..resource_model import DIRECTIONS
from ..scenarios import make_scenario
from .search_r3 import run_search
from .card_advantage import visible_ca

REMOVE_KEYS = (
    "distinct_cards_accessed", "field_links", "restriction_count",
    "overlay_material_count", "normal_summon_available",
)


def _vectors(boards, keys):
    return [tuple(it["features"][k] * DIRECTIONS[k] for k in keys) for it in boards]


def _frontier_indices(vecs):
    out = []
    for i, v in enumerate(vecs):
        if not any(j != i and dominates(w, v) for j, w in enumerate(vecs)):
            out.append(i)
    return out


def _rank(vecs):
    if not vecs:
        return 0
    a = [list(map(float, r)) for r in vecs]
    nrow, ncol = len(a), len(a[0])
    rank = 0
    for c in range(ncol):
        piv = next((r for r in range(rank, nrow) if abs(a[r][c]) > 1e-12), None)
        if piv is None:
            continue
        a[rank], a[piv] = a[piv], a[rank]
        pv = a[rank][c]
        a[rank] = [x / pv for x in a[rank]]
        for r in range(nrow):
            if r != rank and abs(a[r][c]) > 1e-12:
                f = a[r][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[rank])]
        rank += 1
        if rank == nrow:
            break
    return rank


def _metrics(boards, keys, base_sigs=None, base_front=None):
    vecs = _vectors(boards, keys)
    fidx = _frontier_indices(vecs)
    sigs = [board_sig(it) for it in boards]
    hsigs = [hashlib.sha1(s.encode()).hexdigest()[:16] for s in sigs]
    fsigs = {hsigs[i] for i in fidx}
    out = {
        "dimensions": len(keys),
        "boards": len(boards),
        "frontier_size": len(fidx),
        "duplicate_vector_boards": len(vecs) - len(set(vecs)),
        "unique_resource_vectors": len(set(vecs)),
        "linear_rank": _rank(vecs),
        "tactic_signatures": len({tactic_signature(it) for it in boards}),
        "frontier_tactic_signatures": len({tactic_signature(boards[i]) for i in fidx}),
        "frontier_board_hashes": sorted(fsigs),
    }
    if base_sigs is not None:
        out["frontier_added_vs_baseline"] = len(fsigs - base_sigs)
        out["frontier_removed_vs_baseline"] = len(base_sigs - fsigs)
    if base_front is not None:
        out["baseline_frontier_kept"] = len(base_front & fsigs)
    return out


def _ca_summary(boards, base_front_sigs):
    vals = [visible_ca(it["snapshot"])["value"] for it in boards]
    hsigs = [hashlib.sha1(board_sig(it).encode()).hexdigest()[:16]
             for it in boards]
    mx = max(vals)
    mx_idx = [i for i, v in enumerate(vals) if v == mx]
    return {
        "initial_metric": "visible_ca",
        "distinct_values": sorted(set(vals)),
        "max": mx,
        "min": min(vals),
        "boards_at_max": len(mx_idx),
        "max_boards_in_round2_frontier": sum(
            1 for i in mx_idx if hsigs[i] in base_front_sigs),
        "frontier_boards_at_max": sum(
            1 for i in range(len(boards))
            if hsigs[i] in base_front_sigs and vals[i] == mx),
    }


def analyze_terminals(terminals):
    boards = list(board_groups(terminals).values())
    base_keys = tuple(DIRECTION_KEYS)
    base = _metrics(boards, base_keys)
    base_sigs = set(base["frontier_board_hashes"])
    removals = {}
    for k in REMOVE_KEYS:
        keys = tuple(x for x in base_keys if x != k)
        removals[k] = _metrics(boards, keys, base_sigs)
    kept = tuple(x for x in base_keys if x not in REMOVE_KEYS)
    removals["all_five"] = _metrics(boards, kept, base_sigs)
    return {
        "boards": len(boards),
        "baseline": {k: v for k, v in base.items()
                     if k != "frontier_board_hashes"},
        "removals": {k: {kk: vv for kk, vv in v.items()
                         if kk != "frontier_board_hashes"}
                     for k, v in removals.items()},
        "visible_ca": _ca_summary(boards, base_sigs),
    }


def run_pareto(budget=1500, timeout=120.0, root=None):
    spec = make_scenario(name="r3_pareto_repro")
    out = run_search(spec, budget=budget, timeout=timeout, order="default",
                     root=root, measure_memory=False)
    res = out["summary"]
    analysis = analyze_terminals(out["result"]["terminals"])
    analysis["repro"] = {
        "budget": budget, "nodes": res["stats"]["nodes_explored"],
        "terminals": res["terminal_count"],
        "boards": res["distinct_boards"],
        "pareto_frontier": analysis["baseline"]["frontier_size"],
        "budget_hit": res["stats"]["budget"],
    }
    return analysis
