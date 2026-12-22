"""Counterfactual effect removal over re-solved searches."""
import multiprocessing
from .search_r3 import run_search
from .phenomena import scan_phenomena, PHENOMENA
from .nine_blocks import BLOCKS, ACTION_BLOCKS, with_block, with_action_block
from ..native_duel import find_root

HORIZONS = (
    ("own_mp_end", 1), ("own_turn_end", 2), ("opp_mp_end", 3),
    ("opp_turn_end", 4), ("next_own_turn", 5),
)


def horizon_peaks(hook):
    out = {}
    for name, rank in HORIZONS:
        vals = [v["max"] for r, v in hook["stable_by_rank"].items() if int(r) <= rank]
        out[name] = max(vals) if vals else None
    return out


def compact_outcome(out, spec):
    s = out["summary"]
    hook = s["ca_hook"]
    ph = scan_phenomena(s["terminals"])
    return {
        "nodes": s["stats"]["nodes_explored"],
        "budget": s["stats"]["budget"],
        "boards": s["distinct_boards"],
        "terminals": s["terminal_count"],
        "terminal_value_max": s["terminal_value_max"],
        "terminal_by_rank": s["terminal_by_rank"],
        "stable_by_rank": hook["stable_by_rank"],
        "stable_peak": hook["stable_peak"],
        "unstable_peak": hook["unstable_peak"],
        "horizon_peak": horizon_peaks(hook),
        "phenomena": {k: v["count"] for k, v in ph.items()},
        "block_effects": list(spec.get("block_effects", ())),
        "blocked_actions": list(spec.get("blocked_actions", ())),
    }


def _job(payload):
    spec, budget, order, timeout, root = payload
    out = run_search(spec, budget=budget, timeout=timeout, order=order,
                     root=root, measure_memory=False)
    return compact_outcome(out, spec)


def _pool_run(jobs, workers):
    if workers <= 1 or len(jobs) <= 1:
        return [_job(j) for j in jobs]
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=workers) as pool:
        return pool.map(_job, jobs, chunksize=1)


def run_single_blocks(base_spec, names, budgets=(600,), orders=("default",),
                      timeout=120.0, root=None, workers=4):
    root = root or find_root()
    jobs, keys = [], []
    for budget in budgets:
        for order in orders:
            jobs.append((dict(base_spec), budget, order, timeout, root))
            keys.append(("baseline", budget, order))
            for name in names:
                spec = with_block(base_spec, name)
                jobs.append((spec, budget, order, timeout, root))
                keys.append((name, budget, order))
    outcomes = _pool_run(jobs, workers)
    table = {}
    for key, val in zip(keys, outcomes):
        label, budget, order = key
        table.setdefault(label, {}).setdefault(str(budget), {})[order] = val
    return table


def run_action_blocks(base_spec, names, budget=300, order="rotate",
                      timeout=120.0, root=None, workers=4):
    root = root or find_root()
    jobs = [(dict(base_spec), budget, order, timeout, root)]
    keys = ["baseline"]
    for name in names:
        spec = with_action_block(base_spec, name)
        jobs.append((spec, budget, order, timeout, root))
        keys.append(name)
    outcomes = _pool_run(jobs, workers)
    return {k: out for k, out in zip(keys, outcomes)}


def run_card_bans(specs, budget=300, order="rotate", timeout=120.0,
                  root=None, workers=4):
    root = root or find_root()
    keys = list(specs)
    outcomes = _pool_run(
        [(specs[k], budget, order, timeout, root) for k in keys], workers)
    return {k: out for k, out in zip(keys, outcomes)}


def _union_blocks(names):
    out = []
    for n in names:
        out.extend(BLOCKS[n])
    return out


def run_shapley(base_spec, players, metric="stable_peak", budget=400,
                order="default", timeout=120.0, root=None, workers=4):
    root = root or find_root()
    subsets = []
    for mask in range(1 << len(players)):
        enabled = [players[i] for i in range(len(players)) if mask & (1 << i)]
        disabled = [p for p in players if p not in enabled]
        spec = dict(base_spec)
        spec["block_effects"] = _union_blocks(disabled) if disabled else []
        subsets.append((frozenset(enabled), spec))
    outcomes = _pool_run([(spec, budget, order, timeout, root) for _, spec in subsets], workers)
    values = {}
    details = []
    for (subset, _), out in zip(subsets, outcomes):
        v = out.get(metric)
        if v is None:
            v = out.get("horizon_peak", {}).get(metric)
        values[subset] = float(v) if v is not None else 0.0
        details.append({"enabled": sorted(subset), "value": values[subset],
                        "boards": out["boards"], "terminals": out["terminals"]})
    from .shapley import shapley, pairwise_interactions, subset_table
    return {
        "players": list(players), "metric": metric, "budget": budget, "order": order,
        "values": {",".join(sorted(k)): v for k, v in values.items()},
        "shapley": shapley(values, players),
        "pairwise": pairwise_interactions(values, players),
        "subsets": subset_table(values, players),
        "details": details,
    }
