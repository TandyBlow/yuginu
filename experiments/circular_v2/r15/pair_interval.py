"""Interval difference bounds for paired comparisons and shared-state tightening."""
from . import common
from .interval_core import solve_interval
from .interval_deck import evaluate_interval_deck
from .ref_scenario_defs import FIXED
from .ref_scenarios import _fixed_state
from .ref_solver import value_of_state
from .state_equiv import canonical_state


def basic_difference_bounds(L0, U0, L1, U1):
    return max(-1.0, L1 - U0), min(1.0, U1 - L0)


def shared_state_tightened_bounds(L0, U0, L1, U1, merged_fraction):
    """Intersect basic bounds with |Delta| <= P(non-merged) under coupling.

    On every coupled trajectory that reaches an equivalent state (same
    canonical state and ordered decks), future outcomes are identical, so
    its contribution to Delta is exactly 0; the remaining mass 1-f has
    difference in [-1, 1].
    """
    lo, hi = basic_difference_bounds(L0, U0, L1, U1)
    cap = max(0.0, 1.0 - float(merged_fraction))
    return max(lo, -cap), min(hi, cap)


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    ex_path = out_dir / "paired_exact.json"
    ex = common.read_json(ex_path)
    cfg = ex["config"]
    deck0 = {"burn2": 1, "res": 2, "starter": 1, "big": 1}
    deck1 = {"burn2": 1, "res": 2, "big": 1, "draw2": 1}
    opp = {"res": 1, "neg": 1, "big": 1}
    exact_delta = ex["exact_delta_winprob"]
    frac = ex["merged_fraction"]
    full0 = evaluate_interval_deck(deck0, opp, hand_size=2, horizon=2, lp=2000,
                                   self_rule="greedy", opp_rule="greedy",
                                   budget_nodes=None)
    full1 = evaluate_interval_deck(deck1, opp, hand_size=2, horizon=2, lp=2000,
                                   self_rule="greedy", opp_rule="greedy",
                                   budget_nodes=None)
    rows = []
    for f in (0.0, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0):
        b0 = 0 if f == 0 else max(1, int(full0["nodes_used"] * f))
        b1 = 0 if f == 0 else max(1, int(full1["nodes_used"] * f))
        r0 = evaluate_interval_deck(deck0, opp, hand_size=2, horizon=2,
                                    lp=2000, self_rule="greedy",
                                    opp_rule="greedy", budget_nodes=b0)
        r1 = evaluate_interval_deck(deck1, opp, hand_size=2, horizon=2,
                                    lp=2000, self_rule="greedy",
                                    opp_rule="greedy", budget_nodes=b1)
        lo, hi = basic_difference_bounds(r0["L"], r0["U"], r1["L"], r1["U"])
        slo, shi = shared_state_tightened_bounds(r0["L"], r0["U"], r1["L"],
                                                 r1["U"], frac)
        rows.append({
            "fraction": f, "budget0": b0, "budget1": b1,
            "deck0_bounds": [r0["L"], r0["U"]],
            "deck1_bounds": [r1["L"], r1["U"]],
            "basic_diff_bounds": [round(lo, 10), round(hi, 10)],
            "basic_width": round(hi - lo, 10),
            "shared_refined_diff_bounds": [round(slo, 10), round(shi, 10)],
            "shared_refined_width": round(shi - slo, 10),
            "contains_exact_delta": slo - 1e-8 <= exact_delta <= shi + 1e-8,
        })
    # fixed-state shared-state proof: states differing only by inert GY card
    sc = next(x for x in FIXED if x["name"] == "special_victory")
    base = _fixed_state(sc)
    from dataclasses import replace
    from ..r14.vgame_state import freeze
    s0 = replace(base, gy=(freeze({"starter": 1}), freeze({})))
    s1 = replace(base, gy=(freeze({"draw2": 1}), freeze({})))
    w0 = value_of_state(s0, "greedy", "greedy")[0]
    w1 = value_of_state(s1, "greedy", "greedy")[0]
    iv0 = solve_interval(s0, "greedy", "greedy", budget_nodes=0)
    iv1 = solve_interval(s1, "greedy", "greedy", budget_nodes=0)
    fixed_equiv = {
        "canonical_states_equal": canonical_state(s0) == canonical_state(s1),
        "exact_W_equal": abs(w0 - w1) < 1e-12,
        "exact_difference_bounds": [0.0, 0.0] if canonical_state(s0) ==
        canonical_state(s1) else None,
        "zero_budget_basic_bounds": [round(max(-1.0, iv1["L"] - iv0["U"]), 6),
                                     round(min(1.0, iv1["U"] - iv0["L"]), 6)],
        "zero_budget_shared_bounds": [0.0, 0.0] if
        canonical_state(s0) == canonical_state(s1) else None,
        "W0": round(w0, 8), "W1": round(w1, 8),
    }
    out = {
        "schema": "r15_paired_interval_v1",
        "config": cfg,
        "exact_delta": exact_delta,
        "exact_merged_fraction": frac,
        "full_nodes_deck0": full0["nodes_used"],
        "full_nodes_deck1": full1["nodes_used"],
        "budget_rows": rows,
        "fixed_state_shared_equivalence": fixed_equiv,
        "all_rows_contain_exact": all(r["contains_exact_delta"] for r in rows),
    }
    common.write_json(out_dir / "paired_interval_bounds.json", out)
    if verbose:
        print("paired interval bounds:", out["all_rows_contain_exact"],
              "exact_delta", exact_delta, "merged_fraction", frac)
        print("fixed equiv", fixed_equiv)
    return out
