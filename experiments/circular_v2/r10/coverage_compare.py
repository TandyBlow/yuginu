"""Before/after probability comparison: R9 baseline, corrected R9, expanded R10."""
import csv
import json
import time
from pathlib import Path

from ..r9 import probability
from . import discard, loader, routes as R

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "audit"
GOALS = ("full", "full_normal", "pair", "hana", "crystal", "user_end")
STARTERS = [13597785, 59581480, 56651978, 64491754, 97556336,
            70488851, 25661743]


def _eval_world(world, decks, label):
    out = {"label": label, "decks": {}}
    for dn in ("program_r9", "original"):
        extra = world["extra"] if dn == "program_r9" else world["original_extra"]
        cov = {}
        for g in GOALS:
            rs = R.routes_for_goal(world["routes"], world["goals"][g],
                                   extra_codes=extra)
            c = probability.coverage(rs, decks[dn])
            cov[g] = {"routes": len(rs), "numerator": c["numerator"],
                      "denominator": c["denominator"],
                      "percent": c["percent"]}
        full_routes = R.routes_for_goal(world["routes"], world["goals"]["full"],
                                        extra_codes=extra)
        sc = discard.evaluate(decks[dn], full_routes, STARTERS, ks=(1,))
        out["decks"][dn] = {
            "coverage": cov,
            "scenarios_k1": {
                m: sc["by_k"]["k1"][m] for m in discard.MODES},
            "starter_strip": sc["s3_named_starter_stripped"]["by_card"],
        }
    return out


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    decks = loader.r9_decks()
    wb = loader.load_world(apply_semantics=True, include_r10=False)
    r9_corrected = _eval_world(wb, decks, "corrected_r9_db")
    we = loader.load_world(apply_semantics=True, include_r10=True)
    r10_expanded = _eval_world(we, decks, "expanded_r10_db")
    base_path = out_dir / "recompute_r9.json"
    baseline = {}
    if base_path.exists():
        base = json.loads(base_path.read_text(encoding="utf-8"))
        baseline = base.get("baseline_r9", {}).get("decks", {})
    out = {
        "schema": "r10_coverage_compare_v1",
        "baseline_r9": baseline,
        "corrected_r9_db": r9_corrected,
        "expanded_r10_db": r10_expanded,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    path = out_dir / "coverage_comparison.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    rows = []
    for dn in ("program_r9", "original"):
        for stage, data in (
                ("baseline_r9", baseline.get(dn, {}).get("coverage", {})),
                ("corrected_r9", r9_corrected["decks"][dn]["coverage"]),
                ("expanded_r10", r10_expanded["decks"][dn]["coverage"])):
            for g in GOALS:
                if g in data:
                    rows.append({"deck": dn, "stage": stage, "goal": g,
                                 "percent": data[g].get("percent")})
    with (out_dir / "coverage_comparison.csv").open("w", encoding="utf-8",
                                                    newline="") as f:
        w = csv.DictWriter(f, fieldnames=["deck", "stage", "goal", "percent"])
        w.writeheader()
        w.writerows(rows)
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "elapsed": r["elapsed_sec"]}))
