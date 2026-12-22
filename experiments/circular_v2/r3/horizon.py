"""Reachable-value horizons V_T, P_T, and settled pass-rollout checks."""
from ..native_duel import find_root
from .search_r3 import run_search
from .card_advantage import visible_ca, rank_label
from .trace_ca import trace_prefix
from .rollout import rollout_prefix

HORIZON_RANKS = {
    "own_mp_end": 1, "own_turn_end": 2, "opp_mp_end": 3,
    "opp_turn_end": 4, "next_own_turn": 5,
}


def _peak_le_rank(stable_by_rank, rank):
    vals = []
    for r, v in stable_by_rank.items():
        if int(r) <= rank and v.get("max") is not None:
            vals.append(v["max"])
    return max(vals) if vals else None


def potential_from_prefix(spec, prefix, budget=300, timeout=90.0, order="default",
                          root=None, max_turn=3):
    root = root or find_root()
    tr = trace_prefix(spec, prefix, root=root)
    start_ca = visible_ca(tr["final_snapshot"])
    spec2 = dict(spec)
    spec2["turn_limit"] = max(int(spec.get("turn_limit", 2)), max_turn)
    out = run_search(spec2, budget=budget, timeout=timeout, order=order,
                     root=root, start_prefix=prefix)
    hook = out["summary"]["ca_hook"]
    budget_hit = out["summary"]["stats"]["budget"]
    horizons = {}
    for name, rank in HORIZON_RANKS.items():
        v = _peak_le_rank(hook["stable_by_rank"], rank)
        horizons[name] = {
            "V_T": v,
            "P_T": None if v is None else v - start_ca["value"],
            "discovered_lower_bound": bool(budget_hit),
        }
    roll = rollout_prefix(spec, prefix, root=root, max_turns=max_turn)
    settled = {}
    for name, rec in roll["checkpoints"].items():
        settled[name] = {
            "value": rec["ca"]["value"],
            "delta_from_start": rec["ca"]["value"] - start_ca["value"],
        }
    return {
        "prefix_len": len(prefix), "start_ca": start_ca,
        "search": {
            "nodes": out["summary"]["stats"]["nodes_explored"],
            "budget": budget_hit,
            "stable_peak": hook["stable_peak"],
            "stable_by_rank": hook["stable_by_rank"],
            "terminals": out["summary"]["terminal_count"],
            "boards": out["summary"]["distinct_boards"],
            "label": "exhausted" if not budget_hit else "discovered_lower_bound",
        },
        "horizons": horizons,
        "rollout_settled": settled,
        "rollout_steps": roll["steps"],
        "rollout_final_prompt": roll["final_prompt"],
    }


def root_horizon_summary(hook_summary, initial_ca, budget_hit=True):
    out = {}
    for name, rank in HORIZON_RANKS.items():
        v = _peak_le_rank(hook_summary["stable_by_rank"], rank)
        out[name] = {
            "V_T": v,
            "P_T": None if v is None else v - initial_ca["value"],
            "discovered_lower_bound": bool(budget_hit),
            "search_exhausted": not bool(budget_hit),
        }
    return out
