"""Paths and IO helpers for R25.10.2."""
import hashlib
import json
import sys
from pathlib import Path

from experiments.circular_v2.r2510 import paths as P0
from experiments.circular_v2.r25101 import paths as P1

R25102 = Path(__file__).resolve().parent
V2 = R25102.parent
OUT = V2 / "r25102_results"
ROOT = P0.ROOT
CARD_DB = P0.CARD_DB
V2_INDEX = P0.V2_INDEX
R25101_OUT = P1.OUT
R2510_OUT = P1.R2510_OUT


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(name, obj, out=None):
    p = Path(name)
    if not p.is_absolute():
        p = Path(out or OUT) / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha_file(p)}


def write_text(name, text, out=None):
    p = Path(name)
    if not p.is_absolute():
        p = Path(out or OUT) / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def read_json(path, default=None):
    p = Path(path)
    if not p.is_absolute():
        p = OUT / p
    if not p.exists():
        return default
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
        return P1.card_name(int(cid))
    except Exception:
        return str(cid)


def card_meta(cid):
    try:
        return P1.card_meta(int(cid))
    except Exception:
        return {}


def resolve_card(ref):
    return P0.resolve_card(ref)


def utf8_stdio():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def source_files():
    return sorted(R25102.glob("*.py"))
