"""Paths and IO helpers for R25.11."""
import hashlib
import json
import sys
from pathlib import Path

R2511 = Path(__file__).resolve().parent
V2 = R2511.parent
OUT = V2 / "r2511_results"
ROOT = V2 / "r25102_results"


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def utf8_stdio():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def write_json(name, obj, out=None):
    p = Path(name)
    if not p.is_absolute():
        p = Path(out or OUT) / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def write_json_compact(name, obj, out=None):
    p = Path(name)
    if not p.is_absolute():
        p = Path(out or OUT) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"),
                  default=str)
    return {"path": str(p), "bytes": p.stat().st_size}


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


def short_hash(*parts):
    raw = json.dumps(list(parts), sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
