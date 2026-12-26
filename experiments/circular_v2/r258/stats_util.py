"""Binomial and paired-difference confidence intervals."""
import math


def wilson(k, n, z=1.96):
    if not n:
        return {"k": int(k), "n": int(n), "rate": None,
                "lo": None, "hi": None}
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"k": int(k), "n": int(n), "rate": round(p, 6),
            "lo": round(max(0.0, center - half), 6),
            "hi": round(min(1.0, center + half), 6)}


def mean_ci(values, z=1.96):
    vals = [float(v) for v in values if v is not None]
    n = len(vals)
    if not n:
        return {"n": 0, "mean": None, "lo": None, "hi": None}
    mean = sum(vals) / n
    if n < 2:
        return {"n": n, "mean": round(mean, 6), "lo": None, "hi": None}
    var = sum((v - mean) ** 2 for v in vals) / (n - 1)
    se = math.sqrt(var / n)
    return {"n": n, "mean": round(mean, 6),
            "lo": round(mean - z * se, 6), "hi": round(mean + z * se, 6)}


def paired_diff(rows, key_a, key_b, z=1.96):
    """Normal-approx CI for mean paired difference a-b."""
    diffs = []
    for r in rows:
        a, b = r.get(key_a), r.get(key_b)
        if a is None or b is None:
            continue
        diffs.append(float(a) - float(b))
    n = len(diffs)
    if not n:
        return {"n": 0, "mean": None, "lo": None, "hi": None}
    mean = sum(diffs) / n
    if n < 2:
        return {"n": n, "mean": mean, "lo": None, "hi": None}
    var = sum((d - mean) ** 2 for d in diffs) / (n - 1)
    se = math.sqrt(var / n)
    return {"n": n, "mean": round(mean, 6),
            "lo": round(mean - z * se, 6),
            "hi": round(mean + z * se, 6)}
