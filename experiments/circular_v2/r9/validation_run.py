"""Run math-vs-engine validation on program/original decks and targeted hands."""
import csv
import json
import math
import time
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from . import deck_config, library, specs, validation

OUT = Path(__file__).resolve().parent.parent / "r9_results" / "validation"


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 6), round(min(1.0, c + h), 6)]


def _run_deck(name, deck_counts, extra, seeds, rb, tactics, src):
    records = []
    for seed in seeds:
        sp = specs.opening_from_counts(deck_counts, extra, seed)
        facts = src.load_all(core.semantic_scope(sp))
        rec = validation.evaluate_opening(
            sp, validation.FULL_GOAL, rb, tactics, src, facts,
            max_routes=10, max_expansions=1200, time_limit=6.0)
        rec["deck"] = name
        records.append(rec)
    s = validation.summarize(records)
    n = len(records)
    verified = sum(1 for r in records if r["fixed_verified"] or r["replan_verified"])
    math_pos = sum(1 for r in records if r["math_any"])
    s["deck"] = name
    s["engine_verified_rate"] = round(verified / n, 6) if n else 0
    s["engine_verified_ci95"] = wilson(verified, n)
    s["math_positive_rate"] = round(math_pos / n, 6) if n else 0
    s["math_positive_ci95"] = wilson(math_pos, n)
    return s


def _targeted(rb, tactics, src, main_counts, extra):
    cases = {
        "duplicate_starter": {13597785: 2, 59581480: 1, 64491754: 1, 14558127: 1},
        "multi_component": {13597785: 1, 12375297: 1, 56651978: 1,
                            64491754: 1, 59581480: 1},
        "generic_cost_substitution": {64491754: 1, 14558127: 1,
                                      42141493: 1, 94145021: 1, 97268402: 1},
        "no_free_monster_cost": {64491754: 1, 24092792: 1, 97556336: 1,
                                 9742784: 1, 23434538: 1},
        "search_target_exhausted": {12375297: 3, 13597785: 1, 64491754: 1},
        "starter_absent_hand": {14558127: 1, 42141493: 1, 94145021: 1,
                                97268402: 1, 59438930: 1},
        "crystal_goal_hand": {13597785: 1, 12375297: 1, 64491754: 1,
                              85976588: 1, 14558127: 1},
    }
    out = {}
    for name, hc in cases.items():
        sp = specs.hand_from_counts(main_counts, extra, hc, seed=7)
        facts = src.load_all(core.semantic_scope(sp))
        rec = validation.evaluate_opening(
            sp, validation.FULL_GOAL, rb, tactics, src, facts,
            max_routes=10, max_expansions=1200, time_limit=6.0)
        rec["name"] = name
        rec["hand_counts"] = {str(k): v for k, v in hc.items()}
        out[name] = rec
    return out


def run(out_dir=None, seeds=range(2000, 2032)):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    opt = json.loads((Path(__file__).resolve().parent.parent / "r9_results" /
                      "deck_optimization" / "optimization.json")
                     .read_text(encoding="utf-8"))
    part = deck_config.partition()
    rb, _, _ = library.routes_from_matrix()
    tactics = validation.load_tactics()
    src = SemanticSource("raw_lua_only")
    prog_counts = {int(k): int(v) for k, v in
                   opt["program_deck_counts"].items()}
    prog_extra = [int(x) for x in opt["extra_deck"]]
    orig = core.load_r6_deck(core.ELF_ORIG)
    orig_main = Counter(int(x) for x in orig["main"])
    orig_extra = [int(x) for x in orig["extra"]]
    t0 = time.perf_counter()
    prog = _run_deck("program", prog_counts, prog_extra, seeds, rb, tactics, src)
    orig_res = _run_deck("original", orig_main, orig_extra, seeds, rb,
                         tactics, src)
    targeted = _targeted(rb, tactics, src, prog_counts, prog_extra)
    result = {
        "schema": "r9_validation_v1",
        "seeds": [int(s) for s in seeds],
        "program": prog, "original": orig_res, "targeted": targeted,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
    path = out_dir / "validation.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    with open(out_dir / "validation.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["deck", "seed", "outcome", "math_any",
                    "math_routes", "fixed_verified", "replan_verified",
                    "hand"])
        for deck_name, s in (("program", prog), ("original", orig_res)):
            for r in s["records"]:
                w.writerow([deck_name, r["seed"], r["outcome"], r["math_any"],
                            ";".join(r["math_feasible_routes"]),
                            r["fixed_verified"], r["replan_verified"],
                            " ".join(str(x) for x in r["hand"])])
    src.close()
    return result, path


if __name__ == "__main__":
    res, p = run()
    print(json.dumps({"path": str(p),
                      "program": res["program"]["outcomes"],
                      "original": res["original"]["outcomes"],
                      "sec": res["elapsed_sec"]}))
