"""Wilson intervals and paired bootstrap statistics for engine validation."""
import math
import random


def wilson(k, n, z=1.96):
    if n <= 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def paired(a, b, boot=2000, seed=253):
    """a, b: lists of 0/1 outcomes paired by hand; diff = rate(b) - rate(a)."""
    n = len(a)
    both = sum(1 for x, y in zip(a, b) if x and y)
    only_a = sum(1 for x, y in zip(a, b) if x and not y)
    only_b = sum(1 for x, y in zip(a, b) if y and not x)
    neither = sum(1 for x, y in zip(a, b) if not x and not y)
    diffs = [y - x for x, y in zip(a, b)]
    obs = sum(diffs) / n if n else 0.0
    rng = random.Random(int(seed))
    bs = []
    for _ in range(boot):
        s = 0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        bs.append(s / n)
    bs.sort()
    lo = bs[int(0.025 * (len(bs) - 1))]
    hi = bs[int(0.975 * (len(bs) - 1))]
    return {"n": n, "both": both, "only_a": only_a, "only_b": only_b,
            "neither": neither, "rate_a": (both + only_a) / n if n else 0,
            "rate_b": (both + only_b) / n if n else 0,
            "diff": obs, "ci95": [lo, hi]}


def wilson_counts(k, n):
    return {"k": k, "n": n, "rate": k / n if n else 0.0,
            "ci95": wilson(k, n)}
