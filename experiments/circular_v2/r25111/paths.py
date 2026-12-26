"""Paths and IO helpers for R25.11.1."""
from pathlib import Path

from experiments.circular_v2.r2511 import paths as P

OUT = P.OUT.parent / "r25111_results"
utf8_stdio = P.utf8_stdio


def ensure():
    OUT.mkdir(parents=True, exist_ok=True)
    return OUT


def write_text(name, text, out=None):
    p = Path(name)
    if not p.is_absolute():
        p = Path(out or OUT) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def write_json(name, obj, out=None):
    import json
    p = Path(name)
    if not p.is_absolute():
        p = Path(out or OUT) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def read_json(name, default=None):
    import json
    p = Path(name)
    if not p.is_absolute():
        p = OUT / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))
