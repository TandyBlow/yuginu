"""Audit R9 goal coverages, full>pair grouping, universal matching, normal_used."""
import math
from collections import Counter

from experiments.circular_v2.r8.goalcheck import goal_missing
from experiments.circular_v2.r9 import constraints, library, probability

from audit_r9_common import (DENOM, build_entries, collect_by_goal,
                             constraint_key, coverage_pct, load_decks,
                             load_json, load_matrix, routes_of, summary_holds)
from audit_r9_goal_meta import extra_min_audit, normal_used_audit


def _baseline(rb, decks):
    out = {}
    for dn in ("program", "original"):
        deck = decks[dn]
        out[dn] = {}
        for g, rs in rb.items():
            out[dn][g] = coverage_pct(rs, deck)
    return out


def _full_vs_pair(decks, rows, rb, goals):
    prog = decks["program"]
    vrows = [r for r in rows if r.get("status") == "engine_verified"]
    full_rows = [r for r in vrows if r.get("goal_name") == "full"]
    pair_rows = [r for r in vrows if r.get("goal_name") == "pair"]
    full_board = {k: v for k, v in goals["full"].items() if k != "normal_used"}
    pair_board = goals["pair"]
    pair_sat = [r for r in vrows
                if summary_holds(r.get("final_summary"), pair_board)]
    full_sat = [r for r in vrows
                if summary_holds(r.get("final_summary"), full_board)]
    pair_rs, full_rs = rb["pair"], rb["full"]
    kp = {constraint_key(r) for r in pair_rs}
    kf = {constraint_key(r) for r in full_rs}
    # State-level decomposition: full-only vs pair-only.
    states = list(probability.enumerate_hand_states(prog, sorted(prog)))
    fr_n = [(_norm(r)) for r in full_rs]
    pr_n = [(_norm(r)) for r in pair_rs]
    full_only = pair_only = inter = 0
    example = None
    for h, w in states:
        f = any(_ok(rt, h, prog) for rt in fr_n)
        p = any(_ok(rt, h, prog) for rt in pr_n)
        if f and p:
            inter += w
        elif f:
            full_only += w
            if example is None:
                example = dict(h)
        elif p:
            pair_only += w
    return {
        "verified_rows": {"full": len(full_rows), "pair": len(pair_rows)},
        "rows_satisfying_full_board": len(full_sat),
        "rows_satisfying_pair_board": len(pair_sat),
        "full_rows_satisfying_pair_board": sum(
            1 for r in full_rows if summary_holds(r.get("final_summary"), pair_board)),
        "pair_rows_satisfying_full_board": sum(
            1 for r in pair_rows if summary_holds(r.get("final_summary"), full_board)),
        "unique_routes": {"full": len(full_rs), "pair": len(pair_rs),
                          "constraint_overlap": len(kp & kf),
                          "full_only": len(kf - kp), "pair_only": len(kp - kf)},
        "dmin_12375297": {
            "pair": {str(k): sum(1 for r in pair_rs
                                 if r["deck_min"].get(12375297, 0) == k)
                     for k in (0, 1, 2, 3)},
            "full": {str(k): sum(1 for r in full_rs
                                 if r["deck_min"].get(12375297, 0) == k)
                     for k in (0, 1, 2, 3)}},
        "hand_decomposition_program_hands": {
            "full_only": full_only, "pair_only": pair_only, "intersection": inter,
            "full_only_percent": round(100.0 * full_only / DENOM, 6),
            "pair_only_percent": round(100.0 * pair_only / DENOM, 6),
            "example_full_only_hand": example,
        },
        "explanation": (
            "library.routes_from_matrix groups routes by matrix row goal_name, "
            "not by achieved endboard. Full-targeted rows (26 verified) all "
            "produce boards that satisfy pair, but their routes are absent from "
            "rb['pair']; pair-targeted rows also require deck_min 12375297:2 in "
            "14/22 unique routes vs 1/15 full routes, lowering pair coverage."),
    }


def _norm(r):
    return ({int(k): int(v) for k, v in (r.get("hand_min") or {}).items()},
            {int(k): int(v) for k, v in (r.get("deck_min") or {}).items()},
            list(r.get("generic") or ()))


def _ok(rt, h, deck):
    hmin, dmin, gen = rt
    for c, n in hmin.items():
        if h.get(c, 0) < n:
            return False
    for c, n in dmin.items():
        if deck.get(c, 0) - h.get(c, 0) < n:
            return False
    if gen:
        avail = {c: n - hmin.get(c, 0) for c, n in h.items()
                 if n - hmin.get(c, 0) > 0}
        if not probability._match_generic(gen, avail):
            return False
    return True


def run_goals():
    decks = load_decks()
    data, rows, goals = load_matrix()
    nd = load_json("validation/new_dependency.json")
    rb, base_spec, facts = library.routes_from_matrix()
    entries = build_entries(facts, base_spec)
    prog, orig = decks["program"], decks["original"]
    prog_extra, orig_extra = decks["program_extra"], decks["original_extra"]
    baseline = _baseline(rb, decks)
    stored = {"program": decks["optimization"]["program_goals"],
              "original": decks["optimization"]["original_goals"]}
    repro = {}
    for dn in ("program", "original"):
        repro[dn] = {g: {"numerator": baseline[dn][g]["numerator"],
                         "denominator": baseline[dn][g]["denominator"],
                         "percent": baseline[dn][g]["percent"],
                         "stored_percent": stored[dn][g]["percent"]}
                     for g in ("full", "pair", "hana", "crystal")}
    goal_names = sorted(goals)
    universal = {}
    for label, kwargs in (
            ("board_include_nd", {"include_nd": True}),
            ("board_no_nd", {"include_nd": False}),
            ("board_prog_extra", {"include_nd": True, "extra": prog_extra}),
            ("board_orig_extra", {"include_nd": True, "extra": orig_extra}),
            ("normal_required", {"include_nd": True, "require_normal": True}),
            ("normal_required_no_nd", {"include_nd": False, "require_normal": True})):
        cg = collect_by_goal(entries, goals, **kwargs)
        rs = routes_of(cg)
        universal[label] = {
            "route_counts": {g: len(rs.get(g, ())) for g in goal_names},
            "program": {g: coverage_pct(rs.get(g, ()), prog) for g in goal_names},
            "original": {g: coverage_pct(rs.get(g, ()), orig) for g in goal_names},
        }
    full_normal = normal_used_audit(rows, goals, rb, entries, universal)
    # goalcheck double-summary incompatibility.
    full_rows = [r for r in rows if r.get("status") == "engine_verified"
                 and r.get("goal_name") == "full"]
    vrows = [r for r in rows if r.get("status") == "engine_verified"]
    incompatible = sum(1 for r in vrows
                       if goal_missing(r.get("final_summary"), r.get("goal")))
    sample_row = next(r for r in full_rows if r.get("goal_missing") == [])
    goalcheck_demo = {
        "verified_rows": len(vrows),
        "rows_where_goal_missing_on_final_summary_nonempty": incompatible,
        "sample_recorded_goal_missing": sample_row.get("goal_missing"),
        "sample_recomputed_goal_missing": goal_missing(
            sample_row.get("final_summary"), sample_row.get("goal")),
        "reason": "final_summary/achieved_board are already snapshot_summary "
                  "outputs; goalcheck.snapshot_summary expects raw zones and "
                  "returns empty state on them.",
    }
    extra_audit = extra_min_audit(nd, decks, rb, baseline, universal, goal_names)
    # Achieved board equality + probability verification summary.
    achieved_eq = sum(1 for e in entries if not e["nd"] and e["achieved_eq_final"])
    achieved_eq_nd = sum(1 for e in entries if e["achieved_eq_final"])
    # Direct state enumeration cross-check of program full union.
    direct = sum(w for h, w in probability.enumerate_hand_states(prog, sorted(prog))
                 if any(_ok(_norm(r), h, prog) for r in rb["full"]))
    return {
        "baseline_r9": baseline,
        "reproduction_vs_optimization_json": repro,
        "full_vs_pair": _full_vs_pair(decks, rows, rb, goals),
        "universal_endboard_matching": {
            "goal_names": goal_names,
            "achieved_board_equals_final_summary": {
                "verified_rows": sum(1 for e in entries if not e["nd"]),
                "equal": achieved_eq,
                "equal_including_new_dependency": achieved_eq_nd,
            },
            "variants": universal,
        },
        "normal_used_audit": full_normal,
        "goalcheck_summary_incompatibility": goalcheck_demo,
        "extra_min_audit": extra_audit,
        "probability_check": {
            "program_full_direct_state_enumeration": direct,
            "program_full_probability_coverage": baseline["program"]["full"]["numerator"],
            "match": direct == baseline["program"]["full"]["numerator"],
        },
    }
