"""Paths, IO and statistics helpers for R20."""
import hashlib
import json
import math
from pathlib import Path

from ..r19 import paths as P19
from ..r19.paths import (DECKS, ROOT, paired_diff_ci, rel, wilson,
                         write_csv, write_json)

R20 = ROOT / "experiments/circular_v2/r20"
OUT = ROOT / "experiments/circular_v2/r20_results"
CACHE = ROOT / "experiments/circular_v2/r20_cache"
R19_OUT = P19.OUT
R19_CACHE = P19.CACHE
R18_OUT = P19.R18_OUT
R19 = ROOT / "experiments/circular_v2/r19"
R18 = ROOT / "experiments/circular_v2/r18"
R17 = ROOT / "experiments/circular_v2/r17"


def ensure(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha_file(path):
    h = hashlib.sha256()
    h.update(Path(path).read_bytes())
    return h.hexdigest()


def sha_obj(obj):
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def binom_p_two_sided(a, b):
    """Exact McNemar two-sided p-value for paired binary discordant counts."""
    n = int(a) + int(b)
    if n <= 0:
        return 1.0
    k = min(int(a), int(b))
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def binom_p_one_sided(k, n):
    """Exact binomial test P(X>=k | p=0.5) one-sided."""
    if n <= 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(int(k), int(n) + 1)) / (2 ** n)
