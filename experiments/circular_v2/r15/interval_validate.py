"""Validate sound interval bounds against exact DP on exhaustive state graphs."""
import time

from . import common
from .interval_core import solve_interval
from .interval_deck import evaluate_interval_deck
from .ref_actions import legal_decisions
from .ref_scenario_defs import FIXED, OPENING
from .ref_scenarios import _fixed_state
from .ref_solver import evaluate_opening, solve_vec
from .ref_state import opening_states

PROFILES = {
    "max_vs_min": {"ref": ("optimal", "minimax"), "iv": ("max", "min")},
    "greedy_vs_greedy": {"ref": ("greedy", "greedy"), "iv": ("greedy", "greedy")},
    "random_vs_random": {"ref": ("random", "random"), "iv": ("random", "random")},
    "max_vs_greedy": {"ref": ("optimal", "greedy"), "iv": ("max", "greedy")},
    "greedy_vs_random": {"ref": ("greedy", "random"), "iv": ("greedy", "random")},
}
TOL = 1e-9


def reachable_states(root, max_states=5000):
    seen = set()
    stack = [root]
    while stack and len(seen) < max_states:
        st = stack.pop()
        if st in seen:
            continue
        seen.add(st)
        for _label, outcomes in legal_decisions(st):
            for nxt, p in outcomes:
                if p > 0 and nxt not in seen:
                    stack.append(nxt)
    return seen


def validate_graph(name, root, budgets=(0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 100),
                   profiles=None, max_states=5000):
    states = sorted(reachable_states(root, max_states=max_states), key=repr)
    profiles = profiles or PROFILES
    out = {"name": name, "states": len(states), "profiles": {},
           "violations": [], "checks": 0, "full_mismatches": []}
    for pname, pm in profiles.items():
        sp, op = pm["ref"]
        sr, orr = pm["iv"]
        exact_memo = {}
        exact = {st: solve_vec(st, sp, op, exact_memo)[0] for st in states}
        prof = {"exact_node_min": None, "budget_rows": [],
                "max_width": 0.0}
        for b in budgets:
            errs = []
            widths = []
            for st in states:
                res = solve_interval(st, sr, orr, budget_nodes=b)
                w = exact[st]
                out["checks"] += 1
                widths.append(res["U"] - res["L"])
                if res["L"] > w + TOL or res["U"] < w - TOL or \
                        res["L"] > res["U"] + TOL:
                    errs.append({"state": repr(st)[:160], "exact": w,
                                 "L": res["L"], "U": res["U"], "budget": b})
            prof["budget_rows"].append({
                "budget": b,
                "max_width": round(max(widths), 6) if widths else 0.0,
                "mean_width": round(sum(widths) / len(widths), 6) if widths else 0.0,
                "violations": len(errs)})
            if errs and len(out["violations"]) < 20:
                out["violations"].extend(errs[:5])
            prof["max_width"] = max(prof["max_width"],
                                    round(max(widths), 6) if widths else 0.0)
        # full budget check: every state exact
        bad = []
        nodes = []
        for st in states:
            res = solve_interval(st, sr, orr, budget_nodes=None)
            nodes.append(res["stats"]["nodes"])
            if abs(res["L"] - exact[st]) > TOL or \
                    abs(res["U"] - exact[st]) > TOL:
                bad.append({"state": repr(st)[:160], "exact": exact[st],
                            "L": res["L"], "U": res["U"]})
        prof["full_nodes_per_state_max"] = max(nodes) if nodes else 0
        prof["full_nodes_per_state_mean"] = round(
            sum(nodes) / len(nodes), 3) if nodes else 0.0
        prof["full_violations"] = len(bad)
        if bad and len(out["full_mismatches"]) < 20:
            out["full_mismatches"].extend(bad[:5])
        out["profiles"][pname] = prof
    return out


def validate_opening_deck(sc, fractions=(0.0, 0.001, 0.01, 0.1, 0.5, 1.0),
                          profile="max_vs_min"):
    pm = PROFILES[profile]
    sp, op = pm["ref"]
    sr, orr = pm["iv"]
    items = list(opening_states(sc["deck0"], sc["deck1"],
                                hand_size=sc["hand_size"],
                                horizon=sc["horizon"], lp=sc["lp"]))
    exact_memo = {}
    exact_states = [solve_vec(st, sp, op, exact_memo)[0] for st, _ in items]
    w_exact = sum(p * w for (_st, p), w in zip(items, exact_states))
    full = evaluate_interval_deck(sc["deck0"], sc["deck1"],
                                  hand_size=sc["hand_size"],
                                  horizon=sc["horizon"], lp=sc["lp"],
                                  self_rule=sr, opp_rule=orr,
                                  budget_nodes=None)
    full_nodes = full["nodes_used"]
    rows = []
    violations = []
    for f in fractions:
        b = int(full_nodes * f) if f < 1.0 else None
        if f == 0.0:
            b = 0
        res = evaluate_interval_deck(sc["deck0"], sc["deck1"],
                                     hand_size=sc["hand_size"],
                                     horizon=sc["horizon"], lp=sc["lp"],
                                     self_rule=sr, opp_rule=orr,
                                     budget_nodes=b)
        ok = res["L"] <= w_exact + TOL and res["U"] >= w_exact - TOL
        if not ok:
            violations.append({"fraction": f, "exact": w_exact, **res})
        rows.append({"fraction": f, "budget_nodes": b,
                     "L": res["L"], "U": res["U"],
                     "contains_exact": ok, "nodes_used": res["nodes_used"],
                     "states_exact": res["states_exact"],
                     "states_partial": res["states_partial"]})
    return {"name": sc["name"], "profile": profile,
            "opening_states": len(items), "W_exact": round(w_exact, 12),
            "full": {"L": full["L"], "U": full["U"],
                     "exact_match": abs(full["L"] - w_exact) <= TOL and
                     abs(full["U"] - w_exact) <= TOL,
                     "nodes_used": full_nodes},
            "budget_rows": rows, "violations": violations}


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    graph_names = ("pair_a_b_combo", "delayed_future_ss", "search_and_draw")
    graphs = []
    for nm in graph_names:
        sc = next(x for x in FIXED if x["name"] == nm)
        graphs.append(validate_graph(nm, _fixed_state(sc)))
    decks = []
    for sc in OPENING[:2]:
        decks.append(validate_opening_deck(sc))
    out = {
        "schema": "r15_interval_validation_v1",
        "graphs": graphs, "opening_decks": decks,
        "all_graph_checks_ok": all(
            len(g["violations"]) == 0 and len(g["full_mismatches"]) == 0
            for g in graphs),
        "all_deck_checks_ok": all(len(d["violations"]) == 0 and
                                  d["full"]["exact_match"] for d in decks),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
    common.write_json(out_dir / "interval_validation.json", out)
    if verbose:
        print("interval validation:", out["all_graph_checks_ok"],
              out["all_deck_checks_ok"], "elapsed", out["elapsed_sec"])
        for g in graphs:
            print(" ", g["name"], g["states"], "states", g["checks"], "checks",
                  "violations", len(g["violations"]),
                  "full", len(g["full_mismatches"]))
    return out
