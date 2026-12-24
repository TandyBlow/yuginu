"""Paths, hashing, IO and engine metadata for R22."""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R22 = ROOT / "experiments/circular_v2/r22"
OUT = ROOT / "experiments/circular_v2/r22_results"
CACHE = ROOT / "experiments/circular_v2/r22_cache"
COLD = CACHE / "coldstart"
R21_OUT = ROOT / "experiments/circular_v2/r21_results"
R20_OUT = ROOT / "experiments/circular_v2/r20_results"
R18_OUT = ROOT / "experiments/circular_v2/r18_results"
R5 = ROOT / "experiments/circular_v2/r5_decks"
USER_ZHANJI = R5 / "原神.ydk"
USER_YAOSHENG = R5 / "耀圣.ydk"
CARD_DB = ROOT / "cards.cdb"
V2_SCRIPT_DB = ROOT / "script_model/_out/v2.sqlite3"
V2_INDEX_DB = ROOT / "experiments/circular_v2/r12_cache/index_v2.sqlite3"
ARENA_DLL = (ROOT / "experiments/circular_v2/r17/_vendor/ocgcore-arena/"
             "build/bin/x64/Release/ocgcore.dll")

# Historical answer/tactic databases forbidden to cold-start solvers.
FORBIDDEN_COLD_PATHS = (
    "experiments/circular_v2/r7", "experiments/circular_v2/r8",
    "experiments/circular_v2/r9", "experiments/circular_v2/r10",
    "experiments/circular_v2/r11", "experiments/circular_v2/r13",
    "experiments/circular_v2/r18_results", "experiments/circular_v2/r18/testset",
    "experiments/circular_v2/r19", "experiments/circular_v2/r20",
    "experiments/circular_v2/r21", "experiments/circular_v2/r22_results",
    "experiments/circular_v2/manuals", "experiments/circular_v2/r4_known_routes",
)


def ensure(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return p


def rel_path(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)


def sha_file(path):
    h = hashlib.sha256()
    h.update(Path(path).read_bytes())
    return h.hexdigest()


def sha_obj(obj):
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def wilson(k, n, z=1.96):
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(max(0.0, (c - h) / den), 6),
            round(min(1.0, (c + h) / den), 6)]


def engine_sources():
    """Allowed rule/semantic data sources for cold start, with hashes."""
    out = {}
    for label, path in (("cards_cdb", CARD_DB),
                        ("v2_script_db", V2_SCRIPT_DB),
                        ("v2_index_db", V2_INDEX_DB),
                        ("arena_dll", ARENA_DLL)):
        out[label] = {
            "path": rel_path(path), "exists": path.exists(),
            "sha256": sha_file(path) if path.exists() else None,
        }
    return out
