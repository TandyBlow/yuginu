"""Summary statistics for independent real-engine verification."""
import math
from collections import Counter


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 6), round(min(1.0, c + h), 6)]


def deck_stats(recs, n_seeds):
    n = len(recs)
    verified = sum(1 for r in recs if r["engines_verified"])
    math_pos = sum(1 for r in recs if r["math_any"])
    fixed = sum(1 for r in recs if r["fixed_verified"])
    replan = sum(1 for r in recs if r["replan_verified"] and
                 not r["fixed_verified"])
    math_true_unknown = sum(1 for r in recs if r["math_any"] and
                            not r["engines_verified"])
    math_false_engine_true = sum(1 for r in recs if not r["math_any"] and
                                 r["engines_verified"])
    failures = Counter()
    for r in recs:
        for a in r.get("fixed_attempts") or ():
            if a.get("status") != "engine_verified":
                failures[(a.get("failure") or {}).get("reason") or
                         a.get("status")] += 1
        rep = r.get("replan") or {}
        if rep.get("status") and rep["status"] != "engine_verified":
            failures["replan:" + str(rep.get("status"))] += 1
        if rep.get("failure") and isinstance(rep.get("failure"), dict):
            failures["replan_failure:" + str(rep["failure"].get("reason"))] += 1
    return {
        "n": n, "math_coverage_rate": round(math_pos / n, 6) if n else 0,
        "math_coverage_ci95": wilson(math_pos, n),
        "fixed_route_verified_rate": round(fixed / n, 6) if n else 0,
        "replan_only_verified_rate": round(replan / n, 6) if n else 0,
        "engine_verified_rate_lower_bound": round(verified / n, 6) if n else 0,
        "engine_verified_ci95": wilson(verified, n),
        "math_true_engine_unknown_rate": round(math_true_unknown / n, 6)
        if n else 0,
        "math_negative_engine_true_count": math_false_engine_true,
        "outcome_counts": dict(Counter(r["outcome"] for r in recs)),
        "failure_reasons": {str(k): v for k, v in failures.items()},
    }


def paired(done, names, seeds, metric):
    out = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            diffs = []
            for s in seeds:
                ra = done.get((a, s))
                rb = done.get((b, s))
                if not ra or not rb:
                    continue
                if metric == "engine":
                    va = 1.0 if ra["engines_verified"] else 0.0
                    vb = 1.0 if rb["engines_verified"] else 0.0
                else:
                    va = 1.0 if ra["math_any"] else 0.0
                    vb = 1.0 if rb["math_any"] else 0.0
                diffs.append(va - vb)
            if not diffs:
                continue
            mean = sum(diffs) / len(diffs)
            var = sum((x - mean) ** 2 for x in diffs) / max(1, len(diffs) - 1)
            se = math.sqrt(var / len(diffs)) if len(diffs) > 1 else 0.0
            out[f"{a}_minus_{b}"] = {
                "n_pairs": len(diffs), "mean_diff": round(mean, 6),
                "ci95": [round(mean - 1.96 * se, 6),
                         round(mean + 1.96 * se, 6)],
                "se": round(se, 6)}
    return out


def summarize(names, seeds, done, all_recs):
    by_deck = {}
    for n in names:
        recs = [done[(n, s)] for s in seeds if (n, s) in done]
        by_deck[n] = deck_stats(recs, len(seeds))
    return {"by_deck": by_deck,
            "paired_engine_diff": paired(done, names, seeds, "engine"),
            "paired_math_diff": paired(done, names, seeds, "math")}
