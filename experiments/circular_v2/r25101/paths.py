"""Paths and IO helpers for R25.10.1."""
import hashlib
import json
from pathlib import Path

from experiments.circular_v2.r2510 import paths as P0

R25101 = Path(__file__).resolve().parent
V2 = R25101.parent
OUT = V2 / "r25101_results"
CACHE = OUT / "cache"
ROOT = P0.ROOT
CARD_DB = P0.CARD_DB
V2_INDEX = P0.V2_INDEX
R2510_OUT = V2 / "r2510_results"
R2510_FROZEN = R2510_OUT


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(name, obj):
    p = Path(name)
    if not p.is_absolute():
        p = OUT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1,
                            default=str), encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha_file(p)}


def write_text(name, text):
    p = Path(name)
    if not p.is_absolute():
        p = OUT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def read_json(path):
    p = Path(path)
    if not p.is_absolute():
        p = OUT / p
    return json.loads(p.read_text(encoding="utf-8"))


def sha_file(path):
    h = hashlib.sha256()
    with open(Path(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_obj(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def short_hash(*parts):
    return sha_obj(list(parts))[:12]


def card_name(cid):
    try:
        from experiments.circular_v2.r251 import cards as C
        return C.name(int(cid))
    except Exception:
        return str(cid)


def card_meta(cid):
    try:
        from experiments.circular_v2.r251 import cards as C
        return C.meta(int(cid))
    except Exception:
        return {}


def cdb_row(cid):
    return P0.cdb_row(cid)


def resolve_card(ref):
    return P0.resolve_card(ref)


def utf8_stdio():
    P0.utf8_stdio()
