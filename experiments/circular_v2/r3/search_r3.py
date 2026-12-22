"""Round-3 search wrapper: CA evidence, strategies and coverage metrics."""
import time
import tracemalloc

from ..goaless_search import explore_goaless
from ..goaless_analysis import board_sig
from ..goaless_engine import drive_prefix2
from ..goaless_options import resolve_spec
from ..replay import make_entry
from ..native_duel import find_root
from .orders import make_order_fn
from .ca_hook import CAHook
from .card_advantage import visible_ca, time_rank, rank_label
from .resource_vectors import vector_of, ca_vector

FEATURE_KEYS = (
    "hand_count", "hand_net", "hand_codes", "field_monsters", "field_codes",
    "field_links", "field_xyz", "szone_count", "szone_codes",
    "overlay_material_count", "overlay_codes", "grave_count", "grave_codes",
    "removed_count", "removed_codes", "extra_count", "extra_codes",
    "normal_summon_available", "normal_summon_used", "lp", "lp_cost",
    "restriction_count", "activated", "activation_count", "draw_count",
    "search_count", "mill_count", "revive_count", "extra_summon_count",
    "hand_summon_count", "overlay_attach_count", "overlay_detach_count",
    "opponent_hand_lost", "opponent_field_lost", "negated_effects",
    "distinct_cards_accessed", "distinct_cards_moved", "dynamic_effects_total",
)


def _features(t):
    f = t.get("features") or {}
    return {k: f.get(k) for k in FEATURE_KEYS}


def _order_for(name):
    if name in ("rotate", "novelty"):
        return make_order_fn(name)
    return None


def summarize(res, hook, spec):
    stats = dict(res["stats"])
    initial = res.get("initial")
    init_ca = visible_ca(initial) if initial else None
    terms = res["terminals"]
    term_rows, sigs, vecs = [], set(), set()
    for t in terms:
        snap = t.get("snapshot")
        if snap is None:
            continue
        ca = visible_ca(snap)
        sig = board_sig(t)
        sigs.add(sig)
        vec = tuple(sorted(ca_vector(ca).items()))
        vecs.add(vec)
        term_rows.append({
            "state_hash": t.get("state_hash"), "depth": t.get("depth"),
            "prefix_len": t.get("prefix_len"), "termination": t.get("termination"),
            "value": ca["value"], "rank": time_rank(snap),
            "rank_name": rank_label(time_rank(snap)), "ca": ca,
            "vector": vector_of(snap), "features": _features(t),
            "turn": snap["turn_count"], "turn_player": snap["turn_player"],
            "phase": snap["phase"],
        })
        if len(term_rows) > 4000:
            break
    hook_sum = hook.summary()
    stable_vecs = {tuple(sorted(ca_vector(s["ca"]).items())) for s in hook.stable_states}
    return {
        "stats": stats,
        "initial_ca": init_ca,
        "terminal_count": len(terms),
        "distinct_boards": len(sigs),
        "distinct_terminal_ca_vectors": len(vecs),
        "distinct_stable_ca_vectors": len(stable_vecs),
        "terminal_value_max": max((r["value"] for r in term_rows), default=None),
        "terminal_value_min": min((r["value"] for r in term_rows), default=None),
        "terminal_by_rank": _by_rank(term_rows),
        "ca_hook": hook_sum,
        "terminals": term_rows,
    }


def _by_rank(rows):
    out = {}
    for r in rows:
        b = out.setdefault(r["rank"], {"count": 0, "max": None, "min": None})
        b["count"] += 1
        b["max"] = r["value"] if b["max"] is None else max(b["max"], r["value"])
        b["min"] = r["value"] if b["min"] is None else min(b["min"], r["value"])
    return out


def run_search(spec, budget=800, timeout=120.0, order="default", order_fn=None,
               root=None, corpus=None, start_prefix=None, initial_snap=None,
               max_depth=200, track_unstable=False, measure_memory=False,
               symmetry_prune=None, dedup=True, mode="optimized"):
    root = root or find_root()
    if order_fn is None:
        order_fn = _order_for(order)
    hook = CAHook(track_unstable=track_unstable)
    res = explore_goaless(
        spec, mode=mode, max_nodes=budget, timeout=timeout, max_depth=max_depth,
        order=order, root=root, corpus=corpus, collect_snapshots=True,
        measure_memory=measure_memory, dedup_states=dedup,
        symmetry_prune=symmetry_prune, start_prefix=start_prefix,
        initial_snap=initial_snap, order_fn=order_fn, state_hook=hook)
    summary = summarize(res, hook, spec)
    summary["order"] = order
    return {"result": res, "hook": hook, "summary": summary}


def run_iterative_deepening(spec, budget=600, depths=(6, 12, 24, 48, 96, 200),
                            timeout=120.0, order="rotate", root=None):
    root = root or find_root()
    remaining = budget
    merged_terms, hooks = [], []
    rows = []
    for depth in depths:
        if remaining <= 0:
            break
        cap = max(1, budget // len(depths))
        cap = min(remaining, cap)
        out = run_search(spec, budget=cap, timeout=timeout, order=order,
                         root=root, max_depth=depth, measure_memory=False)
        used = out["summary"]["stats"]["nodes_explored"]
        remaining -= used
        rows.append({"max_depth": depth, "cap": cap, "nodes": used,
                     "budget": out["summary"]["stats"]["budget"],
                     "boards": out["summary"]["distinct_boards"],
                     "stable_peak": out["summary"]["ca_hook"]["stable_peak"],
                     "terminal_count": out["summary"]["terminal_count"]})
        # keep per-iteration summary plus merge hooks loosely by concatenating states
        merged_terms.extend(out["result"]["terminals"])
        hooks.append(out["hook"])
        if not out["summary"]["stats"]["budget"]:
            remaining = max(remaining, cap - used)
    return {"iterations": rows, "terminals_union": merged_terms,
            "hooks": hooks, "budget_total": budget,
            "remaining_budget": remaining}


def split_root_branches(spec, root=None, depth=1):
    root = root or find_root()
    work_spec = resolve_spec(spec, "optimized")
    res = drive_prefix2(work_spec, "optimized", [], root=root, keep_live=False)
    nodes = [([], res)]
    for _ in range(depth):
        nxt = []
        for prefix, r in nodes:
            if r["status"] != "decision":
                nxt.append((prefix, r))
                continue
            for ch in r["choices"]:
                pre = r["prefix"] + [make_entry(ch, r["prompt"])]
                rr = drive_prefix2(work_spec, "optimized", pre, root=root,
                                   keep_live=False)
                nxt.append((pre, rr))
        nodes = nxt
    return [{"prefix": p, "status": r["status"]} for p, r in nodes]


def run_multistart(spec, budget=800, orders=("default", "rotate", "label", "reverse"),
                   timeout=120.0, root=None, depth=1):
    root = root or find_root()
    branches = split_root_branches(spec, root=root, depth=depth)
    branches = [b for b in branches if b["status"] == "decision"] or branches
    per = max(1, budget // max(1, len(branches)))
    rows, terms, hooks = [], [], []
    for idx, b in enumerate(branches):
        order = orders[idx % len(orders)]
        out = run_search(spec, budget=per, timeout=timeout, order=order,
                         root=root, start_prefix=b["prefix"],
                         measure_memory=False)
        rows.append({"branch": idx, "prefix_len": len(b["prefix"]),
                     "order": order, "nodes": out["summary"]["stats"]["nodes_explored"],
                     "boards": out["summary"]["distinct_boards"],
                     "stable_peak": out["summary"]["ca_hook"]["stable_peak"],
                     "budget": out["summary"]["stats"]["budget"]})
        terms.extend(out["result"]["terminals"])
        hooks.append(out["hook"])
    return {"branches": rows, "terminals_union": terms, "hooks": hooks,
            "budget": budget, "per_branch_budget": per}
