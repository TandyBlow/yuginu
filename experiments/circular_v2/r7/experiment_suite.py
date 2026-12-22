"""Run R7 experiment sections A/B/C/D and write isolated artifacts."""
import time

from .auto_targets import generate_auto_targets
from .core import ELF_CAND, lucina_spec, write_artifact
from .experiment_a import run_a_generic_subgoals, run_a_targetless
from .experiment_b import run_b_plan
from .experiment_perf import (run_forward_order_matrix,
                              run_plan_node_time_matrix,
                              run_plan_seed_order_matrix, run_v2_pair)
from .route_diag import static_diagnostics
from .semantics import SemanticIndex
from .template_variations import run_variations
from .templates_r7 import extract_templates


def _compact_templates(tpl):
    def strip(t):
        return {k: v for k, v in t.items()
                if k not in ("unit_before", "unit_after")}
    return {
        "schema": tpl["schema"], "source_tag": tpl["source_tag"],
        "prefix_len": tpl["prefix_len"], "unit_count": tpl["unit_count"],
        "units": tpl["units"], "unique_templates": tpl["unique_templates"],
        "chain_blocks": tpl["chain_blocks"],
        "chain": [strip(c) for c in tpl["chain"]],
        "unit_templates": [strip(u) for u in tpl.get("unit_templates", ())],
    }


def run_a_suite(spec, root=None, corpus=None, index=None):
    t0 = time.perf_counter()
    auto = generate_auto_targets(spec, index=index)
    art_auto = write_artifact("A", "auto_targets.json", auto)
    targetless = run_a_targetless(spec, root=root, corpus=corpus,
                                  node_budget=300, time_budget=30.0)
    subgoals = run_a_generic_subgoals(
        spec, root=root, corpus=corpus, count=3, node_budget=300,
        time_budget=30.0, auto=auto, index=index)
    out = {
        "schema": "r7_a_independent_search_v1",
        "isolation": {"reads_player_route": False,
                      "reads_specified_endboard": False,
                      "reads_c_templates": False,
                      "inputs": ["base deck spec", "auto-generated deck/extra targets"]},
        "auto_targets_artifact": art_auto,
        "targetless": targetless,
        "generic_subgoals": subgoals,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    art = write_artifact("A", "independent_search.json", out)
    out["_artifact"] = art
    return out


def run_b_suite(spec, root=None, corpus=None, index=None):
    t0 = time.perf_counter()
    plan = run_b_plan(spec, root=root, corpus=corpus, node_budget=300,
                      time_budget=30.0, seed=7, order="default",
                      index=index, keep_prefix=True)
    art_plan = write_artifact("B", "plan_search.json", {
        "schema": "r7_b_plan_search_v1", "run": plan})
    prefix = plan.get("prefix") or []
    node_time = run_plan_node_time_matrix(
        spec, seed=7, order="default", root=root, corpus=corpus, index=index)
    seed_order = run_plan_seed_order_matrix(
        spec, root=root, corpus=corpus, index=index)
    forward_order = run_forward_order_matrix(
        spec, root=root, corpus=corpus)
    v2 = run_v2_pair(spec, root=root, corpus=corpus, index=index)
    out = {
        "schema": "r7_b_specified_endboard_v1",
        "isolation": {"reads_player_route": False,
                      "reads_player_operation_order": False,
                      "allowed_inputs": ["base deck spec", "specified endboard only"],
                      "specified_endboard": {
                          "field": [50954680, 84815190],
                          "faceup_szone": [64491754, 24092792],
                          "hand": [56651978]}},
        "plan_run": {k: v for k, v in plan.items() if k != "prefix"},
        "plan_run_artifact": art_plan,
        "plan_prefix_entries": len(prefix),
        "node_time_matrix": node_time,
        "seed_order_matrix": seed_order,
        "forward_order_matrix": forward_order,
        "v2_vs_lua": v2,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    out["_artifact"] = write_artifact("B", "experiments_b.json", out)
    out["_prefix"] = prefix
    return out


def run_c_suite(spec, root=None, corpus=None):
    st = static_diagnostics(ELF_CAND, root=root, corpus=corpus)
    out = {
        "schema": "r7_c_route_diagnostics_v1",
        "summary": st["summary"],
        "rows": st["rows"],
        "failures": st["failures"],
    }
    return {"static": out,
            "_artifact": write_artifact("C", "route_static.json", out)}


def run_d_suite(spec, prefix, index, root=None, corpus=None):
    t0 = time.perf_counter()
    tpl = extract_templates(spec, prefix, index, root=root, corpus=corpus,
                            source_tag="program-discovered")
    comp = _compact_templates(tpl)
    art_tpl = write_artifact("D", "templates.json", comp)
    variations = run_variations(tpl, spec, root=root, corpus=corpus)
    variations["template_source"] = "program-discovered from B plan prefix"
    variations["manual_templates_used_in_migration"] = False
    variations["templates_artifact"] = art_tpl
    art_var = write_artifact("D", "template_variations.json", variations)
    return {
        "schema": "r7_d_template_migration_v1",
        "template_source": "program-discovered",
        "templates_artifact": art_tpl,
        "variations_artifact": art_var,
        "variations": [{k: v for k, v in r.items() if k != "final_state"}
                       for r in variations["variants"]],
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }


def run_all(include_forward_order=True):
    root = None
    spec = lucina_spec(ELF_CAND)
    index = SemanticIndex()
    try:
        a = run_a_suite(spec, root=root, index=index)
        b = run_b_suite(spec, root=root, index=index)
        prefix = b.pop("_prefix", [])
        c = run_c_suite(spec, root=root)
        d = run_d_suite(spec, prefix, index, root=root)
        out = {"schema": "r7_suite_v1", "spec": spec.get("name"),
               "A": {k: v for k, v in a.items() if not k.startswith("_")},
               "B": {k: v for k, v in b.items() if not k.startswith("_")},
               "C": {"artifact": c["_artifact"]},
               "D": d}
        out["_artifact"] = write_artifact("summary", "suite_summary.json", out)
        return out
    finally:
        index.close()


if __name__ == "__main__":
    res = run_all()
    print("suite done", res.get("_artifact"))
