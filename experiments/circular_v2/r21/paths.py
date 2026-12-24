"""Paths, IO, hashing and cache keys for R21."""
import hashlib
import json
import math
from pathlib import Path

from ..r19 import paths as P19
from ..r19.paths import DECKS, ROOT, paired_diff_ci, rel, wilson, write_csv, write_json

R21 = ROOT / "experiments/circular_v2/r21"
OUT = ROOT / "experiments/circular_v2/r21_results"
CACHE = ROOT / "experiments/circular_v2/r21_cache"
R20_OUT = P19.ROOT / "experiments/circular_v2/r20_results"
R19_OUT = P19.OUT
R18_OUT = P19.R18_OUT
R20 = ROOT / "experiments/circular_v2/r20"
R19 = ROOT / "experiments/circular_v2/r19"
R18 = ROOT / "experiments/circular_v2/r18"
R17 = ROOT / "experiments/circular_v2/r17"
R16 = ROOT / "experiments/circular_v2/r16"

_ENGINE_VERSION = None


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


def engine_version():
    """Fingerprint of the local ocgcore arena DLL + script corpus."""
    global _ENGINE_VERSION
    if _ENGINE_VERSION is None:
        from ..r17.arena import default_arena_dll
        dll = Path(default_arena_dll())
        parts = [("arena_dll", sha_file(dll) if dll.exists() else "missing")]
        zpath = ROOT / "script.zip"
        if zpath.exists():
            parts.append(("script_zip", sha_file(zpath)))
        cdb = ROOT / "cards.cdb"
        if cdb.exists():
            parts.append(("cards_cdb", sha_file(cdb)))
        _ENGINE_VERSION = sha_obj(parts)
    return _ENGINE_VERSION


def cache_key(parts):
    base = {"engine_version": engine_version()}
    base.update(parts)
    return sha_obj(base)


def binom_p_two_sided(a, b):
    n = int(a) + int(b)
    if n <= 0:
        return 1.0
    k = min(int(a), int(b))
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def pair_stats(a, b):
    keys = sorted(set(a) & set(b))
    da = [bool(a[s]) for s in keys]
    db = [bool(b[s]) for s in keys]
    diff = paired_diff_ci(da, db)
    a_only = sum(1 for x, y in zip(da, db) if x and not y)
    b_only = sum(1 for x, y in zip(da, db) if y and not x)
    return {"n": len(keys), "a_wins": sum(da), "b_wins": sum(db),
            "a_only": a_only, "b_only": b_only, "diff": diff,
            "mcnemar_p": binom_p_two_sided(a_only, b_only)}
