"""Paths, YDK and JSON/CSV helpers for R25.3."""
import csv
import hashlib
import json
from pathlib import Path

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import paths as P251

R253 = Path(__file__).resolve().parent
V2 = R253.parent
OUT = V2 / "r253_results"
R25_OUT = P251.R25_OUT
R252_OUT = V2 / "r252_results"
R6_DATA = P251.R6_DATA


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def sha256_file(path):
    return P251.sha256_file(path)


def read_json(name):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(name, obj):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return {"path": str(p), "sha256": sha256_file(p)}


def write_text(name, text):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "sha256": sha256_file(p)}


def write_csv(name, rows, fields):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return {"path": str(p), "rows": len(rows)}


def write_ydk(name, main, extra, side=()):
    lines = ["#created by yuginu r25.3", "#main"]
    lines += [str(int(c)) for c in main]
    lines += ["#extra"] + [str(int(c)) for c in extra]
    lines += ["!side"] + [str(int(c)) for c in side]
    return write_text(name, "\n".join(lines) + "\n")


def read_ydk(path):
    return P251.read_ydk(path)


def name(cid):
    return C.name(int(cid))


def card_label(cid):
    return f"{C.name(int(cid))}({cid})"


def canonical_sha(obj):
    text = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
