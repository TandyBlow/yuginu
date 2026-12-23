"""Recompute R9 baseline vs corrected goal coverage and hand-loss scenarios."""
import json
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r9 import library as r9_library
from ..r9 import probability as r9_probability
from . import discard, goal_model, loader, probability_r10, routes as routes_lib

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "audit"
STARTERS = [13597785, 59581480, 56651978, 64491754, 97556336,
            70488851, 25661743]


def _goal_cov(rb, deck, names, extra=None):
    out = {}
    for n in names:
        if n not in rb:
            continue
        rs = rb[n]
        if extra is not None:
            rs = routes_lib.filter_routes_for_extra(rs, extra)
        out[n] = r9_probability.coverage(rs, deck)
    return out


def baseline_world():
    rb, _spec, facts = r9_library.routes_from_matrix()
    return rb, facts


def _closure_routes_from_baseline(facts, include_dep=False):
    matrix = routes_lib.load_matrix()
    tactics = routes_lib.tactics_from_matrix(
        matrix=matrix, dep_path=None if include_dep else False)
    base_spec = r9_library.full_deck_spec()
    return routes_lib.build_routes(tactics, base_spec, facts)


def run_baseline(decks, world_extra):
    rb, _facts = baseline_world()
    sc_path = core.R8_DIR.parent / "r9_results" / "scenarios" / "scenarios.json"
    sc_old = json.loads(sc_path.read_text(encoding="utf-8")) \
        if sc_path.exists() else {}
    result = {"decks": {}}
    for dn, key in (("program_r9", "program"), ("original", "original")):
        dc = decks[dn]
        names = sorted(rb)
        cov = _goal_cov(rb, dc, names)
        extra = world_extra["program_r9"] if dn == "program_r9" \
            else world_extra["original"]
        cov_extra = _goal_cov(rb, dc, names, extra=extra)
        result["decks"][dn] = {
            "routes_by_goal_counts": {k: len(v) for k, v in rb.items()},
            "coverage": cov,
            "coverage_with_extra_filter": cov_extra,
            "scenarios_r9_recorded": sc_old.get("decks", {}).get(key),
        }
    return result, rb


def run_corrected(world, decks, rb_base):
    goals = world["goals"]
    out = {"decks": {}}
    for dn in ("program_r9", "original"):
        dc = decks[dn]
        extra = world["extra"] if dn == "program_r9" else world["original_extra"]
        cov = probability_r10.coverage_per_goal(
            world["routes"], goals, dc, extra_codes=extra)
        cov_no_extra = probability_r10.coverage_per_goal(
            world["routes"], goals, dc)
        full_routes = routes_lib.routes_for_goal(
            world["routes"], goals["full"], extra_codes=extra)
        sc = discard.evaluate(dc, full_routes, STARTERS, ks=(1, 2))
        out["decks"][dn] = {
            "coverage": {k: v["coverage"] for k, v in cov.items()},
            "route_counts": {k: v["route_count"] for k, v in cov.items()},
            "coverage_no_extra_filter": {k: v["coverage"] for k, v in
                                         cov_no_extra.items()},
            "normal_used_counts": _normal_used_counts(
                world["routes"], goals["full"], extra),
            "scenarios_corrected": sc,
        }
    return out


def _normal_used_counts(routes, goal, extra):
    c = Counter()
    for r in routes_lib.routes_for_goal(routes, goal, extra_codes=extra):
        for st in r.get("states", ()):
            if goal_model.state_satisfies(st, goal):
                c[str(st.get("normal_used"))] += 1
                break
    return dict(c)


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    decks = loader.r9_decks()
    orig_extra = [int(x) for x in core.load_r6_deck(core.ELF_ORIG)["extra"]]
    world_extra = {"program_r9": decks["extra"], "original": orig_extra}
    # Baseline must be computed before R10 semantics are applied.
    baseline, rb_base = run_baseline(decks, world_extra)
    # Closure-only with old filter (no semantic fix), no new deps.
    rb_old, base_spec, facts_old = r9_library.routes_from_matrix()
    closure_routes = _closure_routes_from_baseline(facts_old, include_dep=False)
    goals_base = routes_lib.target_goals()
    closure = {}
    for dn in ("program_r9", "original"):
        dc = decks[dn]
        extra = decks["extra"] if dn == "program_r9" else \
            world_extra["original"]
        closure[dn] = {}
        for name, g in goals_base.items():
            rs = routes_lib.routes_for_goal(closure_routes, g, extra_codes=extra)
            closure[dn][name] = r9_probability.coverage(rs, dc)
    # Corrected with R10 semantics + new dependency.
    world = loader.load_world(apply_semantics=True)
    corrected = run_corrected(world, decks, rb_base)
    result = {
        "schema": "r10_r9_recompute_v1",
        "baseline_r9": baseline,
        "closure_only_old_filter": closure,
        "corrected_r10": corrected,
        "route_stats_corrected": loader.route_stats(world),
        "invalid_routes_corrected": loader.invalid_routes(world),
        "elapsed_note": "baseline before semantics; corrected after",
    }
    path = out_dir / "recompute_r9.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return result, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p)}))
