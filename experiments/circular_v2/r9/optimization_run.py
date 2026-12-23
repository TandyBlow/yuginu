"""R9 optimization experiments A/B/C and candidate deck export."""
import json
import time
from pathlib import Path

from . import deck_config, library, optimizer, probability

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "deck_optimization"


def _eval_goals(deck_counts, rb, names=("full", "pair", "hana", "crystal")):
    out = {}
    for n in names:
        if n in rb:
            out[n] = probability.coverage(rb[n], deck_counts)
    return out


def _pareto(rows, keys):
    kept = []
    for i, r in enumerate(rows):
        vals = [r["goals"].get(k, {}).get("numerator", 0) for k in keys]
        dom = False
        for j, s in enumerate(rows):
            if i == j:
                continue
            sv = [s["goals"].get(k, {}).get("numerator", 0) for k in keys]
            if all(a >= b for a, b in zip(sv, vals)) and any(
                    a > b for a, b in zip(sv, vals)):
                dom = True
                break
        if not dom:
            kept.append(r)
    return kept


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    part = deck_config.partition()
    subconf = deck_config.subset_config(part)
    rb, base_spec, facts = library.routes_from_matrix()
    routes_full = rb["full"]
    orig_vc = dict(part["original_variable_counts"])
    orig_dc = deck_config.deck_counts(part, orig_vc)
    t_all = time.perf_counter()

    t0 = time.perf_counter()
    single = optimizer.optimize([routes_full[0]], part, subset=False, top_k=5)
    single["elapsed_sec_total"] = round(time.perf_counter() - t0, 4)

    t0 = time.perf_counter()
    subset = optimizer.optimize(routes_full, part, subset=True, top_k=30)
    subset["elapsed_sec_total"] = round(time.perf_counter() - t0, 4)

    t0 = time.perf_counter()
    start_sub = {c: int(subset["best"]["variable_counts"].get(
        c, subset["fixed_extra_counts"].get(c, 0)))
        for c in part["variable_codes"]}
    hc_sub = optimizer.hill_climb(
        routes_full, part, start_sub, max_evals=2000)
    hc_sub["elapsed_sec_total"] = round(time.perf_counter() - t0, 4)

    t0 = time.perf_counter()
    hc_orig = optimizer.hill_climb(
        routes_full, part, orig_vc, max_evals=2000)
    hc_orig["elapsed_sec_total"] = round(time.perf_counter() - t0, 4)

    candidates = [
        {"source": "union_subset_exhaustive",
         "variable_counts": subset["best"]["variable_counts"],
         "coverage": subset["best"]},
        {"source": "hill_climb_from_subset",
         "variable_counts": hc_sub["variable_counts"],
         "coverage": hc_sub["coverage"]},
        {"source": "hill_climb_from_original",
         "variable_counts": hc_orig["variable_counts"],
         "coverage": hc_orig["coverage"]},
    ]
    best = max(candidates, key=lambda x: x["coverage"]["numerator"])
    fill = subset["fixed_extra_counts"] if best["source"] == "union_subset_exhaustive" else {}
    program_vc = {int(c): int(best["variable_counts"].get(c, fill.get(c, 0)))
                  for c in part["variable_codes"]}
    program_dc = deck_config.deck_counts(part, program_vc)
    ydk_path = out_dir / "program_deck.ydk"
    deck_config.write_ydk(ydk_path, program_dc, part["extra"])

    # Non-dominated builds from top subset + hill-climb points.
    pool = []
    for rec in subset["top"]:
        dc = deck_config.deck_counts(part, rec["variable_counts"],
                                     subset["fixed_extra_counts"])
        pool.append({"source": "subset", "variable_counts": rec["variable_counts"],
                     "deck_counts": dc,
                     "goals": _eval_goals(dc, rb)})
    for h in (hc_sub, hc_orig):
        dc = deck_config.deck_counts(part, h["variable_counts"])
        pool.append({"source": "hill_climb", "variable_counts": h["variable_counts"],
                     "deck_counts": dc, "goals": _eval_goals(dc, rb)})
    pareto = _pareto(pool, ("full", "pair"))
    result = {
        "schema": "r9_deck_optimization_v1",
        "variable_codes": part["variable_codes"],
        "original_variable_counts": orig_vc,
        "fixed_counts": part["fixed_counts"],
        "extra_deck": part["extra"],
        "max_copies_assumption": deck_config.MAX_COPIES,
        "subset": {"variable_codes": subconf["variable_codes"],
                   "excluded_fixed": subconf["excluded_fixed"],
                   "variable_sum": subconf["variable_sum"]},
        "experiment_a_single_tactic": single,
        "experiment_b_union_subset": subset,
        "experiment_c_hill_climb": {
            "from_subset": hc_sub, "from_original": hc_orig,
            "pareto_front": pareto,
        },
        "candidates": candidates,
        "best": best,
        "program_variable_counts": program_vc,
        "program_deck_counts": program_dc,
        "program_goals": _eval_goals(program_dc, rb),
        "original_goals": _eval_goals(orig_dc, rb),
        "program_ydk": str(ydk_path),
        "elapsed_sec": round(time.perf_counter() - t_all, 4),
    }
    path = out_dir / "optimization.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return result, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p), "program": res["program_variable_counts"],
                      "full": res["program_goals"].get("full", {}).get("percent"),
                      "original_full":
                      res["original_goals"].get("full", {}).get("percent")}))
