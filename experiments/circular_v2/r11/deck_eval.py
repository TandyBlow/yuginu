"""P0-K/L: small engine-evaluated deck variants under R11 semantics."""
import json
import time
from collections import Counter

from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import specs, solver
from ..r10 import routes as R, verify_summary as VS
from . import common, semantics_r11

VARIANT_INFO = {
    "original": "human original ratios",
    "program_r9": "R9 program (975x2, no 102/704/256)",
    "expanded_full": "R10 full (102x2, 240x3, 123x3, no 975)",
    "corrected_consistency": "R10 corrected_consistency",
    "expanded_full_2hong_plus_975": "3rd 24092792 swapped for 97556336",
    "program_r9_3rd_102": "program_r9 with one 123->102 swap",
}


def _variants():
    d = json.loads(common.R10_DECKS.read_text(encoding="utf-8"))["candidates"]
    out = {}
    for name in ("original", "program_r9", "expanded_full",
                 "corrected_consistency"):
        out[name] = {int(k): int(v) for k, v in d[name]["main_counts"].items()}
    base = Counter(out["expanded_full"])
    if base.get(24092792, 0) >= 2 and base.get(97556336, 0) < 2:
        v = Counter(base)
        v[24092792] -= 1
        v[97556336] += 1
        out["expanded_full_2hong_plus_975"] = dict(v)
    p9 = Counter(out["program_r9"])
    if p9.get(12375297, 0) >= 1:
        v = Counter(p9)
        v[12375297] -= 1
        v[10266279] = v.get(10266279, 0) + 1
        out["program_r9_3rd_102"] = dict(v)
    return {k: {c: n for c, n in v.items() if n > 0}
            for k, v in out.items() if sum(v.values()) == 40}


def _summ(row):
    return {"status": row["status"],
            "verified": bool(row.get("engine_verified")),
            "steps": len((row.get("plan") or {}).get("steps") or ()),
            "final": row.get("final_summary") or {},
            "stats": (row.get("plan") or {}).get("stats") or {}}


def run(seeds=None, out_dir=None, max_expansions=1500, time_limit=8.0):
    out_dir = out_dir or common.ensure("deck_eval")
    seeds = list(seeds if seeds is not None else range(950000, 950012))
    variants = _variants()
    extra = common.deck_sets()["D"]["extra"]
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    goal = R.FULL
    facts_cache = {}
    results, records = {}, []
    t0 = time.perf_counter()
    for name, counts in variants.items():
        recs = []
        for seed in seeds:
            sp = specs.opening_from_counts(counts, extra, seed)
            key = tuple(sorted(core.semantic_scope(sp)))
            if key not in facts_cache:
                facts_cache[key] = src.load_all(list(key))
            fx = facts_cache[key]
            row = solver.solve_goal(
                sp, goal, src, fx, declared_hand=sp["hand"],
                max_expansions=max_expansions, time_limit=time_limit)
            s = _summ(row)
            s.update({"deck": name, "seed": seed,
                      "hand": sorted(int(x) for x in sp["hand"])})
            recs.append(s)
            records.append(s)
        n = len(recs)
        ver = [r for r in recs if r["verified"]]
        results[name] = {
            "info": VARIANT_INFO.get(name, ""),
            "main_counts": {str(c): int(v) for c, v in sorted(counts.items())},
            "n": n, "verified": len(ver),
            "rate": round(len(ver) / n, 6) if n else None,
            "ci95": VS.wilson(len(ver), n),
            "outcomes": dict(Counter(r["status"] for r in recs)),
            "mean_steps_verified": round(
                sum(r["steps"] for r in ver) / len(ver), 3) if ver else None,
            "field_codes_verified": dict(Counter(
                c for r in ver for c in (r["final"].get("field_codes") or ())
                ).most_common(12)),
            "mean_hand_verified": round(
                sum(len(r["final"].get("hand") or ()) for r in ver) /
                len(ver), 3) if ver else None,
            "normal_retained_verified": round(
                sum(1 for r in ver if r["final"].get("normal_used") is False)
                / len(ver), 6) if ver else None,
        }
    out = {"schema": "r11_deck_eval_v1", "goal": "full",
           "extra": extra, "seeds": seeds,
           "config": {"max_expansions": max_expansions,
                      "time_limit": time_limit,
                      "algorithm": "greedy/goal_count"},
           "variants": results,
           "elapsed_sec": round(time.perf_counter() - t0, 3),
           "records": records}
    common.write_json(out_dir / "deck_eval.json", out)
    rows = []
    for name, r in results.items():
        rows.append({"deck": name, "n": r["n"], "verified": r["verified"],
                     "rate": r["rate"], "ci_lo": r["ci95"][0],
                     "ci_hi": r["ci95"][1],
                     "mean_steps": r["mean_steps_verified"],
                     "mean_hand": r["mean_hand_verified"],
                     "normal_retained": r["normal_retained_verified"]})
    common.write_csv(out_dir / "deck_eval.csv", rows)
    src.close()
    return out


if __name__ == "__main__":
    res = run()
    print(json.dumps({"elapsed": res["elapsed_sec"],
                      "rates": {k: v["rate"]
                                for k, v in res["variants"].items()}},
                     ensure_ascii=False))
